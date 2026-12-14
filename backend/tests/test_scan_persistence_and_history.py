"""End-to-end verification tests for Prompt 13: Scan Persistence, Private Storage, Consent, RBAC, and History."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from backend.app.core.config import Settings
from backend.app.core.security import hash_password
from backend.app.db.session import DatabaseSessionManager
from backend.app.main import create_app
from backend.app.models import (
    AIAnalysis,
    AnalysisArtifact,
    AnalysisEvent,
    ArtifactType,
    AssociationStatus,
    AuditLog,
    Clinic,
    ClinicMembership,
    ClinicRole,
    ConsentStatus,
    ConsentType,
    MembershipStatus,
    PatientClinicAssociation,
    PatientConsent,
    PatientProfile,
    RetinalScan,
    ScanProcessingStatus,
    StakeholderRole,
    User,
)
from backend.app.schemas.analysis import (
    AnalysisMetadata,
    ClinicalEvidenceModuleOutput,
    ExplainabilityModuleOutput,
    PredictionModuleOutput,
    UnifiedAnalysisPayload,
    UnifiedAnalysisResponse,
    VisualRetrievalModuleOutput,
)
from backend.app.schemas.clinical_rag import (
    RetrievalMetadata,
    RetrievedChunkItem,
    VerifiedCitationItem,
)
from backend.app.schemas.predict import (
    GradCAMPayload,
    ImageDimensions,
    ModelMetadataPayload,
    ProbabilityItem,
    ValidationSummary,
)
from backend.app.schemas.visual_rag import VisualReferenceMatchItem
from backend.app.services.image_validation_service import (
    ImageValidationResult,
    ImageValidationService,
)
from backend.app.services.model_service import (
    ModelNotReadyError,
    UnsupportedModelVariantError,
)
from backend.app.services.storage_service import (
    LocalPrivateStorage,
    S3PrivateStoragePlaceholder,
    StorageError,
)
from backend.tests._db_test_utils import (
    prepare_migrated_test_db,
    reset_postgres_tables,
    resolve_test_database_url,
)
from backend.tests.test_visual_embedding_service import _make_retinal_image

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = REPO_ROOT / "backend" / "alembic.ini"


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_1px_png_data_url() -> str:
    img = Image.new("RGB", (4, 4), color=(180, 75, 45))
    raw = _to_png_bytes(img)
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


class _StubImageValidationService(ImageValidationService):
    """Deterministic retinal image quality/OOD validator for persistence tests."""

    def __init__(self, *, valid: bool = True) -> None:
        self._valid = valid

    def validate(self, image_bytes: bytes) -> ImageValidationResult:
        if self._valid:
            return ImageValidationResult(
                is_valid=True,
                category="valid",
                reason="Retinal fundus image passed quality and OOD checks.",
                passed_checks=["grayscale_std", "foreground_ratio", "rgb_channel_diff", "red_blue_ratio", "laplacian_var"],
                failed_checks=[],
                metrics={
                    "grayscale_std": 42.5,
                    "foreground_ratio": 0.68,
                    "rgb_channel_diff": 24.0,
                    "red_blue_ratio": 1.85,
                    "laplacian_var": 195.0,
                },
            )
        return ImageValidationResult(
            is_valid=False,
            category="ood",
            reason="Uploaded image failed retinal fundus domain check.",
            passed_checks=[],
            failed_checks=["red_blue_ratio"],
            metrics={"red_blue_ratio": 0.85, "laplacian_var": 12.0},
        )


class _StubModelService:
    """Minimal ModelService stub supporting variant validation cleanly."""

    default_variant = "efficientnet_b0"

    def _validate_variant(self, variant: str) -> str:
        if variant not in {"efficientnet_b0", "densenet121", "resnet50"}:
            raise UnsupportedModelVariantError(f"Unsupported model variant: {variant}")
        return variant


class _StubAnalysisOrchestrator:
    """Stub AnalysisOrchestrator producing realistic, valid UnifiedAnalysisResponse contracts."""

    def __init__(self, *, fail_mode: str | None = None, gradcam_data_url: str | None = None) -> None:
        self.model_service = _StubModelService()
        self.gradcam_service = object()
        self.visual_rag_service = object()
        self.clinical_rag_service = object()
        self.fail_mode = fail_mode
        self.gradcam_data_url = gradcam_data_url or _make_1px_png_data_url()
        self.calls: int = 0

    def run_analysis(
        self,
        *,
        pil_image: Image.Image,
        validation_result: ImageValidationResult,
        validation_duration_ms: float,
        query_sha256: str,
        model_variant: str,
        use_ben_graham: bool,
        include_gradcam: bool,
        overlay_opacity: float,
        target_class: int | None,
        top_k: int,
        icdr_grade_filter: int | None,
        clinical_question: str | None,
    ) -> UnifiedAnalysisResponse:
        self.calls += 1
        if self.fail_mode == "model_not_ready":
            raise ModelNotReadyError("Trained efficientnet_b0 checkpoint missing cleanly.")

        width, height = pil_image.size
        data_url = self.gradcam_data_url
        prediction = PredictionModuleOutput(
            status="completed",
            analysis_id=f"anl-{uuid.uuid4().hex[:8]}",
            predicted_grade=2,
            predicted_label="Moderate",
            confidence=0.842,
            confidence_percentage=84.2,
            probabilities=[
                ProbabilityItem(grade=0, label="No DR", probability=0.05, percentage=5.0),
                ProbabilityItem(grade=1, label="Mild", probability=0.07, percentage=7.0),
                ProbabilityItem(grade=2, label="Moderate", probability=0.842, percentage=84.2),
                ProbabilityItem(grade=3, label="Severe", probability=0.03, percentage=3.0),
                ProbabilityItem(grade=4, label="Proliferative DR", probability=0.008, percentage=0.8),
            ],
            model=ModelMetadataPayload(
                variant=model_variant,
                architecture="HybridDRPredictor (CNN Backbone + CBAM)",
                device="cpu",
                use_ben_graham=use_ben_graham,
            ),
            duration_ms=42.5,
        )
        explainability = ExplainabilityModuleOutput(
            status="completed" if include_gradcam else "skipped",
            gradcam=(
                GradCAMPayload(
                    target_class=2,
                    target_class_label="Moderate",
                    target_layer="features.8.0",
                    activation_shape=[1, 1280, 7, 7],
                    heatmap_dimensions=ImageDimensions(width=width, height=height),
                    overlay_opacity=overlay_opacity,
                    heatmap_data_url=data_url,
                    overlay_data_url=data_url,
                )
                if include_gradcam
                else None
            ),
            duration_ms=18.2 if include_gradcam else 0.0,
        )
        visual_retrieval = VisualRetrievalModuleOutput(
            status="completed",
            query_id="vq-101",
            query_embedding_model="HybridDRPredictor",
            query_embedding_version="1.0",
            embedding_dimension=1280,
            model_fingerprint="fp-test-1280",
            distance_metric="cosine",
            index_version="idrid-v1",
            total_reference_cases_searched=408,
            requested_top_k=top_k,
            returned_count=1,
            no_relevant_match=False,
            similar_cases=[
                VisualReferenceMatchItem(
                    retrieval_rank=1,
                    case_id="IDRiD_042",
                    dataset_name="IDRiD Reference Corpus",
                    similarity_score=0.912,
                    distance=0.088,
                    icdr_grade=2,
                    icdr_label="Moderate",
                    image_reference="IDRiD_042.jpg",
                )
            ],
            duration_ms=11.4,
        )
        if clinical_question:
            clinical_evidence = ClinicalEvidenceModuleOutput(
                status="completed",
                query_id="crag-101",
                question=clinical_question,
                answer_status="grounded",
                evidence_sufficient=True,
                answer="Moderate NPDR warrants dilated exam follow-up in 3 to 6 months per ICO guidelines.",
                citations=[
                    VerifiedCitationItem(
                        citation_id="CIT-1",
                        chunk_id="chunk-ico-01",
                        document_id="doc-ico-2018",
                        document_title="ICO Guidelines for Diabetic Eye Care",
                        organization="International Council of Ophthalmology",
                        publication_year=2018,
                        page_number=14,
                        section="Follow-Up Intervals",
                        source_url="https://icoph.org/guidelines",
                        supporting_excerpt="Patients with moderate NPDR should be re-examined every 3 to 6 months.",
                    )
                ],
                retrieved_chunks=[
                    RetrievedChunkItem(
                        chunk_id="chunk-ico-01",
                        document_id="doc-ico-2018",
                        document_title="ICO Guidelines for Diabetic Eye Care",
                        page_number=14,
                        section="Follow-Up Intervals",
                        content="Patients with moderate NPDR should be re-examined every 3 to 6 months.",
                        rank=1,
                        semantic_score=0.88,
                        bm25_score=9.4,
                        rrf_score=0.032,
                    )
                ],
                retrieval_metadata=RetrievalMetadata(
                    embedding_model="BAAI/bge-small-en-v1.5",
                    vector_backend="faiss",
                    generation_mode="extractive_grounded",
                    total_indexed_chunks=120,
                    total_indexed_documents=12,
                    conflict_detected=False,
                ),
                duration_ms=25.0,
            )
        else:
            clinical_evidence = ClinicalEvidenceModuleOutput(
                status="skipped",
                reason="No clinical_question was supplied.",
                duration_ms=0.0,
            )

        return UnifiedAnalysisResponse(
            request_id=f"req-{uuid.uuid4().hex[:12]}",
            status="completed",
            validation=ValidationSummary(
                is_valid=True,
                category=validation_result.category,
                reason=validation_result.reason,
                passed_checks=validation_result.passed_checks,
                failed_checks=validation_result.failed_checks,
                metrics=validation_result.metrics,
                thresholds=validation_result.thresholds,
            ),
            image_dimensions=ImageDimensions(width=width, height=height),
            analysis=UnifiedAnalysisPayload(
                prediction=prediction,
                explainability=explainability,
                visual_retrieval=visual_retrieval,
                clinical_evidence=clinical_evidence,
            ),
            metadata=AnalysisMetadata(
                validation_duration_ms=validation_duration_ms,
                shared_preprocessing_reused=True,
                model_variant_requested=model_variant,
                use_ben_graham=use_ben_graham,
                top_k_requested=top_k,
                icdr_grade_filter=icdr_grade_filter,
            ),
            processing_duration_ms=97.1,
        )


class TestStorageAbstraction(unittest.TestCase):
    """Security & integrity checks for LocalPrivateStorage and future S3 placeholder."""

    def test_private_storage_writes_reads_deletes_and_blocks_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = LocalPrivateStorage(Path(tmpdir) / "private_store")
            payload = b"\x89PNG\r\n\x1a\nfake-image-bytes"

            stored = storage.put_bytes("scans/patient-1/test.png", payload, "image/png")
            self.assertEqual(stored.provider, "local_private")
            self.assertEqual(stored.size_bytes, len(payload))
            self.assertEqual(storage.get_bytes(stored.storage_key, expected_sha256=stored.checksum_sha256), payload)

            # Checksum mismatch triggers integrity error
            with self.assertRaises(StorageError):
                storage.get_bytes(stored.storage_key, expected_sha256="0" * 64)

            # Traversal and absolute paths rejected cleanly
            for bad_key in ("../secret.png", "../../etc/passwd", "/abs/path.png", "foo\x00bar.png"):
                with self.assertRaises(StorageError):
                    storage.put_bytes(bad_key, payload, "image/png")
                with self.assertRaises(StorageError):
                    storage.get_bytes(bad_key)

            self.assertTrue(storage.delete_object(stored.storage_key))
            self.assertFalse(storage.delete_object(stored.storage_key))

    def test_s3_placeholder_raises_explicit_error(self) -> None:
        s3 = S3PrivateStoragePlaceholder(bucket="prod-retina-private", region="us-east-1")
        with self.assertRaises(StorageError):
            s3.put_bytes("scans/a.png", b"123", "image/png")


class TestScanPersistenceAndHistory(unittest.TestCase):
    """Full end-to-end API, RBAC, IDOR, consent, idempotency, cleanup, and history verification."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp_dir.cleanup)

        tmp_path = Path(self._tmp_dir.name)
        self.db_url, self.is_postgres = resolve_test_database_url(
            self._tmp_dir.name, "test_scan_persistence.db"
        )
        prepare_migrated_test_db(self.db_url, ALEMBIC_INI, is_postgres=self.is_postgres)
        if self.is_postgres:
            self.addCleanup(lambda: reset_postgres_tables(self.db_url))

        self.storage_dir = tmp_path / "private_scan_storage"
        self.settings = Settings(
            environment="test",
            database_url=self.db_url,
            auth_jwt_secret="scan-persistence-test-jwt-secret-32chars!",
            auto_load_model_on_startup=False,
            rag_auto_initialize_on_startup=False,
            visual_auto_load_index_on_startup=False,
            storage_backend="local_private",
            private_storage_dir=self.storage_dir,
        )
        self.app = create_app(self.settings)
        self.db_manager = DatabaseSessionManager(settings=self.settings, database_url=self.db_url)
        self.app.state.db_manager = self.db_manager
        self.orchestrator = _StubAnalysisOrchestrator()
        self._attach_orchestrator(self.orchestrator)
        self.app.state.image_validation_service = _StubImageValidationService(valid=True)

        self.client = TestClient(self.app)
        self.addCleanup(self.db_manager.dispose)
        self.addCleanup(self.client.close)

        self._seed_entities()

    def _attach_orchestrator(self, orchestrator: _StubAnalysisOrchestrator) -> None:
        self.app.state.analysis_orchestrator = orchestrator
        self.app.state.model_service = orchestrator.model_service
        self.app.state.gradcam_service = orchestrator.gradcam_service
        self.app.state.visual_rag_service = orchestrator.visual_rag_service
        self.app.state.clinical_rag_service = orchestrator.clinical_rag_service

    def _seed_entities(self) -> None:
        with self.db_manager.session_scope() as session:
            clinic_a = Clinic(name="Eye Institute A", slug="eye-a-p13")
            clinic_b = Clinic(name="Eye Institute B", slug="eye-b-p13")

            patient_user = User(
                full_name="Pat One",
                email="pat1@example.org",
                password_hash=hash_password("PatientPass1"),
                system_role=StakeholderRole.PATIENT.value,
                is_active=True,
                is_verified=True,
            )
            other_patient_user = User(
                full_name="Pat Two",
                email="pat2@example.org",
                password_hash=hash_password("PatientPass2"),
                system_role=StakeholderRole.PATIENT.value,
                is_active=True,
                is_verified=True,
            )
            tech_a = User(
                full_name="Tech A",
                email="tech.a@clinic.org",
                password_hash=hash_password("TechPass1"),
                system_role=None,
                is_active=True,
                is_verified=True,
            )
            ophth_a = User(
                full_name="Dr Eye A",
                email="doc.a@clinic.org",
                password_hash=hash_password("DocPass1"),
                system_role=None,
                is_active=True,
                is_verified=True,
            )
            ophth_b = User(
                full_name="Dr Eye B",
                email="doc.b@clinic.org",
                password_hash=hash_password("DocPass1"),
                system_role=None,
                is_active=True,
                is_verified=True,
            )
            admin_a = User(
                full_name="Clinic Admin A",
                email="cadmin.a@clinic.org",
                password_hash=hash_password("AdminPass1"),
                system_role=None,
                is_active=True,
                is_verified=True,
            )
            researcher = User(
                full_name="Researcher R",
                email="res@research.org",
                password_hash=hash_password("ResearchPass1"),
                system_role=StakeholderRole.RESEARCHER.value,
                is_active=True,
                is_verified=True,
            )
            super_admin = User(
                full_name="Super Admin",
                email="super@platform.org",
                password_hash=hash_password("SuperPass1"),
                system_role=StakeholderRole.SUPER_ADMIN.value,
                is_active=True,
                is_verified=True,
            )
            session.add_all(
                [clinic_a, clinic_b, patient_user, other_patient_user, tech_a, ophth_a, ophth_b, admin_a, researcher, super_admin]
            )
            session.flush()

            session.add_all(
                [
                    ClinicMembership(user_id=tech_a.id, clinic_id=clinic_a.id, role=ClinicRole.TECHNICIAN.value, membership_status=MembershipStatus.ACTIVE.value),
                    ClinicMembership(user_id=ophth_a.id, clinic_id=clinic_a.id, role=ClinicRole.OPHTHALMOLOGIST.value, membership_status=MembershipStatus.ACTIVE.value),
                    ClinicMembership(user_id=ophth_b.id, clinic_id=clinic_b.id, role=ClinicRole.OPHTHALMOLOGIST.value, membership_status=MembershipStatus.ACTIVE.value),
                    ClinicMembership(user_id=admin_a.id, clinic_id=clinic_a.id, role=ClinicRole.CLINIC_ADMIN.value, membership_status=MembershipStatus.ACTIVE.value),
                ]
            )

            pat1 = PatientProfile(user_id=patient_user.id, patient_ref="PT-P13-001", display_name="Pat One")
            pat2 = PatientProfile(user_id=other_patient_user.id, patient_ref="PT-P13-002", display_name="Pat Two")
            session.add_all([pat1, pat2])
            session.flush()

            session.add(
                PatientClinicAssociation(
                    patient_id=pat1.id,
                    clinic_id=clinic_a.id,
                    association_status=AssociationStatus.ACTIVE.value,
                    enrolled_by_user_id=admin_a.id,
                )
            )
            session.add_all(
                [
                    PatientConsent(
                        patient_id=pat1.id,
                        clinic_id=clinic_a.id,
                        consent_type=ConsentType.AI_SCREENING.value,
                        purpose="AI diabetic retinopathy screening",
                        document_version="v1.1",
                        status=ConsentStatus.GRANTED.value,
                        recorded_by_user_id=patient_user.id,
                    ),
                    PatientConsent(
                        patient_id=pat1.id,
                        clinic_id=clinic_a.id,
                        consent_type=ConsentType.CLINICAL_DATA_STORAGE.value,
                        purpose="Private clinical fundus image & analysis storage",
                        document_version="v2.0",
                        status=ConsentStatus.GRANTED.value,
                        recorded_by_user_id=patient_user.id,
                    ),
                ]
            )
            session.commit()

            self.clinic_a_id = str(clinic_a.id)
            self.clinic_b_id = str(clinic_b.id)
            self.pat1_id = str(pat1.id)
            self.pat2_id = str(pat2.id)
            self.pat1_user_id = patient_user.id

    def _login(self, email: str, password: str) -> dict[str, str]:
        self.client.cookies.clear()
        resp = self.client.post("/api/v1/auth/login", json={"email": email, "password": password})
        self.assertEqual(resp.status_code, 200, resp.text)
        csrf = self.client.cookies.get(self.settings.auth_csrf_cookie_name) or ""
        self.assertTrue(csrf)
        return {self.settings.auth_csrf_header_name: csrf}

    def _sample_retinal_bytes(self, seed: int = 7) -> bytes:
        return _to_png_bytes(_make_retinal_image(seed=seed))

    def test_persistent_patient_screening_storage_consent_history_and_artifacts(self) -> None:
        headers = self._login("pat1@example.org", "PatientPass1")
        raw_img = self._sample_retinal_bytes()

        resp = self.client.post(
            "/api/v1/analysis",
            headers=headers,
            files={"file": ("left_eye_fundus.png", raw_img, "image/png")},
            data={
                "persist_scan": "true",
                "eye_side": "Left Eye (OS)",
                "clinical_question": "What follow-up interval applies to moderate NPDR?",
                "idempotency_key": "idem-pat1-os-001",
            },
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["status"], "completed")
        self.assertIsNotNone(body["scan_id"])
        self.assertIsNotNone(body["persisted_analysis_id"])
        self.assertEqual(body["patient_id"], self.pat1_id)
        self.assertEqual(body["analysis"]["prediction"]["predicted_grade"], 2)

        scan_id = body["scan_id"]
        analysis_id = body["persisted_analysis_id"]

        # Verify database state: no raw PNG binary stored in SQL columns & consent versions snapshotted
        with self.db_manager.session_scope() as session:
            scan = session.get(RetinalScan, uuid.UUID(scan_id))
            self.assertIsNotNone(scan)
            self.assertEqual(scan.eye_side, "OS")
            self.assertEqual(scan.ai_screening_consent_version, "v1.1")
            self.assertEqual(scan.clinical_storage_consent_version, "v2.0")
            self.assertEqual(scan.processing_status, ScanProcessingStatus.COMPLETED.value)
            self.assertTrue(len(scan.file_checksum_sha256) == 64)
            # Stored object exists privately on disk
            self.assertTrue((self.storage_dir / scan.storage_key).is_file())

            # Research consent remains independent / NOT granted automatically
            research_consents = list(
                session.scalars(
                    select(PatientConsent).where(
                        PatientConsent.patient_id == uuid.UUID(self.pat1_id),
                        PatientConsent.consent_type == ConsentType.RESEARCH_DEIDENTIFIED.value,
                    )
                )
            )
            self.assertEqual(research_consents, [])

            analysis_row = session.get(AIAnalysis, uuid.UUID(analysis_id))
            self.assertIsNotNone(analysis_row)
            self.assertEqual(analysis_row.predicted_grade, 2)

            artifacts = list(
                session.scalars(
                    select(AnalysisArtifact).where(AnalysisArtifact.ai_analysis_id == analysis_row.id)
                )
            )
            artifact_types = {a.artifact_type for a in artifacts}
            self.assertIn(ArtifactType.GRADCAM_HEATMAP.value, artifact_types)
            self.assertIn(ArtifactType.GRADCAM_OVERLAY.value, artifact_types)
            self.assertIn(ArtifactType.VISUAL_RAG_METADATA.value, artifact_types)
            self.assertIn(ArtifactType.CLINICAL_RAG_METADATA.value, artifact_types)
            for art in artifacts:
                if art.artifact_type in {ArtifactType.GRADCAM_HEATMAP.value, ArtifactType.GRADCAM_OVERLAY.value}:
                    self.assertTrue(art.storage_key)
                    self.assertTrue((self.storage_dir / art.storage_key).is_file())

            events = list(
                session.scalars(select(AnalysisEvent).where(AnalysisEvent.retinal_scan_id == scan.id))
            )
            event_types = {e.event_type for e in events}
            self.assertIn("upload_received", event_types)
            self.assertIn("validation_completed", event_types)
            self.assertIn("analysis_completed", event_types)

            # Audit log exists and contains no raw image bytes
            audit_rows = list(session.scalars(select(AuditLog)))
            self.assertTrue(any(a.event_type == "scan.analysis.completed" for a in audit_rows))
            for a in audit_rows:
                self.assertNotIn("base64", str(a.metadata_json or {}).lower())

        # Patient can retrieve own history, persisted detail, and private image bytes
        hist_resp = self.client.get("/api/v1/patients/me/scans?limit=10&offset=0")
        self.assertEqual(hist_resp.status_code, 200, hist_resp.text)
        hist = hist_resp.json()
        self.assertEqual(hist["total"], 1)
        self.assertEqual(hist["items"][0]["scan_id"], scan_id)
        self.assertGreaterEqual(len(hist["timeline"]), 3)

        detail_resp = self.client.get(f"/api/v1/analysis/{analysis_id}")
        self.assertEqual(detail_resp.status_code, 200, detail_resp.text)
        detail = detail_resp.json()
        self.assertEqual(detail["scan"]["scan_id"], scan_id)
        self.assertEqual(detail["predicted_grade"], 2)
        crag_art = next(a for a in detail["artifacts"] if a["artifact_type"] == "clinical_rag_metadata")
        self.assertEqual(crag_art["metadata"]["answer_status"], "grounded")

        img_resp = self.client.get(f"/api/v1/scans/{scan_id}/image")
        self.assertEqual(img_resp.status_code, 200)
        self.assertEqual(img_resp.content, raw_img)
        self.assertIn("private", img_resp.headers.get("cache-control", "").lower())
        self.assertIn("no-store", img_resp.headers.get("cache-control", "").lower())

        heatmap_art = next(a for a in detail["artifacts"] if a["artifact_type"] == "gradcam_heatmap")
        art_resp = self.client.get(heatmap_art["content_url"])
        self.assertEqual(art_resp.status_code, 200)
        self.assertEqual(art_resp.headers.get("content-type"), "image/png")

    def test_idempotency_replay_and_conflict(self) -> None:
        headers = self._login("pat1@example.org", "PatientPass1")
        raw1 = self._sample_retinal_bytes(seed=11)
        raw2 = self._sample_retinal_bytes(seed=22)

        r1 = self.client.post(
            "/api/v1/analysis",
            headers=headers,
            files={"file": ("scan.png", raw1, "image/png")},
            data={"persist_scan": "true", "idempotency_key": "idem-key-123"},
        )
        self.assertEqual(r1.status_code, 200, r1.text)
        calls_before = self.orchestrator.calls

        # Exact replay returns same persisted IDs without calling AI orchestrator again
        r2 = self.client.post(
            "/api/v1/analysis",
            headers=headers,
            files={"file": ("scan.png", raw1, "image/png")},
            data={"persist_scan": "true", "idempotency_key": "idem-key-123"},
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        self.assertEqual(r2.json()["scan_id"], r1.json()["scan_id"])
        self.assertEqual(self.orchestrator.calls, calls_before)

        # Different bytes with same idempotency_key -> 409 Conflict
        r3 = self.client.post(
            "/api/v1/analysis",
            headers=headers,
            files={"file": ("scan2.png", raw2, "image/png")},
            data={"persist_scan": "true", "idempotency_key": "idem-key-123"},
        )
        self.assertEqual(r3.status_code, 409, r3.text)
        self.assertEqual(r3.json()["detail"]["code"], "idempotency_conflict")

    def test_consent_missing_and_withdrawn_rejected_403(self) -> None:
        # Pat Two has zero consents -> 403
        headers2 = self._login("pat2@example.org", "PatientPass2")
        r_no_consent = self.client.post(
            "/api/v1/analysis",
            headers=headers2,
            files={"file": ("eye.png", self._sample_retinal_bytes(), "image/png")},
            data={"persist_scan": "true"},
        )
        self.assertEqual(r_no_consent.status_code, 403, r_no_consent.text)
        self.assertEqual(r_no_consent.json()["detail"]["code"], "consent_required_ai_screening")

        # Withdraw Pat One's clinical_data_storage consent -> 403
        with self.db_manager.session_scope() as session:
            c = session.scalar(
                select(PatientConsent).where(
                    PatientConsent.patient_id == uuid.UUID(self.pat1_id),
                    PatientConsent.consent_type == ConsentType.CLINICAL_DATA_STORAGE.value,
                )
            )
            c.status = ConsentStatus.WITHDRAWN.value
            session.commit()

        headers1 = self._login("pat1@example.org", "PatientPass1")
        r_withdrawn = self.client.post(
            "/api/v1/analysis",
            headers=headers1,
            files={"file": ("eye.png", self._sample_retinal_bytes(), "image/png")},
            data={"persist_scan": "true"},
        )
        self.assertEqual(r_withdrawn.status_code, 403, r_withdrawn.text)
        self.assertEqual(r_withdrawn.json()["detail"]["code"], "consent_required_clinical_storage")

    def test_rbac_clinic_isolation_and_idor_matrix(self) -> None:
        # Technician in Clinic A uploads screening for Pat One (enrolled in Clinic A)
        tech_headers = self._login("tech.a@clinic.org", "TechPass1")
        r_tech = self.client.post(
            "/api/v1/analysis",
            headers=tech_headers,
            files={"file": ("clinic_scan.png", self._sample_retinal_bytes(), "image/png")},
            data={"patient_id": self.pat1_id, "clinic_id": self.clinic_a_id, "persist_scan": "true"},
        )
        self.assertEqual(r_tech.status_code, 200, r_tech.text)
        scan_id = r_tech.json()["scan_id"]
        analysis_id = r_tech.json()["persisted_analysis_id"]

        # Tech can view clinic patient history & scan analysis status
        self.assertEqual(
            self.client.get(f"/api/v1/patients/{self.pat1_id}/scans?clinic_id={self.clinic_a_id}").status_code,
            200,
        )
        self.assertEqual(self.client.get(f"/api/v1/scans/{scan_id}/analysis").status_code, 200)

        # Ophthalmologist in Clinic A views history, detail, and raw private scan image
        self._login("doc.a@clinic.org", "DocPass1")
        self.assertEqual(self.client.get(f"/api/v1/patients/{self.pat1_id}/scans?clinic_id={self.clinic_a_id}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/analysis/{analysis_id}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/scans/{scan_id}/image").status_code, 200)

        # Clinic Admin can view history list for clinic governance but CANNOT download clinical raw images/Grad-CAM
        self._login("cadmin.a@clinic.org", "AdminPass1")
        self.assertEqual(self.client.get(f"/api/v1/patients/{self.pat1_id}/scans?clinic_id={self.clinic_a_id}").status_code, 200)
        r_admin_img = self.client.get(f"/api/v1/scans/{scan_id}/image")
        self.assertEqual(r_admin_img.status_code, 403)
        self.assertEqual(r_admin_img.json()["detail"]["code"], "scan_image_forbidden")

        # Ophthalmologist B (Clinic B) is blocked cross-clinic (403/404)
        self._login("doc.b@clinic.org", "DocPass1")
        self.assertIn(self.client.get(f"/api/v1/patients/{self.pat1_id}/scans").status_code, (403, 404))
        self.assertEqual(self.client.get(f"/api/v1/analysis/{analysis_id}").status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/scans/{scan_id}/image").status_code, 403)

        # Pat Two cannot access Pat One's scan/image/history (IDOR blocked)
        self._login("pat2@example.org", "PatientPass2")
        self.assertEqual(self.client.get(f"/api/v1/patients/me/scans/{scan_id}").status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/scans/{scan_id}/image").status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/analysis/{analysis_id}").status_code, 403)

        # Researcher denied identifiable scan endpoints (403)
        self._login("res@research.org", "ResearchPass1")
        r_res = self.client.get(f"/api/v1/patients/{self.pat1_id}/scans")
        self.assertEqual(r_res.status_code, 403)
        self.assertEqual(r_res.json()["detail"]["code"], "researcher_identifiable_denied")
        self.assertEqual(self.client.get(f"/api/v1/scans/{scan_id}/image").status_code, 403)

        # Super Admin without clinic membership cannot access patient scans silently (403)
        self._login("super@platform.org", "SuperPass1")
        self.assertEqual(self.client.get(f"/api/v1/patients/{self.pat1_id}/scans").status_code, 403)

    def test_validation_ood_and_file_rejection(self) -> None:
        headers = self._login("pat1@example.org", "PatientPass1")
        # Corrupted / non-image file
        r_bad = self.client.post(
            "/api/v1/analysis",
            headers=headers,
            files={"file": ("corrupt.txt", b"not-an-image", "text/plain")},
            data={"persist_scan": "true"},
        )
        self.assertEqual(r_bad.status_code, 400)

        # OOD retinal failure
        self.app.state.image_validation_service = _StubImageValidationService(valid=False)
        r_ood = self.client.post(
            "/api/v1/analysis",
            headers=headers,
            files={"file": ("non_retinal.png", self._sample_retinal_bytes(), "image/png")},
            data={"persist_scan": "true"},
        )
        self.assertEqual(r_ood.status_code, 422, r_ood.text)
        self.assertEqual(r_ood.json()["detail"]["code"], "validation_ood")

        # Missing CSRF header with cookie session must return 403 (never 500)
        self.app.state.image_validation_service = _StubImageValidationService(valid=True)
        r_csrf = self.client.post(
            "/api/v1/analysis",
            files={"file": ("eye.png", self._sample_retinal_bytes(), "image/png")},
            data={"persist_scan": "true"},
        )
        self.assertEqual(r_csrf.status_code, 403, r_csrf.text)
        self.assertEqual(r_csrf.json()["detail"]["code"], "csrf_validation_failed")

    def test_db_failure_cleans_up_orphaned_storage_files(self) -> None:
        headers = self._login("pat1@example.org", "PatientPass1")
        with patch(
            "backend.app.repositories.scan_repository.ScanRepository.create_scan",
            side_effect=RuntimeError("Simulated SQL failure"),
        ):
            r = self.client.post(
                "/api/v1/analysis",
                headers=headers,
                files={"file": ("scan.png", self._sample_retinal_bytes(), "image/png")},
                data={"persist_scan": "true"},
            )
        self.assertEqual(r.status_code, 503)
        # Ensure ZERO orphaned files remain inside storage_dir
        leftover_files = [p for p in self.storage_dir.rglob("*") if p.is_file()] if self.storage_dir.exists() else []
        self.assertEqual(leftover_files, [])

    def test_partial_artifact_failure_and_failed_inference_safety(self) -> None:
        headers = self._login("pat1@example.org", "PatientPass1")
        # 1. Grad-CAM PNG decode error -> prediction still persisted safely as "partial"
        bad_gcam_orch = _StubAnalysisOrchestrator(gradcam_data_url="data:image/png;base64,NOT_VALID_BASE64!!!")
        self._attach_orchestrator(bad_gcam_orch)
        r_partial = self.client.post(
            "/api/v1/analysis",
            headers=headers,
            files={"file": ("partial.png", self._sample_retinal_bytes(seed=3), "image/png")},
            data={"persist_scan": "true"},
        )
        self.assertEqual(r_partial.status_code, 200, r_partial.text)
        self.assertEqual(r_partial.json()["status"], "partial")
        with self.db_manager.session_scope() as session:
            anl = session.get(AIAnalysis, uuid.UUID(r_partial.json()["persisted_analysis_id"]))
            self.assertEqual(anl.analysis_status, "partial")

        # 2. Model not ready -> 503 and scan/analysis marked failed, never completed
        fail_orch = _StubAnalysisOrchestrator(fail_mode="model_not_ready")
        self._attach_orchestrator(fail_orch)
        r_fail = self.client.post(
            "/api/v1/analysis",
            headers=headers,
            files={"file": ("fail.png", self._sample_retinal_bytes(seed=4), "image/png")},
            data={"persist_scan": "true"},
        )
        self.assertEqual(r_fail.status_code, 503, r_fail.text)
        with self.db_manager.session_scope() as session:
            failed_anl = list(
                session.scalars(select(AIAnalysis).where(AIAnalysis.analysis_status == "failed"))
            )
            self.assertGreaterEqual(len(failed_anl), 1)
            for fa in failed_anl:
                self.assertIsNone(fa.predicted_grade)

    def test_pagination_and_status_date_filtering_on_history(self) -> None:
        headers = self._login("pat1@example.org", "PatientPass1")
        for idx in range(3):
            r = self.client.post(
                "/api/v1/analysis",
                headers=headers,
                files={"file": (f"eye_{idx}.png", self._sample_retinal_bytes(seed=50 + idx), "image/png")},
                data={"persist_scan": "true"},
            )
            self.assertEqual(r.status_code, 200, r.text)

        page1 = self.client.get("/api/v1/patients/me/scans?limit=2&offset=0&status=completed").json()
        page2 = self.client.get("/api/v1/patients/me/scans?limit=2&offset=2&status=completed").json()
        self.assertEqual(page1["total"], 3)
        self.assertEqual(len(page1["items"]), 2)
        self.assertEqual(len(page2["items"]), 1)
        self.assertNotEqual(page1["items"][0]["scan_id"], page2["items"][0]["scan_id"])

        # Same-day date_from & date_to filters are inclusive across the full UTC day
        today_utc = datetime.now(timezone.utc).date().isoformat()
        same_day = self.client.get(
            f"/api/v1/patients/me/scans?date_from={today_utc}&date_to={today_utc}"
        ).json()
        self.assertEqual(same_day["total"], 3)
        uploaded_dt = datetime.fromisoformat(same_day["items"][0]["uploaded_at"].replace("Z", "+00:00"))
        self.assertIsNotNone(uploaded_dt.tzinfo)

        # Future date filter yields empty paginated result safely
        future = self.client.get("/api/v1/patients/me/scans?date_from=2099-01-01").json()
        self.assertEqual(future["total"], 0)
        self.assertEqual(future["items"], [])
