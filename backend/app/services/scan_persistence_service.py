"""Service coordinating screening authorization, consent enforcement, private storage, and persistence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import logging
import secrets
from typing import Any, Dict, List, Optional, Tuple
import uuid

from PIL import Image
from sqlalchemy.orm import Session

from backend.app.models.ai_analysis import AIAnalysis
from backend.app.models.analysis_artifact import AnalysisArtifact
from backend.app.models.enums import (
    AnalysisEventType,
    ArtifactType,
    ClinicRole,
    ConsentStatus,
    ConsentType,
    MembershipStatus,
    ScanProcessingStatus,
    ScanRetentionStatus,
    StakeholderRole,
)
from backend.app.models.patient_consent import PatientConsent
from backend.app.models.patient_profile import PatientProfile
from backend.app.models.retinal_scan import RetinalScan
from backend.app.models.user import User
from backend.app.repositories.auth_repository import AuthRepository
from backend.app.repositories.patient_repository import PatientRepository
from backend.app.repositories.scan_repository import ScanRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.analysis import UnifiedAnalysisResponse
from backend.app.schemas.predict import ValidationSummary
from backend.app.schemas.scan import (
    PersistedAnalysisDetailResponse,
    PersistedArtifactSummary,
    ScanHistoryResponse,
    ScanSummaryItem,
    ScanTimelineEventItem,
)
from backend.app.services.analysis_orchestrator import AnalysisOrchestrator
from backend.app.services.image_validation_service import ImageValidationResult
from backend.app.services.model_service import ModelLoadError, ModelNotReadyError
from backend.app.services.storage_service import (
    StorageBackend,
    StorageError,
    decode_png_data_url,
    encode_image_data_url,
    generate_random_object_key,
    sanitize_filename,
)

logger = logging.getLogger(__name__)


class ScreeningPersistenceError(Exception):
    """Domain/security error mapped cleanly to HTTP error responses."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


@dataclass
class AuthorizedScreeningContext:
    actor: User
    caller_role: str
    patient: PatientProfile
    clinic_id: Optional[uuid.UUID]
    ai_screening_consent: PatientConsent
    clinical_storage_consent: PatientConsent


def _new_scan_ref() -> str:
    return f"SCN-{secrets.token_hex(4).upper()}"


def _new_analysis_ref() -> str:
    return f"ANL-{secrets.token_hex(4).upper()}"


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class ScanPersistenceService:
    """Cohesive persistence layer wrapping AnalysisOrchestrator, PrivateStorage, Consent, and RBAC."""

    def __init__(self, session: Session, storage: StorageBackend) -> None:
        self.session = session
        self.storage = storage
        self.scans = ScanRepository(session)
        self.patients = PatientRepository(session)
        self.users = UserRepository(session)
        self.audit = AuthRepository(session)

    def _resolve_active_staff_memberships(self, user: User, allowed_roles: set[str]):
        return [
            m
            for m in user.memberships
            if m.membership_status == MembershipStatus.ACTIVE.value
            and m.clinic is not None
            and m.clinic.is_active
            and m.role in allowed_roles
        ]

    def verify_active_screening_consents(
        self,
        *,
        patient_id: uuid.UUID,
        clinic_id: Optional[uuid.UUID],
    ) -> Tuple[PatientConsent, PatientConsent]:
        """Require explicit unwithdrawn `ai_screening` AND `clinical_data_storage` consents."""
        records = self.patients.list_consents(patient_id, clinic_id=clinic_id)

        def _latest_active(consent_type: ConsentType) -> Optional[PatientConsent]:
            matching = [r for r in records if r.consent_type == consent_type.value]
            if not matching:
                return None
            latest = matching[0]
            if latest.status == ConsentStatus.GRANTED.value and latest.withdrawn_at is None:
                return latest
            return None

        ai_consent = _latest_active(ConsentType.AI_SCREENING)
        if ai_consent is None:
            raise ScreeningPersistenceError(
                403,
                "consent_required_ai_screening",
                "Active AI Retinal Screening consent is required before initiating analysis.",
            )

        storage_consent = _latest_active(ConsentType.CLINICAL_DATA_STORAGE)
        if storage_consent is None:
            raise ScreeningPersistenceError(
                403,
                "consent_required_clinical_storage",
                "Active Clinical Record Storage consent is required before persisting screening data.",
            )

        return ai_consent, storage_consent

    def authorize_screening_upload(
        self,
        *,
        actor: User,
        patient_id: Optional[uuid.UUID],
        clinic_id: Optional[uuid.UUID],
    ) -> AuthorizedScreeningContext:
        """Enforce Patient ownership or Technician/Ophthalmologist clinic enrollment + consent."""
        if not actor.is_active:
            raise ScreeningPersistenceError(403, "account_disabled", "This account is currently disabled.")

        staff_roles = {ClinicRole.TECHNICIAN.value, ClinicRole.OPHTHALMOLOGIST.value}
        staff_memberships = self._resolve_active_staff_memberships(actor, staff_roles)

        resolved_clinic_id = clinic_id
        target_patient: Optional[PatientProfile] = None
        caller_role: str

        # 1. Clinic staff workflow (Technician or Ophthalmologist)
        if staff_memberships:
            if resolved_clinic_id is None:
                if len(staff_memberships) == 1:
                    resolved_clinic_id = staff_memberships[0].clinic_id
                else:
                    raise ScreeningPersistenceError(
                        422,
                        "clinic_id_required",
                        "Specify clinic_id when uploading on behalf of a clinic patient.",
                    )

            matching_membership = next(
                (m for m in staff_memberships if m.clinic_id == resolved_clinic_id),
                None,
            )
            if matching_membership is None:
                raise ScreeningPersistenceError(
                    403,
                    "clinic_access_denied",
                    "Active Technician or Ophthalmologist membership in this clinic is required.",
                )

            if patient_id is None:
                raise ScreeningPersistenceError(
                    422,
                    "patient_id_required",
                    "Select an enrolled clinic patient before submitting a retinal scan.",
                )

            assoc = self.patients.get_active_association(
                patient_id=patient_id,
                clinic_id=resolved_clinic_id,
            )
            if assoc is None:
                raise ScreeningPersistenceError(
                    404,
                    "patient_not_in_clinic",
                    "Patient record not found in the authorized clinic.",
                )
            target_patient = self.patients.get_profile_by_id(patient_id)
            if target_patient is None or not target_patient.is_active:
                raise ScreeningPersistenceError(
                    404,
                    "patient_not_in_clinic",
                    "Patient record not found in the authorized clinic.",
                )
            caller_role = matching_membership.role

        # 2. Patient self-service screening workflow
        elif actor.system_role == StakeholderRole.PATIENT.value or any(
            m.role == ClinicRole.PATIENT.value and m.membership_status == MembershipStatus.ACTIVE.value
            for m in actor.memberships
        ):
            own_profile = self.patients.get_profile_by_user_id(actor.id)
            if own_profile is None or not own_profile.is_active:
                raise ScreeningPersistenceError(
                    404,
                    "patient_profile_not_found",
                    "Complete your Patient Profile before submitting a persistent screening.",
                )
            if patient_id is not None and patient_id != own_profile.id:
                raise ScreeningPersistenceError(
                    403,
                    "patient_ownership_denied",
                    "Patients may only submit screening scans for their own profile.",
                )
            if resolved_clinic_id is not None:
                assoc = self.patients.get_active_association(
                    patient_id=own_profile.id,
                    clinic_id=resolved_clinic_id,
                )
                if assoc is None:
                    raise ScreeningPersistenceError(
                        403,
                        "clinic_access_denied",
                        "You do not have an active clinic enrollment for the selected clinic.",
                    )
            target_patient = own_profile
            caller_role = StakeholderRole.PATIENT.value

        # 3. Researchers, Clinic Admins, and Super Admins cannot submit persistent scans directly
        else:
            raise ScreeningPersistenceError(
                403,
                "screening_upload_forbidden",
                "Your current role is not authorized to upload persistent retinal screening scans.",
            )

        ai_consent, storage_consent = self.verify_active_screening_consents(
            patient_id=target_patient.id,
            clinic_id=resolved_clinic_id,
        )

        return AuthorizedScreeningContext(
            actor=actor,
            caller_role=caller_role,
            patient=target_patient,
            clinic_id=resolved_clinic_id,
            ai_screening_consent=ai_consent,
            clinical_storage_consent=storage_consent,
        )

    def check_idempotent_replay(
        self,
        *,
        ctx: AuthorizedScreeningContext,
        idempotency_key: Optional[str],
        file_checksum_sha256: str,
    ) -> Optional[UnifiedAnalysisResponse]:
        """Return existing persisted analysis if same patient + idempotency_key + checksum matches."""
        if not idempotency_key:
            return None

        existing_scan = self.scans.get_scan_by_idempotency(
            patient_id=ctx.patient.id,
            idempotency_key=idempotency_key,
        )
        if existing_scan is None:
            return None

        if existing_scan.file_checksum_sha256 != file_checksum_sha256:
            raise ScreeningPersistenceError(
                409,
                "idempotency_conflict",
                "Idempotency key was already used for a different retinal image payload.",
            )

        completed = next(
            (a for a in existing_scan.analyses if a.analysis_status in ("completed", "partial")),
            None,
        )
        if completed is None:
            return None

        # Reconstruct UnifiedAnalysisResponse cleanly from persisted artifacts
        detail = self._build_analysis_detail(completed, include_gradcam_data_urls=True)
        heatmap_url: Optional[str] = None
        overlay_url: Optional[str] = None
        gradcam_meta: Dict[str, Any] = {}
        visual_meta: Dict[str, Any] = {}
        clinical_meta: Dict[str, Any] = {}

        for art in completed.artifacts:
            if art.artifact_type == ArtifactType.GRADCAM_HEATMAP.value and art.storage_key:
                try:
                    heatmap_url = encode_image_data_url(
                        self.storage.get_bytes(art.storage_key, expected_sha256=art.checksum_sha256),
                        art.mime_type or "image/png",
                    )
                except StorageError:
                    heatmap_url = None
                gradcam_meta = art.metadata_json or gradcam_meta
            elif art.artifact_type == ArtifactType.GRADCAM_OVERLAY.value and art.storage_key:
                try:
                    overlay_url = encode_image_data_url(
                        self.storage.get_bytes(art.storage_key, expected_sha256=art.checksum_sha256),
                        art.mime_type or "image/png",
                    )
                except StorageError:
                    overlay_url = None
            elif art.artifact_type == ArtifactType.VISUAL_RAG_METADATA.value:
                visual_meta = art.metadata_json or {}
            elif art.artifact_type == ArtifactType.CLINICAL_RAG_METADATA.value:
                clinical_meta = art.metadata_json or {}

        gradcam_payload = None
        if heatmap_url and overlay_url and gradcam_meta:
            gradcam_payload = {
                "target_class": gradcam_meta.get("target_class", completed.predicted_grade or 0),
                "target_class_label": gradcam_meta.get("target_class_label", completed.predicted_label or ""),
                "target_layer": gradcam_meta.get("target_layer", ""),
                "activation_shape": gradcam_meta.get("activation_shape", []),
                "heatmap_dimensions": gradcam_meta.get(
                    "heatmap_dimensions",
                    {
                        "width": existing_scan.image_width or 224,
                        "height": existing_scan.image_height or 224,
                    },
                ),
                "overlay_opacity": gradcam_meta.get("overlay_opacity", 0.45),
                "heatmap_data_url": heatmap_url,
                "overlay_data_url": overlay_url,
            }

        return UnifiedAnalysisResponse.model_validate(
            {
                "request_id": completed.request_id,
                "status": "partial" if completed.analysis_status == "partial" else "completed",
                "validation": completed.validation_summary,
                "image_dimensions": {
                    "width": existing_scan.image_width or 224,
                    "height": existing_scan.image_height or 224,
                },
                "analysis": {
                    "prediction": {
                        "status": "completed",
                        "analysis_id": completed.analysis_ref,
                        "predicted_grade": completed.predicted_grade,
                        "predicted_label": completed.predicted_label,
                        "confidence": completed.confidence,
                        "confidence_percentage": completed.confidence_percentage,
                        "probabilities": completed.class_probabilities,
                        "model": {
                            "variant": completed.model_variant,
                            "architecture": "HybridDRPredictor",
                            "device": "cpu",
                            "use_ben_graham": True,
                        },
                        "warnings": completed.warnings,
                        "duration_ms": completed.processing_duration_ms or 0.0,
                    },
                    "explainability": {
                        "status": completed.explainability_status,
                        "gradcam": gradcam_payload,
                        "duration_ms": 0.0,
                    },
                    "visual_retrieval": {
                        "status": completed.visual_rag_status,
                        **visual_meta,
                    },
                    "clinical_evidence": {
                        "status": completed.clinical_rag_status,
                        **clinical_meta,
                    },
                },
                "metadata": {
                    "validation_duration_ms": 0.0,
                    "shared_preprocessing_reused": True,
                    "model_variant_requested": completed.model_variant,
                    "use_ben_graham": True,
                    "top_k_requested": visual_meta.get("requested_top_k") or 5,
                    "icdr_grade_filter": None,
                },
                "limitations": completed.limitations,
                "clinical_disclaimer": detail.clinical_disclaimer,
                "processing_duration_ms": completed.processing_duration_ms or 0.0,
                "scan_id": str(existing_scan.id),
                "scan_ref": existing_scan.scan_ref,
                "persisted_analysis_id": str(completed.id),
                "analysis_ref": completed.analysis_ref,
                "patient_id": str(ctx.patient.id),
                "patient_ref": ctx.patient.patient_ref,
                "clinic_id": str(existing_scan.clinic_id) if existing_scan.clinic_id else None,
                "ai_screening_consent_version": existing_scan.ai_screening_consent_version,
                "clinical_storage_consent_version": existing_scan.clinical_storage_consent_version,
            }
        )

    def execute_and_persist_screening(
        self,
        *,
        ctx: AuthorizedScreeningContext,
        orchestrator: AnalysisOrchestrator,
        raw_bytes: bytes,
        pil_image: Image.Image,
        validation_result: ImageValidationResult,
        validation_summary: ValidationSummary,
        validation_duration_ms: float,
        query_sha256: str,
        original_filename: str,
        mime_type: str,
        eye_side: Optional[str],
        idempotency_key: Optional[str],
        model_variant: str,
        use_ben_graham: bool,
        include_gradcam: bool,
        overlay_opacity: float,
        target_class: Optional[int],
        top_k: int,
        icdr_grade_filter: Optional[int],
        clinical_question: Optional[str],
    ) -> UnifiedAnalysisResponse:
        """Store validated fundus image privately, run orchestrator, and persist analysis + artifacts atomically."""
        replay = self.check_idempotent_replay(
            ctx=ctx,
            idempotency_key=idempotency_key,
            file_checksum_sha256=query_sha256,
        )
        if replay is not None:
            return replay

        created_storage_keys: List[str] = []
        width, height = pil_image.size
        clean_name = sanitize_filename(original_filename)
        scan_key = generate_random_object_key(f"scans/{ctx.patient.id}", mime_type)

        try:
            stored_scan_obj = self.storage.put_bytes(scan_key, raw_bytes, mime_type)
            created_storage_keys.append(stored_scan_obj.storage_key)

            scan = self.scans.create_scan(
                scan_ref=_new_scan_ref(),
                patient_id=ctx.patient.id,
                clinic_id=ctx.clinic_id,
                uploaded_by_user_id=ctx.actor.id,
                original_filename=clean_name,
                storage_provider=stored_scan_obj.provider,
                storage_key=stored_scan_obj.storage_key,
                mime_type=stored_scan_obj.mime_type,
                file_size_bytes=stored_scan_obj.size_bytes,
                file_checksum_sha256=stored_scan_obj.checksum_sha256,
                image_width=width,
                image_height=height,
                eye_side=eye_side,
                processing_status=ScanProcessingStatus.PROCESSING.value,
                retention_status=ScanRetentionStatus.ACTIVE.value,
                idempotency_key=idempotency_key,
                ai_screening_consent_id=ctx.ai_screening_consent.id,
                clinical_storage_consent_id=ctx.clinical_storage_consent.id,
                ai_screening_consent_version=ctx.ai_screening_consent.document_version,
                clinical_storage_consent_version=ctx.clinical_storage_consent.document_version,
            )

            self.scans.create_event(
                retinal_scan_id=scan.id,
                event_type=AnalysisEventType.UPLOAD_RECEIVED.value,
                status="completed",
                detail=f"Validated upload received ({clean_name}, {width}x{height}px).",
            )
            self.scans.create_event(
                retinal_scan_id=scan.id,
                event_type=AnalysisEventType.VALIDATION_COMPLETED.value,
                status="completed",
                detail=f"Image quality/OOD gate passed ({validation_result.category}).",
            )
            self.scans.create_event(
                retinal_scan_id=scan.id,
                event_type=AnalysisEventType.ANALYSIS_STARTED.value,
                status="processing",
                detail=f"Started HybridDRPredictor variant '{model_variant}'.",
            )
            self.session.commit()
        except Exception as exc:
            self.session.rollback()
            for key in created_storage_keys:
                self.storage.delete_object(key)
            if isinstance(exc, StorageError):
                raise ScreeningPersistenceError(
                    503,
                    "storage_unavailable",
                    "Private retinal image storage failed cleanly before analysis.",
                ) from exc
            raise ScreeningPersistenceError(
                503,
                "scan_persistence_failed",
                "Unable to initialize persisted scan record.",
            ) from exc

        # Run real in-process AnalysisOrchestrator
        try:
            response = orchestrator.run_analysis(
                pil_image=pil_image,
                validation_result=validation_result,
                validation_duration_ms=validation_duration_ms,
                query_sha256=query_sha256,
                model_variant=model_variant,
                use_ben_graham=use_ben_graham,
                include_gradcam=include_gradcam,
                overlay_opacity=overlay_opacity,
                target_class=target_class,
                top_k=top_k,
                icdr_grade_filter=icdr_grade_filter,
                clinical_question=clinical_question,
            )
        except (ModelNotReadyError, ModelLoadError) as model_exc:
            self._record_failed_analysis(
                scan=scan,
                model_variant=model_variant,
                validation_summary=validation_summary,
                error_code="model_unavailable",
                error_message="Trained AI checkpoint unavailable or invalid.",
            )
            raise model_exc
        except Exception as exc:
            self._record_failed_analysis(
                scan=scan,
                model_variant=model_variant,
                validation_summary=validation_summary,
                error_code="analysis_orchestration_error",
                error_message="AI analysis execution failed.",
            )
            raise exc

        # Inference succeeded — persist prediction + private Grad-CAM PNGs + RAG metadata cleanly
        artifact_storage_keys: List[str] = []
        now = datetime.now(timezone.utc)
        analysis_ref = _new_analysis_ref()
        pred = response.analysis.prediction
        explain = response.analysis.explainability
        vrag = response.analysis.visual_retrieval
        crag = response.analysis.clinical_evidence

        effective_status = response.status
        effective_explain_status = explain.status

        try:
            analysis_row = self.scans.create_analysis(
                analysis_ref=analysis_ref,
                request_id=response.request_id,
                retinal_scan_id=scan.id,
                model_variant=pred.model.variant,
                model_version=f"{pred.model.architecture}-{pred.model.variant}",
                predicted_grade=pred.predicted_grade,
                predicted_label=pred.predicted_label,
                class_probabilities=[p.model_dump() for p in pred.probabilities],
                confidence=pred.confidence,
                confidence_percentage=pred.confidence_percentage,
                analysis_status=effective_status,
                validation_is_valid=validation_summary.is_valid,
                validation_category=validation_summary.category,
                validation_summary=validation_summary.model_dump(),
                explainability_status=effective_explain_status,
                visual_rag_status=vrag.status,
                clinical_rag_status=crag.status,
                warnings=list(pred.warnings),
                limitations=list(response.limitations),
                processing_duration_ms=response.processing_duration_ms,
                created_at=now,
                completed_at=now,
            )

            # Save Grad-CAM artifacts cleanly in private storage (NOT Base64 in PostgreSQL!)
            if explain.status == "completed" and explain.gradcam is not None:
                cam = explain.gradcam
                cam_meta = {
                    "target_class": cam.target_class,
                    "target_class_label": cam.target_class_label,
                    "target_layer": cam.target_layer,
                    "activation_shape": cam.activation_shape,
                    "heatmap_dimensions": cam.heatmap_dimensions.model_dump(),
                    "overlay_opacity": cam.overlay_opacity,
                }
                try:
                    hm_bytes = decode_png_data_url(cam.heatmap_data_url)
                    hm_key = generate_random_object_key(f"artifacts/{scan.id}", "image/png")
                    hm_obj = self.storage.put_bytes(hm_key, hm_bytes, "image/png")
                    artifact_storage_keys.append(hm_obj.storage_key)

                    ov_bytes = decode_png_data_url(cam.overlay_data_url)
                    ov_key = generate_random_object_key(f"artifacts/{scan.id}", "image/png")
                    ov_obj = self.storage.put_bytes(ov_key, ov_bytes, "image/png")
                    artifact_storage_keys.append(ov_obj.storage_key)

                    self.scans.create_artifact(
                        ai_analysis_id=analysis_row.id,
                        artifact_type=ArtifactType.GRADCAM_HEATMAP.value,
                        storage_provider=hm_obj.provider,
                        storage_key=hm_obj.storage_key,
                        mime_type=hm_obj.mime_type,
                        file_size_bytes=hm_obj.size_bytes,
                        checksum_sha256=hm_obj.checksum_sha256,
                        metadata_json=cam_meta,
                    )
                    self.scans.create_artifact(
                        ai_analysis_id=analysis_row.id,
                        artifact_type=ArtifactType.GRADCAM_OVERLAY.value,
                        storage_provider=ov_obj.provider,
                        storage_key=ov_obj.storage_key,
                        mime_type=ov_obj.mime_type,
                        file_size_bytes=ov_obj.size_bytes,
                        checksum_sha256=ov_obj.checksum_sha256,
                        metadata_json=cam_meta,
                    )
                except StorageError as art_exc:
                    # Do NOT discard a valid prediction if artifact storage degrades!
                    logger.warning(
                        "Grad-CAM artifact storage failed cleanly (%s); preserving valid prediction %s.",
                        art_exc,
                        analysis_ref,
                    )
                    effective_status = "partial"
                    effective_explain_status = "failed"
                    analysis_row.analysis_status = "partial"
                    analysis_row.explainability_status = "failed"
                    self.scans.create_artifact(
                        ai_analysis_id=analysis_row.id,
                        artifact_type=ArtifactType.GRADCAM_OVERLAY.value,
                        metadata_json={
                            "error": "Grad-CAM binary artifact storage failed; prediction preserved."
                        },
                    )
                    response.status = "partial"
                    response.analysis.explainability.status = "failed"
                    response.analysis.explainability.error = (
                        "Grad-CAM binary storage failed; core ICDR prediction preserved."
                    )

            # Save Visual RAG metadata cleanly
            vrag_dump = vrag.model_dump()
            self.scans.create_artifact(
                ai_analysis_id=analysis_row.id,
                artifact_type=ArtifactType.VISUAL_RAG_METADATA.value,
                metadata_json={
                    "query_id": vrag_dump.get("query_id"),
                    "query_embedding_model": vrag_dump.get("query_embedding_model"),
                    "query_embedding_version": vrag_dump.get("query_embedding_version"),
                    "embedding_dimension": vrag_dump.get("embedding_dimension"),
                    "distance_metric": vrag_dump.get("distance_metric"),
                    "index_version": vrag_dump.get("index_version"),
                    "total_reference_cases_searched": vrag_dump.get("total_reference_cases_searched"),
                    "requested_top_k": vrag_dump.get("requested_top_k"),
                    "returned_count": vrag_dump.get("returned_count"),
                    "no_relevant_match": vrag_dump.get("no_relevant_match"),
                    "similar_cases": vrag_dump.get("similar_cases", []),
                    "clinical_restrictions": vrag_dump.get("clinical_restrictions", []),
                    "error": vrag_dump.get("error"),
                },
            )

            # Save Clinical RAG citation metadata cleanly when supplied or attempted
            if crag.status != "skipped":
                crag_dump = crag.model_dump()
                self.scans.create_artifact(
                    ai_analysis_id=analysis_row.id,
                    artifact_type=ArtifactType.CLINICAL_RAG_METADATA.value,
                    metadata_json={
                        "query_id": crag_dump.get("query_id"),
                        "question": crag_dump.get("question"),
                        "answer_status": crag_dump.get("answer_status"),
                        "evidence_sufficient": crag_dump.get("evidence_sufficient"),
                        "abstention_reason": crag_dump.get("abstention_reason"),
                        "answer": crag_dump.get("answer"),
                        "citations": crag_dump.get("citations", []),
                        "retrieval_metadata": crag_dump.get("retrieval_metadata"),
                        "limitations": crag_dump.get("limitations", []),
                        "error": crag_dump.get("error"),
                    },
                )

            scan.processing_status = (
                ScanProcessingStatus.PARTIAL.value
                if effective_status == "partial"
                else ScanProcessingStatus.COMPLETED.value
            )
            self.scans.create_event(
                retinal_scan_id=scan.id,
                ai_analysis_id=analysis_row.id,
                event_type=AnalysisEventType.ANALYSIS_COMPLETED.value,
                status=effective_status,
                detail=f"ICDR Grade {pred.predicted_grade} ({pred.predicted_label}) completed.",
            )
            self.audit.record_audit_log(
                user_id=ctx.actor.id,
                event_type="scan.analysis.completed",
                resource_type="ai_analysis",
                resource_id=str(analysis_row.id),
                metadata={
                    "scan_id": str(scan.id),
                    "patient_id": str(ctx.patient.id),
                    "clinic_id": str(ctx.clinic_id) if ctx.clinic_id else None,
                    "caller_role": ctx.caller_role,
                    "analysis_status": effective_status,
                    "ai_screening_consent_version": scan.ai_screening_consent_version,
                },
            )
            self.session.commit()
        except Exception as db_exc:
            self.session.rollback()
            for key in artifact_storage_keys:
                self.storage.delete_object(key)
            raise ScreeningPersistenceError(
                503,
                "analysis_persistence_failed",
                "Failed persisting analysis results safely.",
            ) from db_exc

        response.scan_id = str(scan.id)
        response.scan_ref = scan.scan_ref
        response.persisted_analysis_id = str(analysis_row.id)
        response.analysis_ref = analysis_row.analysis_ref
        response.patient_id = str(ctx.patient.id)
        response.patient_ref = ctx.patient.patient_ref
        response.clinic_id = str(ctx.clinic_id) if ctx.clinic_id else None
        response.ai_screening_consent_version = scan.ai_screening_consent_version
        response.clinical_storage_consent_version = scan.clinical_storage_consent_version
        return response

    def _record_failed_analysis(
        self,
        *,
        scan: RetinalScan,
        model_variant: str,
        validation_summary: ValidationSummary,
        error_code: str,
        error_message: str,
    ) -> None:
        """Persist explicit failure status cleanly so failed runs are never stored as completed."""
        try:
            now = datetime.now(timezone.utc)
            scan.processing_status = ScanProcessingStatus.FAILED.value
            failed = self.scans.create_analysis(
                analysis_ref=_new_analysis_ref(),
                request_id=f"req_fail_{uuid.uuid4().hex[:10]}",
                retinal_scan_id=scan.id,
                model_variant=model_variant,
                model_version=f"HybridDRPredictor-{model_variant}",
                predicted_grade=None,
                predicted_label=None,
                class_probabilities=None,
                confidence=None,
                confidence_percentage=None,
                analysis_status="failed",
                validation_is_valid=validation_summary.is_valid,
                validation_category=validation_summary.category,
                validation_summary=validation_summary.model_dump(),
                explainability_status="failed",
                visual_rag_status="failed",
                clinical_rag_status="skipped",
                warnings=[],
                limitations=[],
                error_code=error_code,
                error_message=error_message,
                created_at=now,
                completed_at=now,
            )
            self.scans.create_event(
                retinal_scan_id=scan.id,
                ai_analysis_id=failed.id,
                event_type=AnalysisEventType.ANALYSIS_FAILED.value,
                status="failed",
                detail=error_message,
            )
            self.session.commit()
        except Exception:
            self.session.rollback()

    # --- Authorized Read & History Methods ---

    def _authorize_patient_read(
        self,
        *,
        actor: User,
        target_patient_id: uuid.UUID,
        clinic_id: Optional[uuid.UUID] = None,
    ) -> Tuple[PatientProfile, str, Optional[uuid.UUID]]:
        if not actor.is_active:
            raise ScreeningPersistenceError(403, "account_disabled", "Account disabled.")

        # Block Researcher and unassociated Super Admin strictly
        if actor.system_role == StakeholderRole.RESEARCHER.value and not actor.memberships:
            raise ScreeningPersistenceError(
                403,
                "researcher_identifiable_denied",
                "Researcher accounts cannot access identifiable patient scan history.",
            )

        own_profile = self.patients.get_profile_by_user_id(actor.id)
        if own_profile is not None and own_profile.id == target_patient_id:
            return own_profile, StakeholderRole.PATIENT.value, clinic_id

        # Otherwise require active clinic staff membership in clinic + active patient enrollment
        staff_roles = {
            ClinicRole.OPHTHALMOLOGIST.value,
            ClinicRole.CLINIC_ADMIN.value,
            ClinicRole.TECHNICIAN.value,
        }
        memberships = self._resolve_active_staff_memberships(actor, staff_roles)
        if not memberships:
            raise ScreeningPersistenceError(
                403,
                "scan_access_forbidden",
                "You are not authorized to access scan records for this patient.",
            )

        selected_membership = None
        if clinic_id is not None:
            selected_membership = next((m for m in memberships if m.clinic_id == clinic_id), None)
            if selected_membership is None:
                raise ScreeningPersistenceError(
                    403,
                    "clinic_access_denied",
                    "Active membership in the requested clinic is required.",
                )
            assoc = self.patients.get_active_association(
                patient_id=target_patient_id,
                clinic_id=clinic_id,
            )
            if assoc is None:
                raise ScreeningPersistenceError(
                    404,
                    "patient_not_in_clinic",
                    "Patient record not found in the authorized clinic.",
                )
        else:
            for m in memberships:
                assoc = self.patients.get_active_association(
                    patient_id=target_patient_id,
                    clinic_id=m.clinic_id,
                )
                if assoc is not None:
                    selected_membership = m
                    break
            if selected_membership is None:
                raise ScreeningPersistenceError(
                    404,
                    "patient_not_in_clinic",
                    "Patient record not found in your authorized clinics.",
                )

        profile = self.patients.get_profile_by_id(target_patient_id)
        if profile is None or not profile.is_active:
            raise ScreeningPersistenceError(404, "patient_not_in_clinic", "Patient record not found.")

        return profile, selected_membership.role, selected_membership.clinic_id

    def _authorize_scan_access(
        self,
        *,
        actor: User,
        scan: RetinalScan,
        require_clinical_artifact_role: bool = False,
    ) -> str:
        """Authorize access to a specific RetinalScan preserving strict scan.clinic_id isolation."""
        if not actor.is_active:
            raise ScreeningPersistenceError(403, "account_disabled", "Account disabled.")

        own_profile = self.patients.get_profile_by_user_id(actor.id)
        if own_profile is not None and own_profile.id == scan.patient_id:
            return StakeholderRole.PATIENT.value

        allowed = (
            {ClinicRole.OPHTHALMOLOGIST.value}
            if require_clinical_artifact_role
            else {
                ClinicRole.OPHTHALMOLOGIST.value,
                ClinicRole.TECHNICIAN.value,
                ClinicRole.CLINIC_ADMIN.value,
            }
        )
        memberships = self._resolve_active_staff_memberships(actor, allowed)
        if scan.clinic_id is not None:
            matched = next((m for m in memberships if m.clinic_id == scan.clinic_id), None)
            if matched is None:
                raise ScreeningPersistenceError(
                    403,
                    "scan_access_forbidden",
                    "Authorized clinic role and scan-clinic membership are required.",
                )
            assoc = self.patients.get_active_association(
                patient_id=scan.patient_id,
                clinic_id=scan.clinic_id,
            )
            if assoc is None:
                raise ScreeningPersistenceError(404, "scan_not_found", "Scan record not found.")
            return matched.role

        raise ScreeningPersistenceError(
            403,
            "scan_access_forbidden",
            "Personal screening records are accessible only to the owning patient.",
        )

    def _to_scan_summary(self, scan: RetinalScan) -> ScanSummaryItem:
        latest = sorted(scan.analyses, key=lambda a: a.created_at, reverse=True)[0] if scan.analyses else None
        return ScanSummaryItem(
            scan_id=scan.id,
            scan_ref=scan.scan_ref,
            patient_id=scan.patient_id,
            patient_ref=scan.patient.patient_ref if scan.patient else "",
            patient_display_name=scan.patient.display_name if scan.patient else "",
            clinic_id=scan.clinic_id,
            clinic_name=scan.clinic.name if scan.clinic else None,
            eye_side=scan.eye_side,
            original_filename=scan.original_filename,
            mime_type=scan.mime_type,
            file_size_bytes=scan.file_size_bytes,
            image_width=scan.image_width,
            image_height=scan.image_height,
            processing_status=scan.processing_status,
            retention_status=scan.retention_status,
            uploaded_at=_as_utc(scan.uploaded_at),
            ai_screening_consent_version=scan.ai_screening_consent_version,
            clinical_storage_consent_version=scan.clinical_storage_consent_version,
            latest_analysis_id=latest.id if latest else None,
            latest_analysis_ref=latest.analysis_ref if latest else None,
            latest_analysis_status=latest.analysis_status if latest else None,
            predicted_grade=latest.predicted_grade if latest else None,
            predicted_label=latest.predicted_label if latest else None,
            confidence_percentage=latest.confidence_percentage if latest else None,
            image_url=f"/api/v1/scans/{scan.id}/image",
        )

    def _build_analysis_detail(
        self,
        analysis: AIAnalysis,
        *,
        include_gradcam_data_urls: bool = False,
        caller_role: Optional[str] = None,
    ) -> PersistedAnalysisDetailResponse:
        scan = analysis.scan
        # Restrict detailed clinical artifacts from Clinic Admin without clinical role
        restrict_clinical_artifacts = caller_role == ClinicRole.CLINIC_ADMIN.value

        artifacts_out: List[PersistedArtifactSummary] = []
        for art in analysis.artifacts:
            if restrict_clinical_artifacts and art.artifact_type in (
                ArtifactType.CLINICAL_RAG_METADATA.value,
                ArtifactType.VISUAL_RAG_METADATA.value,
            ):
                continue
            content_url = (
                f"/api/v1/scans/{scan.id}/artifacts/{art.id}/content"
                if art.storage_key and not restrict_clinical_artifacts
                else None
            )
            artifacts_out.append(
                PersistedArtifactSummary(
                    artifact_id=art.id,
                    artifact_type=art.artifact_type,
                    mime_type=art.mime_type,
                    file_size_bytes=art.file_size_bytes,
                    checksum_sha256=art.checksum_sha256,
                    content_url=content_url,
                    metadata=dict(art.metadata_json or {}),
                    created_at=_as_utc(art.created_at),
                )
            )

        events_out = [
            ScanTimelineEventItem(
                event_id=ev.id,
                scan_id=scan.id,
                scan_ref=scan.scan_ref,
                analysis_id=ev.ai_analysis_id,
                event_type=ev.event_type,
                status=ev.status,
                detail=ev.detail,
                occurred_at=_as_utc(ev.occurred_at),
            )
            for ev in sorted(scan.events, key=lambda e: e.occurred_at, reverse=True)
        ]

        return PersistedAnalysisDetailResponse(
            analysis_id=analysis.id,
            analysis_ref=analysis.analysis_ref,
            request_id=analysis.request_id,
            scan=self._to_scan_summary(scan),
            model_variant=analysis.model_variant,
            model_version=analysis.model_version,
            predicted_grade=None if restrict_clinical_artifacts else analysis.predicted_grade,
            predicted_label=None if restrict_clinical_artifacts else analysis.predicted_label,
            confidence=None if restrict_clinical_artifacts else analysis.confidence,
            confidence_percentage=None if restrict_clinical_artifacts else analysis.confidence_percentage,
            probabilities=[] if restrict_clinical_artifacts else list(analysis.class_probabilities or []),
            analysis_status=analysis.analysis_status,
            validation=dict(analysis.validation_summary or {}),
            explainability_status=analysis.explainability_status,
            visual_rag_status=analysis.visual_rag_status,
            clinical_rag_status=analysis.clinical_rag_status,
            warnings=[] if restrict_clinical_artifacts else list(analysis.warnings or []),
            limitations=list(analysis.limitations or []),
            processing_duration_ms=analysis.processing_duration_ms,
            error_code=analysis.error_code,
            error_message=analysis.error_message,
            artifacts=artifacts_out,
            events=events_out,
            created_at=_as_utc(analysis.created_at),
            completed_at=_as_utc(analysis.completed_at) if analysis.completed_at else None,
        )

    def get_patient_scan_history(
        self,
        *,
        actor: User,
        patient_id: uuid.UUID,
        clinic_id: Optional[uuid.UUID] = None,
        status_filter: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> ScanHistoryResponse:
        profile, caller_role, scoped_clinic_id = self._authorize_patient_read(
            actor=actor,
            target_patient_id=patient_id,
            clinic_id=clinic_id,
        )

        # Clinic staff only see scans scoped to their clinic
        effective_clinic_scope = scoped_clinic_id if caller_role != StakeholderRole.PATIENT.value else clinic_id
        rows, total = self.scans.list_scans_for_patient(
            profile.id,
            clinic_id=effective_clinic_scope,
            status_filter=status_filter,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset,
        )
        events = self.scans.list_events_for_patient(
            profile.id,
            clinic_id=effective_clinic_scope,
            limit=50,
        )

        items = [self._to_scan_summary(r) for r in rows]
        if caller_role == ClinicRole.CLINIC_ADMIN.value:
            for item in items:
                item.predicted_grade = None
                item.predicted_label = None
                item.confidence_percentage = None

        timeline = [
            ScanTimelineEventItem(
                event_id=ev.id,
                scan_id=sc.id,
                scan_ref=sc.scan_ref,
                analysis_id=ev.ai_analysis_id,
                event_type=ev.event_type,
                status=ev.status,
                detail=ev.detail,
                occurred_at=_as_utc(ev.occurred_at),
            )
            for ev, sc in events
        ]

        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="scan.history.viewed",
            resource_type="patient_profile",
            resource_id=str(profile.id),
            metadata={
                "caller_role": caller_role,
                "clinic_id": str(effective_clinic_scope) if effective_clinic_scope else None,
                "returned_count": len(items),
            },
        )
        self.session.commit()
        return ScanHistoryResponse(
            patient_id=profile.id,
            patient_ref=profile.patient_ref,
            patient_display_name=profile.display_name,
            total=total,
            limit=limit,
            offset=offset,
            items=items,
            timeline=timeline,
        )

    def get_analysis_by_identifier(
        self,
        *,
        actor: User,
        analysis_identifier: str,
    ) -> PersistedAnalysisDetailResponse:
        analysis = self.scans.get_analysis_by_identifier(analysis_identifier)
        if analysis is None or analysis.scan is None:
            raise ScreeningPersistenceError(404, "analysis_not_found", "Analysis record not found.")

        caller_role = self._authorize_scan_access(actor=actor, scan=analysis.scan)
        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="scan.analysis.viewed",
            resource_type="ai_analysis",
            resource_id=str(analysis.id),
            metadata={"caller_role": caller_role, "scan_id": str(analysis.retinal_scan_id)},
        )
        self.session.commit()
        return self._build_analysis_detail(analysis, caller_role=caller_role)

    def get_latest_analysis_for_scan(
        self,
        *,
        actor: User,
        scan_id: uuid.UUID,
    ) -> PersistedAnalysisDetailResponse:
        scan = self.scans.get_scan_by_id(scan_id)
        if scan is None:
            raise ScreeningPersistenceError(404, "scan_not_found", "Scan record not found.")
        caller_role = self._authorize_scan_access(actor=actor, scan=scan)
        if not scan.analyses:
            raise ScreeningPersistenceError(404, "analysis_not_found", "No AI analysis found for this scan.")
        latest = sorted(scan.analyses, key=lambda a: a.created_at, reverse=True)[0]
        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="scan.analysis.viewed",
            resource_type="retinal_scan",
            resource_id=str(scan.id),
            metadata={"caller_role": caller_role, "analysis_id": str(latest.id)},
        )
        self.session.commit()
        return self._build_analysis_detail(latest, caller_role=caller_role)

    def read_authorized_scan_image(
        self,
        *,
        actor: User,
        scan_id: uuid.UUID,
    ) -> Tuple[bytes, str]:
        scan = self.scans.get_scan_by_id(scan_id)
        if scan is None:
            raise ScreeningPersistenceError(404, "scan_not_found", "Scan record not found.")
        caller_role = self._authorize_scan_access(actor=actor, scan=scan)
        if caller_role == ClinicRole.CLINIC_ADMIN.value:
            raise ScreeningPersistenceError(
                403,
                "scan_image_forbidden",
                "Clinic Admin operational role cannot download clinical scan images directly.",
            )
        try:
            raw = self.storage.get_bytes(
                scan.storage_key,
                expected_sha256=scan.file_checksum_sha256,
            )
        except StorageError as exc:
            raise ScreeningPersistenceError(404, "scan_image_unavailable", str(exc)) from exc

        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="scan.image.viewed",
            resource_type="retinal_scan",
            resource_id=str(scan.id),
            metadata={"caller_role": caller_role},
        )
        self.session.commit()
        return raw, scan.mime_type

    def read_authorized_artifact_bytes(
        self,
        *,
        actor: User,
        scan_id: uuid.UUID,
        artifact_id: uuid.UUID,
    ) -> Tuple[bytes, str]:
        scan = self.scans.get_scan_by_id(scan_id)
        if scan is None:
            raise ScreeningPersistenceError(404, "scan_not_found", "Scan record not found.")
        caller_role = self._authorize_scan_access(actor=actor, scan=scan)
        if caller_role == ClinicRole.CLINIC_ADMIN.value:
            raise ScreeningPersistenceError(
                403,
                "artifact_forbidden",
                "Clinic Admin role cannot access clinical explainability image artifacts.",
            )

        artifact = self.scans.get_artifact_by_id(artifact_id)
        if artifact is None or artifact.analysis is None or artifact.analysis.retinal_scan_id != scan.id:
            raise ScreeningPersistenceError(404, "artifact_not_found", "Analysis artifact not found.")
        if not artifact.storage_key:
            raise ScreeningPersistenceError(404, "artifact_not_found", "Artifact has no binary payload.")

        try:
            raw = self.storage.get_bytes(
                artifact.storage_key,
                expected_sha256=artifact.checksum_sha256,
            )
        except StorageError as exc:
            raise ScreeningPersistenceError(404, "artifact_unavailable", str(exc)) from exc

        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="scan.artifact.viewed",
            resource_type="analysis_artifact",
            resource_id=str(artifact.id),
            metadata={"caller_role": caller_role, "artifact_type": artifact.artifact_type},
        )
        self.session.commit()
        return raw, artifact.mime_type or "image/png"
