# PredictRX Retina — Screening Consent & RBAC Authorization Policy

## 1. Consent Prerequisites for Persistent Screening

When `POST /api/v1/analysis` is executed with `persist_scan=true` (or with `patient_id` / `clinic_id`), `ScanPersistenceService.verify_active_screening_consents()` requires **both** active, unwithdrawn consents on the target patient's record (`PatientConsent`):

1. `ai_screening` (`ConsentType.AI_SCREENING`) — authorizes automated CNN-CBAM retinal grading, Grad-CAM explainability, and retrieval execution.
2. `clinical_data_storage` (`ConsentType.CLINICAL_DATA_STORAGE`) — authorizes storing uploaded retinal fundus images in private object storage and persisting `RetinalScan` + `AIAnalysis` records.

### Independence & Versioning Rules
- If either consent is absent or withdrawn (`status == "withdrawn"` or `withdrawn_at IS NOT NULL`), the endpoint rejects the request with **HTTP `403`** (`consent_required_ai_screening` or `consent_required_clinical_storage`) **before** storing image binaries or executing inference.
- `RetinalScan` captures exact consent record IDs and `document_version` snapshots (`ai_screening_consent_version`, `clinical_storage_consent_version`) active at upload time.
- Granting screening and clinical storage consents **never** automatically activates `research_deidentified` or `clinic_sharing` consents.

---

## 2. Stakeholder Role & Endpoint Authorization Matrix

Authorization is enforced server-side in `ScanPersistenceService` (`backend/app/services/scan_persistence_service.py`) alongside `require_csrf_if_cookie_auth` for cookie-authenticated mutations.

| Stakeholder Role | Upload Persistent Scan (`POST /api/v1/analysis`) | List Scan History & Timeline | View Full `AIAnalysis` & Artifacts | Download Private Fundus Scan & Grad-CAM PNGs | Modify AI Results |
|---|---|---|---|---|---|
| **Patient** | Own profile only (`403` on other `patient_id`) + active consents | Own scans only (`GET /patients/me/scans`) | Own analyses only | Own scans/artifacts only | Denied (Immutable) |
| **Technician** | Active clinic member + enrolled `patient_id` + active consents | Active clinic scope (`GET /patients/{id}/scans?clinic_id=...`) | Operational AI summary & status for clinic patient scans | Active clinic scope (`image` / `content` endpoints for QC/triage) | Denied (Immutable) |
| **Ophthalmologist** | Active clinic member + enrolled `patient_id` + active consents | Active clinic scope | Full AI prediction, Grad-CAM, Visual RAG & Clinical RAG citations | Full active clinic scope | Denied (Immutable; doctor review workflow deferred to future phase) |
| **Clinic Admin** | Denied (`403 screening_upload_forbidden`) | Active clinic governance summary (`GET /patients/{id}/scans`) | Operational analysis metadata (`403 scan_image_forbidden` on raw binaries) | **Denied** (`403 scan_image_forbidden`) | Denied |
| **Researcher** | Denied (`403 screening_upload_forbidden`) | **Denied** (`403 researcher_identifiable_denied`) | **Denied** (`403 researcher_identifiable_denied`) | **Denied** (`403 researcher_identifiable_denied`) | Denied |
| **Super Admin** | Denied (`403` without explicit clinic-scoped care role) | Denied unless holding explicit active clinic care membership | Denied (`403`) | Denied (`403`) | Denied |

---

## 3. Anti-IDOR, Privacy & Cookie CSRF Safeguards

- **Clinic Scoping:** Staff (`Technician`, `Ophthalmologist`, `Clinic Admin`) must have an active `ClinicMembership` in `clinic_id` **and** the target `patient_id` must have an active `PatientClinicAssociation` in that same clinic (`403 clinic_access_denied` / `404 patient_not_in_clinic`).
- **Patient Ownership:** `Patient` accounts attempting to specify another patient's UUID receive `403 patient_ownership_denied` on upload or `403 scan_access_forbidden` on history/detail/image endpoints.
- **No Sensitive Browser Persistence:** `frontend/src/lib/real-analysis-store.ts` holds uploaded previews solely in ephemeral JavaScript memory during client-side navigation and never writes medical scans, histories, consents, or tokens to `localStorage` or `sessionStorage`.
- **Stateless Backward Compatibility:** Unauthenticated callers passing `persist_scan=false` without `patient_id` or `clinic_id` continue using the stateless `POST /api/v1/analysis` verification behavior without storing any patient/scan data.
