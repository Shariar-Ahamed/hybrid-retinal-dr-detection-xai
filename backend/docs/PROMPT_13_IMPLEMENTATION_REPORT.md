# PredictRX Retina — Prompt 13 Implementation Report
## AI Analysis, Scan Persistence & Patient History

**Date:** 2026-12-13
**Scope Completed:** Persistent Retinal Screening (`RetinalScan`, `AIAnalysis`, `AnalysisArtifact`, `AnalysisEvent`), Alembic `0003_scan_analysis_persistence`, Private Local Storage Abstraction (`LocalPrivateStorage` + S3 placeholder), Consent/RBAC Integration in `POST /api/v1/analysis`, Scan History/Timeline & Authorized Binary Endpoints, and Frontend `/analyze`, `/analysis/[id]`, and `/history` Integration.

---

## 1. Pre-Implementation Audit & Scope Boundaries

Before implementation, existing services, routes, schemas, and frontend pages were audited:
- `AnalysisOrchestrator` (`backend/app/services/analysis_orchestrator.py`) executes `ModelService`, `GradCAMService`, `VisualRAGService`, and optional `ClinicalRAGService` in-process without internal HTTP calls.
- Prompt 11 (`0001_foundational_auth`) and Prompt 12 (`0002_patient_management`) established PostgreSQL-compatible SQLAlchemy 2.x models (`User`, `Clinic`, `ClinicMembership`, `RefreshToken`, `AuditLog`, `PatientProfile`, `PatientClinicAssociation`, `PatientMedicalHistory`, `PatientConsent`) and CSRF/cookie authentication.
- `frontend/src/lib/real-analysis-store.ts` previously buffered real analysis previews in `sessionStorage` and `frontend/src/app/(dashboard)/history/page.tsx` used temporary session records. Both were upgraded so real medical scans and histories rely on durable backend persistence, with `real-analysis-store.ts` restricted strictly to volatile in-memory SPA navigation state.
- Deferred Phase 2 workflows (doctor review/approval queue, finalized clinical PDF reports, de-identified researcher exports, clinic administration dashboards, payments) remain strictly untouched.

---

## 2. Persistence Schema & Migrations

### New SQLAlchemy Models & Enums
- `backend/app/models/enums.py`: Added `ScanProcessingStatus`, `ScanRetentionStatus`, `ArtifactType`, and `AnalysisEventType`.
- `backend/app/models/retinal_scan.py`: `RetinalScan` (`retinal_scans`) with UUID PK, non-guessable `scan_ref` (`SCN-...`), patient/clinic/uploader FKs, sanitized `original_filename`, `storage_provider`, `storage_key`, `mime_type`, `file_size_bytes`, `file_checksum_sha256`, `image_width`, `image_height`, `eye_side`, `processing_status`, `retention_status`, consent provenance (`ai_screening_consent_id`, `clinical_storage_consent_id`, version strings), and partial unique index `uq_retinal_scans_patient_idempotency`.
- `backend/app/models/ai_analysis.py`: `AIAnalysis` (`ai_analyses`) persisting immutable ICDR grade, probabilities JSON, model variant/version, validation summary, per-module statuses (`explainability_status`, `visual_rag_status`, `clinical_rag_status`), durations, and safe failure metadata.
- `backend/app/models/analysis_artifact.py`: `AnalysisArtifact` (`analysis_artifacts`) storing private binary pointers for `gradcam_heatmap` / `gradcam_overlay` and structured JSON metadata for `visual_rag_metadata` / `clinical_rag_metadata`.
- `backend/app/models/analysis_event.py`: `AnalysisEvent` (`analysis_events`) recording operational milestones (`upload_received`, `validation_completed`, `analysis_started`, `analysis_completed`, `analysis_rejected`, `analysis_failed`) without duplicating `AuditLog`.

### Alembic Migration
- `backend/alembic/versions/0003_scan_and_analysis_persistence.py` (`revision = "0003_scan_analysis_persistence"`, `down_revision = "0002_patient_management"`).
- Verified SQLite `upgrade head -> downgrade -1 -> downgrade base -> upgrade head` with schema column parity against `Base.metadata` in `backend/tests/test_database_and_migrations.py`.

---

## 3. PostgreSQL Verification & Environment Limitation

- `.github/workflows/ci.yml` configures an isolated `postgres:16-alpine` service container (`predictrx_ci` database), runs `alembic upgrade head`, `alembic downgrade -1`, `alembic upgrade head`, and runs `backend/tests/test_scan_persistence_and_history.py` alongside `test_database_and_migrations.py`, `test_auth_and_rbac.py`, and `test_patient_management.py`.
- **Host Verification Status (Unverified Against Live PostgreSQL):** Local binaries `psql`, `pg_isready`, `docker`, and `gh` CLI are absent on this Windows development host (`psql` / `docker` commands unavailable locally). Live PostgreSQL execution and GitHub Actions remote workflow triggering remain **unverified on this local host** and must run cleanly inside GitHub Actions CI.

---

## 4. Private Storage Architecture

- `backend/app/services/storage_service.py`: Defines `StorageBackend`, `LocalPrivateStorage`, and `S3PrivateStoragePlaceholder`.
- Configured via `backend/app/core/config.py` and `backend/.env.example` (`STORAGE_BACKEND`, `PRIVATE_STORAGE_DIR`, `S3_PRIVATE_BUCKET`, `S3_REGION`), git-ignored under `backend/storage/`.
- Enforces traversal prevention (`..`, absolute paths, null bytes), atomic writes (`os.replace`), SHA-256 verification on reads, orphan deletion upon DB initialization failure, and explicit errors on misconfigured S3 placeholder.
- Detailed documentation: [`backend/docs/secure-image-storage.md`](secure-image-storage.md) and [`backend/docs/scan-persistence-architecture.md`](scan-persistence-architecture.md).

---

## 5. Orchestration, Consent Enforcement & Authorization

- `backend/app/services/scan_persistence_service.py` & `backend/app/repositories/scan_repository.py`:
  - `POST /api/v1/analysis` integrates optional persistence (`persist_scan=true`, `patient_id`, `clinic_id`, `eye_side`, `idempotency_key` / `Idempotency-Key`) while keeping stateless regression behavior intact when persistence flags are absent.
  - Enforces cookie CSRF (`require_csrf_if_cookie_auth`), HTTP `401` on unauthenticated persistent requests, RBAC (`Patient` self-service vs clinic-enrolled `Technician`/`Ophthalmologist`), and active unwithdrawn `ai_screening` + `clinical_data_storage` consents (`403`) before saving binaries or running inference (`backend/docs/analysis-consent-and-authorization.md`).
  - Handles `idempotency_key` exact replay without re-running inference and returns `409 idempotency_conflict` when file checksums differ.
  - Preserves core 5-stage predictions as `analysis_status="partial"` when Grad-CAM artifact storage raises `StorageError`, and records explicit `failed` status (`predicted_grade=None`) when checkpoints are unavailable/corrupt (`503`).
- `backend/app/api/v1/scans.py` & `backend/app/schemas/scan.py`:
  - `GET /api/v1/patients/me/scans` (paginated `limit`/`offset`, `status`, `date_from`/`date_to` + timeline)
  - `GET /api/v1/patients/me/scans/{scan_id}`
  - `GET /api/v1/patients/{patient_id}/scans`
  - `GET /api/v1/scans/{scan_id}/analysis`
  - `GET /api/v1/analysis/{analysis_id}`
  - `GET /api/v1/scans/{scan_id}/image` (`Cache-Control: private, no-store`)
  - `GET /api/v1/scans/{scan_id}/artifacts/{artifact_id}/content` (`Cache-Control: private, no-store`)

---

## 6. Frontend Integration & Privacy Verification

- `frontend/src/lib/api/scans.ts`, `frontend/src/lib/api/analysis.ts`, `frontend/src/lib/api/types.ts`: Typed scan persistence, paginated history, persisted analysis detail, and authorized binary image URLs (`buildAuthorizedBinaryUrl`).
- `frontend/src/lib/real-analysis-store.ts`: Completely removed `sessionStorage` buffering for real medical analyses; volatile in-memory SPA map only. (`Select-String` verified zero `localStorage`/`sessionStorage` usage for medical images, patient histories, consents, or auth tokens; only `demo-store.ts` retains sample demo entries.)
- `frontend/src/app/(dashboard)/analyze/page.tsx`: Displays patient/clinic context, active screening & storage consent prerequisites, and sends `persist_scan=true` + `idempotency_key` + `eye_side`.
- `frontend/src/components/analysis/PersistedAnalysisView.tsx` & `frontend/src/app/(dashboard)/analysis/[id]/page.tsx`: Renders persisted `/api/v1/analysis/{id}` records cleanly alongside in-memory & sample `ANL-2041` views, including private fundus/Grad-CAM rendering, Visual RAG matches, Clinical RAG citations, follow-up Clinical RAG queries, and operational event timeline.
- `frontend/src/app/(dashboard)/history/page.tsx`: Paginated persistent Scan History (`Previous`/`Next`), status/date/search filters, clinic/patient selector for staff, explicit restricted view for Researchers, and Patient Scan Timeline.

---

## 7. Verification Results (Run After Final Code Edit)

### Backend (`python -m pytest backend/tests -v`)
- **Command:** `Set-Location hybrid-retinal-dr-detection-xai; python -m pytest backend/tests -v`
- **Exit Code:** `0`
- **Result:** **70 passed, 0 failed, 0 skipped, 1 warning** (`280.87s`) — covering Prompt 02–13 suites including `test_database_and_migrations.py` (`3 passed`) and `test_scan_persistence_and_history.py` (`10 passed`), plus full regression across auth/RBAC, patient management, model service, Grad-CAM, Clinical RAG, Visual RAG, and unified analysis API.

### Frontend (`frontend/`)
1. **TypeScript (`npx tsc --noEmit`):** Exit code **`0`** (no output / 0 errors).
2. **ESLint (`npm run lint`):** Exit code **`0`** (0 errors, 0 warnings).
3. **Vitest (`npm run test`):** Exit code **`0`** — **13 test files passed (13), 43 tests passed (43)** (`103.65s`), including 4 tests in `src/app/(dashboard)/scans/ScansPersistence.test.tsx`.
4. **Next.js Production Build (`npm run build`):** Exit code **`0`** — compiled cleanly in `10.5s`, TypeScript check `28.9s`, generated 18 routes cleanly.

---

## 8. Known Limitations & Next Phase Boundaries

- **Live PostgreSQL Integration:** SQLite temporary databases verified migrations and runtime queries locally because PostgreSQL/Docker/`gh` CLI are unavailable on this host; PostgreSQL container execution relies on `.github/workflows/ci.yml`.
- **Object Storage:** Development uses `LocalPrivateStorage` outside web-accessible static directories; `S3PrivateStoragePlaceholder` documents the future production adapter without fake cloud uploads.
- **Unimplemented Future Workflows (Intentionally Out of Scope):** Doctor review & clinical sign-off queue, finalized diagnostic PDF generation, clinic billing, and de-identified Researcher cohort exports.
