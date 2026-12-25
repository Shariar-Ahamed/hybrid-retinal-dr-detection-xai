# PredictRX Retina — Scan & AI Analysis Persistence Architecture

## 1. Overview

Prompt 13 connects the existing unified retinal screening orchestrator (`AnalysisOrchestrator`) to durable PostgreSQL persistence (`0003_scan_analysis_persistence`) and private object storage (`StorageBackend`), while preserving backward compatibility for stateless inference callers.

The design strictly separates:
- **Relational clinical metadata & pointers** stored in PostgreSQL (`retinal_scans`, `ai_analyses`, `analysis_artifacts`, `analysis_events`).
- **Private medical image binaries** (original retinal fundus scans and generated Grad-CAM PNG heatmaps/overlays) stored outside PostgreSQL and outside any public static/frontend web directory.
- **Immutable audit events** written to `audit_logs` without embedding image bytes, tokens, or base64 payloads.

---

## 2. Database Schema (`0003_scan_analysis_persistence`)

Alembic revision `0003_scan_analysis_persistence` revises `0002_patient_management` and defines four relational tables with UUID primary keys, timezone-aware UTC timestamps (`DateTime(timezone=True)`), and `RESTRICT` / `CASCADE` foreign-key protections consistent with medical record retention.

### A. `retinal_scans` (`RetinalScan`)
Represents one validated uploaded fundus screening image:
- Identity & linking: `id` (UUID), `scan_ref` (non-guessable `SCN-XXXXXXXX`), `patient_id` (`FK patient_profiles.id`), `clinic_id` (nullable `FK clinics.id`), `uploaded_by_user_id` (`FK users.id`).
- Sanitized upload & private storage pointer metadata: `original_filename` (path-stripped), `storage_provider`, `storage_key`, `mime_type`, `file_size_bytes`, `file_checksum_sha256` (64-char SHA-256 hex), `image_width`, `image_height`, `eye_side` (`OD`, `OS`, `OU`).
- Lifecycle & deduplication: `processing_status` (`uploaded`, `validated`, `rejected`, `processing`, `completed`, `partial`, `failed`), `retention_status` (`active`, `archived`, `pending_deletion`, `deleted`), partial unique index `uq_retinal_scans_patient_idempotency` on `(patient_id, idempotency_key)`.
- Consent provenance snapshot: `ai_screening_consent_id`, `clinical_storage_consent_id`, `ai_screening_consent_version`, `clinical_storage_consent_version`.

### B. `ai_analyses` (`AIAnalysis`)
Represents one execution of `AnalysisOrchestrator`:
- `id` (UUID), `analysis_ref` (`ANL-XXXXXXXX`), `request_id`, `retinal_scan_id` (`FK retinal_scans.id`).
- Model provenance: `model_variant`, `model_version`, `use_ben_graham`.
- Five-stage ICDR result: `predicted_grade` (`0..4`, nullable on failure), `predicted_label`, `confidence`, `confidence_percentage`, `probabilities_json` (structured 5-stage JSON list — never synthetic or fabricated metrics).
- Status & validation outcome: `analysis_status` (`processing`, `completed`, `partial`, `failed`), `validation_summary_json`, `explainability_status`, `visual_rag_status`, `clinical_rag_status`, `warnings_json`, `limitations_json`, `processing_duration_ms`, `error_code`, `error_message`, `created_at`, `completed_at`.
- Existing AI predictions remain immutable to Patients, Technicians, and Ophthalmologists.

### C. `analysis_artifacts` (`AnalysisArtifact`)
Stores pointers and structured metadata per `ai_analysis_id`:
- Binary explainability artifacts: `gradcam_heatmap`, `gradcam_overlay` referencing `storage_provider`, `storage_key`, `mime_type`, `file_size_bytes`, `checksum_sha256`, and JSON metadata (`target_layer`, `target_class`, dimensions, `overlay_opacity`). Base64 PNG strings are decoded into private PNG files and are not duplicated in SQL columns.
- Structured retrieval metadata: `visual_rag_metadata` (matched `case_id`, `dataset_name`, `similarity_score`, `icdr_grade`, restrictions) and `clinical_rag_metadata` (query ID, `answer_status`, `evidence_sufficient`, `abstention_reason`, verified `citations`, `retrieval_metadata`).

### D. `analysis_events` (`AnalysisEvent`)
Lightweight operational timeline separate from security `audit_logs`:
- Records `upload_received`, `validation_completed`, `analysis_started`, `analysis_completed`, `analysis_rejected`, and `analysis_failed` milestones for scan timeline rendering.

---

## 3. Orchestration, Atomicity & Failure Handling

Executed by `ScanPersistenceService` (`backend/app/services/scan_persistence_service.py`) without calling internal HTTP routes:

1. **Pre-Validation Gates**: Verify CSRF (cookie sessions), user authentication, RBAC + clinic enrollment, and active unwithdrawn consents (`ai_screening` + `clinical_data_storage`) before accepting/storing persistent medical images.
2. **File & Quality/OOD Gates**: Enforce extension/MIME allowlist, bounded size (`max_upload_size_mb`), EXIF-normalized RGB decoding, minimum pixel dimensions, and `ImageValidationService` (contrast, foreground, RGB channel difference, red/blue ratio, Laplacian variance). Rejections emit `scan.validation_rejected` audit events cleanly without persisting raw scan files.
3. **Idempotency Check**: Reusing `idempotency_key` with matching `file_checksum_sha256` replays the persisted response without re-running PyTorch inference; mismatched bytes return `409 idempotency_conflict`.
4. **Orphan Cleanup**: If initializing `RetinalScan` fails during DB commit, any freshly written private storage files are deleted immediately during rollback.
5. **Partial Artifact Resilience**: If decoding or writing optional Grad-CAM PNG artifacts fails (`StorageError`), the valid five-stage AI prediction is still safely persisted with `analysis_status="partial"` and `explainability_status="failed"`.
6. **Failed Model Safety**: Missing or corrupted model checkpoints (`ModelNotReadyError`, `ModelLoadError`) transition `RetinalScan` and `AIAnalysis` explicitly to `failed` with `predicted_grade=None` and return HTTP `503`.
