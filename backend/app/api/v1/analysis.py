"""Unified end-to-end retinal analysis orchestration and persistent screening API route."""

from __future__ import annotations

import logging
import math
import time
from typing import Optional
import uuid

from fastapi import APIRouter, File, Form, Header, HTTPException, Request, UploadFile, status
from fastapi.responses import JSONResponse

from backend.app.api.deps import get_optional_current_user, require_csrf_if_cookie_auth
from backend.app.api.v1.clinical_rag import _resolve_clinical_rag_service
from backend.app.api.v1.predict import (
    MIN_IMAGE_DIMENSION_PX,
    _decode_rgb_image,
    _read_bounded_upload,
    _to_validation_summary,
    _validate_upload_metadata,
)
from backend.app.api.v1.visual_rag import _resolve_visual_services
from backend.app.core.config import Settings, get_settings
from backend.app.core.database import DatabaseNotConfiguredError
from backend.app.db.session import resolve_db_manager
from backend.app.schemas.analysis import AnalysisErrorDetail, UnifiedAnalysisResponse
from backend.app.schemas.predict import ValidationSummary
from backend.app.services.analysis_orchestrator import AnalysisOrchestrator
from backend.app.services.gradcam_service import GradCAMService
from backend.app.services.image_validation_service import ImageValidationService
from backend.app.services.model_service import (
    ModelLoadError,
    ModelNotReadyError,
    ModelService,
    UnsupportedModelVariantError,
)
from backend.app.services.scan_persistence_service import (
    ScanPersistenceService,
    ScreeningPersistenceError,
)
from backend.app.services.storage_service import StorageBackend, build_storage_service
from backend.app.services.visual_rag_service import compute_image_bytes_sha256

logger = logging.getLogger(__name__)

router = APIRouter(tags=["analysis"])


def _error_response(
    status_code: int,
    code: str,
    message: str,
    validation: Optional[ValidationSummary] = None,
) -> JSONResponse:
    detail = AnalysisErrorDetail(code=code, message=message, validation=validation)
    return JSONResponse(status_code=status_code, content={"detail": detail.model_dump()})


def _normalize_eye_side(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    mapping = {
        "od": "OD",
        "right": "OD",
        "right eye (od)": "OD",
        "os": "OS",
        "left": "OS",
        "left eye (os)": "OS",
        "ou": "OU",
        "bilateral": "OU",
        "bilateral (ou)": "OU",
    }
    normalized = mapping.get(cleaned.lower())
    if normalized is None:
        raise ValueError("eye_side must be one of OD, OS, OU, Right Eye (OD), Left Eye (OS), or Bilateral (OU).")
    return normalized


def _resolve_orchestrator_dependencies(
    request: Request,
) -> tuple[Settings, ImageValidationService, AnalysisOrchestrator, StorageBackend]:
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()

    _, validation_service, visual_rag_service = _resolve_visual_services(request)
    clinical_rag_service = _resolve_clinical_rag_service(request)

    model_service = getattr(request.app.state, "model_service", None)
    if model_service is None:
        model_service = ModelService(
            model_dir=settings.model_dir,
            default_variant=settings.default_model_variant,
            device_preference=settings.device,
        )
        request.app.state.model_service = model_service

    gradcam_service = getattr(request.app.state, "gradcam_service", None)
    if gradcam_service is None:
        gradcam_service = GradCAMService()
        request.app.state.gradcam_service = gradcam_service

    storage_service: Optional[StorageBackend] = getattr(request.app.state, "storage_service", None)
    if storage_service is None:
        storage_service = build_storage_service(settings)
        request.app.state.storage_service = storage_service

    orchestrator = getattr(request.app.state, "analysis_orchestrator", None)
    if (
        orchestrator is None
        or orchestrator.model_service is not model_service
        or orchestrator.gradcam_service is not gradcam_service
        or orchestrator.visual_rag_service is not visual_rag_service
        or orchestrator.clinical_rag_service is not clinical_rag_service
    ):
        orchestrator = AnalysisOrchestrator(
            model_service=model_service,
            gradcam_service=gradcam_service,
            visual_rag_service=visual_rag_service,
            clinical_rag_service=clinical_rag_service,
        )
        request.app.state.analysis_orchestrator = orchestrator

    return settings, validation_service, orchestrator, storage_service


@router.post(
    "/analysis",
    response_model=UnifiedAnalysisResponse,
    summary="Run unified DR prediction, Grad-CAM, Visual RAG, and optional Clinical RAG",
    responses={
        400: {"model": AnalysisErrorDetail, "description": "Unsupported format, variant, or corrupted image"},
        401: {"model": AnalysisErrorDetail, "description": "Authentication required for persistent screening"},
        403: {"model": AnalysisErrorDetail, "description": "Role or consent requirement denied"},
        409: {"model": AnalysisErrorDetail, "description": "Idempotency key conflict"},
        413: {"model": AnalysisErrorDetail, "description": "Upload exceeds size limit"},
        422: {"model": AnalysisErrorDetail, "description": "Failed quality/OOD gate or invalid query parameters"},
        503: {"model": AnalysisErrorDetail, "description": "Core prediction checkpoint or storage unavailable"},
        500: {"model": AnalysisErrorDetail, "description": "Unexpected orchestration failure"},
    },
)
async def run_unified_analysis(
    request: Request,
    file: UploadFile = File(..., description="Retinal fundus image (PNG, JPEG, BMP, TIFF, WEBP)"),
    clinical_question: Optional[str] = Form(
        default=None,
        description="Optional clinical question routed to Clinical RAG; omitted returns status='skipped'",
    ),
    top_k: int = Form(default=5, description="Reference cases / citations top-K limit (1-20)"),
    icdr_grade: Optional[int] = Form(
        default=None, description="Optional ICDR grade filter (0-4) for Visual RAG retrieval"
    ),
    model_variant: Optional[str] = Form(default=None, description="CNN-CBAM backbone variant"),
    use_ben_graham: bool = Form(default=True, description="Apply Ben Graham 224x224 normalization"),
    include_gradcam: bool = Form(default=True, description="Compute Grad-CAM spatial heatmap and overlay"),
    overlay_opacity: Optional[float] = Form(default=None, description="Grad-CAM overlay opacity in [0.0, 1.0]"),
    target_class: Optional[int] = Form(default=None, description="Optional Grad-CAM target grade (0-4)"),
    patient_id: Optional[str] = Form(default=None, description="Target PatientProfile UUID for persistent screening"),
    clinic_id: Optional[str] = Form(default=None, description="Target Clinic UUID for clinic-scoped screening"),
    eye_side: Optional[str] = Form(default=None, description="Optional eye laterality (OD, OS, OU)"),
    persist_scan: bool = Form(default=False, description="Persist RetinalScan, AIAnalysis, and private artifacts"),
    idempotency_key: Optional[str] = Form(default=None, description="Optional idempotency key for duplicate protection"),
    idempotency_header: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    """
    Execute unified retinal fundus analysis via one request without internal HTTP calls.

    - When `persist_scan=True` or `patient_id`/`clinic_id` are supplied, strictly enforces
      authentication, CSRF (on cookie auth), RBAC, clinic enrollment, and active patient
      consents (`ai_screening` + `clinical_data_storage`) before storing private files and
      persisting `RetinalScan` + `AIAnalysis` + `AnalysisArtifact`.
    - Core model checkpoints (`ModelNotReadyError` / `ModelLoadError`) fail safely with `503`.
    """
    settings, validation_service, orchestrator, storage_service = _resolve_orchestrator_dependencies(request)

    should_persist = bool(persist_scan or (patient_id and patient_id.strip()) or (clinic_id and clinic_id.strip()))
    resolved_idempotency = (idempotency_key or idempotency_header or "").strip() or None
    if resolved_idempotency and len(resolved_idempotency) > 128:
        return _error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="invalid_parameters",
            message="idempotency_key must not exceed 128 characters.",
        )

    try:
        # Parse UUIDs & eye laterality cleanly
        parsed_patient_id: Optional[uuid.UUID] = None
        if patient_id and patient_id.strip():
            try:
                parsed_patient_id = uuid.UUID(patient_id.strip())
            except ValueError:
                return _error_response(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="invalid_parameters",
                    message="patient_id must be a valid UUID.",
                )

        parsed_clinic_id: Optional[uuid.UUID] = None
        if clinic_id and clinic_id.strip():
            try:
                parsed_clinic_id = uuid.UUID(clinic_id.strip())
            except ValueError:
                return _error_response(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="invalid_parameters",
                    message="clinic_id must be a valid UUID.",
                )

        try:
            normalized_eye = _normalize_eye_side(eye_side)
        except ValueError as exc:
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_parameters",
                message=str(exc),
            )

        # 1. Validate form parameters upfront
        if top_k < 1 or top_k > 20:
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_parameters",
                message="top_k must be an integer between 1 and 20.",
            )

        if icdr_grade is not None and not (0 <= icdr_grade <= 4):
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="unsupported_filter",
                message="icdr_grade filter must be an integer between 0 and 4.",
            )

        effective_opacity = (
            settings.default_gradcam_opacity if overlay_opacity is None else float(overlay_opacity)
        )
        if not math.isfinite(effective_opacity) or not (0.0 <= effective_opacity <= 1.0):
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_parameters",
                message="overlay_opacity must be a finite number between 0.0 and 1.0.",
            )

        if target_class is not None and not (0 <= target_class <= 4):
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_parameters",
                message="target_class must be an integer between 0 and 4.",
            )

        normalized_question: Optional[str] = None
        if clinical_question is not None:
            cleaned_q = clinical_question.strip()
            if len(cleaned_q) < 3 or len(cleaned_q) > 1000:
                return _error_response(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="invalid_clinical_question",
                    message="When supplied, clinical_question must be between 3 and 1000 non-whitespace characters.",
                )
            normalized_question = cleaned_q

        # 2. Enforce Auth, CSRF, RBAC, and Consent BEFORE validating/storing persistent medical scans
        db_session = None
        screening_ctx = None
        persistence_service: Optional[ScanPersistenceService] = None

        if should_persist:
            require_csrf_if_cookie_auth(request, settings)
            db_manager = resolve_db_manager(request)
            if not db_manager.configured:
                raise DatabaseNotConfiguredError(
                    "Relational database is not configured. Set DATABASE_URL to persist scans."
                )
            db_session = db_manager.create_session()
            try:
                actor = get_optional_current_user(request=request, settings=settings, db=db_session)
                if actor is None:
                    db_session.close()
                    return _error_response(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        code="authentication_required",
                        message="Authentication is required to submit a persistent retinal screening.",
                    )

                persistence_service = ScanPersistenceService(session=db_session, storage=storage_service)
                screening_ctx = persistence_service.authorize_screening_upload(
                    actor=actor,
                    patient_id=parsed_patient_id,
                    clinic_id=parsed_clinic_id,
                )
            except ScreeningPersistenceError as exc:
                db_session.close()
                return _error_response(
                    status_code=exc.status_code,
                    code=exc.code,
                    message=exc.message,
                )
            except Exception:
                db_session.close()
                raise

        try:
            # 3. Validate file metadata and bounded size
            metadata_err = _validate_upload_metadata(file)
            if metadata_err is not None:
                return _error_response(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="unsupported_format",
                    message=metadata_err,
                )

            max_upload_bytes = int(settings.max_upload_size_mb) * 1024 * 1024
            try:
                raw_bytes = await _read_bounded_upload(file, max_upload_bytes)
            except HTTPException as exc:
                if exc.status_code == status.HTTP_413_CONTENT_TOO_LARGE:
                    return _error_response(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        code="payload_too_large",
                        message=(
                            f"Uploaded image exceeds maximum allowed size of "
                            f"{settings.max_upload_size_mb} MB."
                        ),
                    )
                raise

            if not raw_bytes:
                return _error_response(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="empty_upload",
                    message="Uploaded file is empty.",
                )

            # 4. Validate model variant early
            resolved_variant = model_variant or orchestrator.model_service.default_variant
            try:
                orchestrator.model_service._validate_variant(resolved_variant)
            except UnsupportedModelVariantError as exc:
                return _error_response(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="unsupported_model_variant",
                    message=str(exc),
                )

            # 5. Run image quality & OOD validation gate once
            val_start = time.perf_counter()
            validation_result = validation_service.validate(raw_bytes)
            validation_duration_ms = (time.perf_counter() - val_start) * 1000.0
            validation_summary = _to_validation_summary(validation_result)

            if validation_result.category == "invalid":
                if persistence_service is not None and screening_ctx is not None:
                    persistence_service.audit.record_audit_log(
                        user_id=screening_ctx.actor.id,
                        event_type="scan.validation_rejected",
                        resource_type="patient_profile",
                        resource_id=str(screening_ctx.patient.id),
                        metadata={"category": "invalid"},
                    )
                    db_session.commit()
                return _error_response(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_image",
                    message=validation_result.reason,
                    validation=validation_summary,
                )

            if not validation_result.is_valid:
                if persistence_service is not None and screening_ctx is not None:
                    persistence_service.audit.record_audit_log(
                        user_id=screening_ctx.actor.id,
                        event_type="scan.validation_rejected",
                        resource_type="patient_profile",
                        resource_id=str(screening_ctx.patient.id),
                        metadata={"category": validation_result.category},
                    )
                    db_session.commit()
                return _error_response(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code=f"validation_{validation_result.category}",
                    message=validation_result.reason,
                    validation=validation_summary,
                )

            # 6. Decode EXIF-normalized RGB image once & check dimensions
            try:
                pil_image = _decode_rgb_image(raw_bytes)
            except ValueError as exc:
                return _error_response(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_image",
                    message=str(exc),
                    validation=validation_summary,
                )

            width, height = pil_image.size
            if width < MIN_IMAGE_DIMENSION_PX or height < MIN_IMAGE_DIMENSION_PX:
                pil_image.close()
                return _error_response(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="invalid_dimensions",
                    message=(
                        f"Image dimensions ({width}x{height}) are too small; "
                        f"minimum {MIN_IMAGE_DIMENSION_PX}x{MIN_IMAGE_DIMENSION_PX} pixels required."
                    ),
                    validation=validation_summary,
                )

            query_sha256 = compute_image_bytes_sha256(raw_bytes)

            # 7. Execute orchestrated analysis (with persistence when requested)
            try:
                if should_persist and persistence_service is not None and screening_ctx is not None:
                    return persistence_service.execute_and_persist_screening(
                        ctx=screening_ctx,
                        orchestrator=orchestrator,
                        raw_bytes=raw_bytes,
                        pil_image=pil_image,
                        validation_result=validation_result,
                        validation_summary=validation_summary,
                        validation_duration_ms=validation_duration_ms,
                        query_sha256=query_sha256,
                        original_filename=file.filename or "retinal_scan.png",
                        mime_type=(file.content_type or "image/png").lower(),
                        eye_side=normalized_eye,
                        idempotency_key=resolved_idempotency,
                        model_variant=resolved_variant,
                        use_ben_graham=use_ben_graham,
                        include_gradcam=include_gradcam,
                        overlay_opacity=effective_opacity,
                        target_class=target_class,
                        top_k=top_k,
                        icdr_grade_filter=icdr_grade,
                        clinical_question=normalized_question,
                    )

                del raw_bytes
                return orchestrator.run_analysis(
                    pil_image=pil_image,
                    validation_result=validation_result,
                    validation_duration_ms=validation_duration_ms,
                    query_sha256=query_sha256,
                    model_variant=resolved_variant,
                    use_ben_graham=use_ben_graham,
                    include_gradcam=include_gradcam,
                    overlay_opacity=effective_opacity,
                    target_class=target_class,
                    top_k=top_k,
                    icdr_grade_filter=icdr_grade,
                    clinical_question=normalized_question,
                )
            except ScreeningPersistenceError as exc:
                return _error_response(
                    status_code=exc.status_code,
                    code=exc.code,
                    message=exc.message,
                )
            except ModelNotReadyError:
                logger.error("Model '%s' checkpoint unavailable for unified analysis.", resolved_variant)
                return _error_response(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    code="model_not_ready",
                    message=(
                        f"Trained model weights for variant '{resolved_variant}' are unavailable. "
                        "Clinical prediction cannot be performed."
                    ),
                )
            except ModelLoadError as exc:
                logger.error("Model '%s' load failed during unified analysis: %s", resolved_variant, exc)
                return _error_response(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    code="model_load_failed",
                    message=(
                        f"Trained model weights for variant '{resolved_variant}' failed integrity "
                        "loading. Clinical prediction cannot be performed."
                    ),
                )
            finally:
                pil_image.close()
        finally:
            if db_session is not None:
                db_session.close()
    except HTTPException:
        raise
    except DatabaseNotConfiguredError:
        raise
    except Exception:
        logger.exception("Unhandled error in /api/v1/analysis.")
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="analysis_orchestration_error",
            message="An internal error occurred while executing unified retinal analysis.",
        )
    finally:
        await file.close()
