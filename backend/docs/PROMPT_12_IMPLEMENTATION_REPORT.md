# PredictRX Retina — Prompt 12 Implementation Report (Patient Management Foundation)

## 1. Database Schema & Relationships

- **`PatientProfile` (`backend/app/models/patient_profile.py`, table `patient_profiles`):**
  - UUID PK, 1:1 `user_id` FK (`users.id`, `ondelete="RESTRICT"`, unique), server-generated non-sequential `patient_ref` (`PT-XXXXXXXX`, unique), `display_name`, optional `date_of_birth`, optional `sex` (`female`, `male`, `other`, `prefer_not_to_say`), optional `contact_phone`, optional `emergency_contact_name`/`phone`, `is_active`, timezone-aware timestamps.
- **`PatientClinicAssociation` (`backend/app/models/patient_clinic_association.py`, table `patient_clinic_associations`):**
  - UUID PK, `patient_id` (`FK -> patient_profiles.id`, `ondelete="RESTRICT"`), `clinic_id` (`FK -> clinics.id`, `ondelete="RESTRICT"`), `association_status` (`active`, `inactive`, `revoked`, `transferred`), `enrolled_by_user_id` (`SET NULL`), `notes`, `enrolled_at`, `ended_at`.
  - Enforces partial unique index `uq_patient_clinic_active` on `(patient_id, clinic_id)` `WHERE association_status = 'active'` (supports multi-clinic enrollment and preserves historical associations).
- **`PatientMedicalHistory` (`backend/app/models/patient_medical_history.py`, table `patient_medical_histories`):**
  - UUID PK, `patient_id` (`RESTRICT`), nullable `clinic_id` (`RESTRICT`), `entry_source` (`patient_reported` | `clinician_verified`), `diabetes_type`, `diabetes_duration_years`, JSON arrays (`existing_diagnoses`, `medical_conditions`, `family_history`, `current_medications`, `allergies`), `clinical_notes`, `recorded_by_user_id`, `verified_by_user_id`, `verified_at`, `is_active`.
- **`PatientConsent` (`backend/app/models/patient_consent.py`, table `patient_consents`):**
  - UUID PK, `patient_id` (`RESTRICT`), nullable `clinic_id` (`RESTRICT`), `consent_type` (`ai_screening`, `clinical_data_storage`, `clinic_sharing`, `research_deidentified`), `purpose`, `document_version`, `status` (`granted` | `withdrawn`), `granted_at`, `withdrawn_at`, `withdrawal_reason`, `recorded_by_user_id`, `withdrawn_by_user_id`.
- **Alembic Migration:** `backend/alembic/versions/0002_patient_management_foundation.py` (`revises = "0001_foundational_auth"`).

---

## 2. API Endpoints (`/api/v1/patients`)

Implemented in `backend/app/api/v1/patients.py`, `backend/app/services/patient_service.py`, `backend/app/repositories/patient_repository.py`, and `backend/app/schemas/patient.py`:

- **Patient Self-Service:**
  - `POST /api/v1/patients/me/profile` (`201`, CSRF-protected)
  - `GET /api/v1/patients/me/profile` (`200`)
  - `PATCH /api/v1/patients/me/profile` (`200`, CSRF-protected)
  - `GET /api/v1/patients/me/medical-history` (`200`)
  - `POST /api/v1/patients/me/medical-history` (`201`, always assigns `entry_source="patient_reported"`)
  - `PUT /api/v1/patients/me/medical-history/{entry_id}` (`200`; `403` on clinician-verified records)
  - `GET /api/v1/patients/me/consents` (`200`)
  - `POST /api/v1/patients/me/consents` (`201`, CSRF-protected)
  - `POST /api/v1/patients/me/consents/{consent_id}/withdraw` (`200`, `409` if already withdrawn)
- **Clinic-Scoped Endpoints:**
  - `GET /api/v1/patients/clinic/{clinic_id}` (`Clinic Admin`, `Ophthalmologist`, minimized `Technician` view)
  - `POST /api/v1/patients/clinic/{clinic_id}/associations` (`Clinic Admin` only)
  - `PATCH /api/v1/patients/clinic/{clinic_id}/associations/{patient_id}` (`Clinic Admin` only)
  - `GET /api/v1/patients/clinic/{clinic_id}/patients/{patient_id}` (`Clinic Admin` without medical history, `Ophthalmologist` with medical history)
  - `GET` & `POST /api/v1/patients/clinic/{clinic_id}/patients/{patient_id}/medical-history` (`Ophthalmologist` only; sets `entry_source="clinician_verified"`)

---

## 3. Permission Matrix Summary

Full matrix documented in `backend/docs/role-permission-matrix.md` grounded strictly in `PredictRX Retina.pdf`:
- **Patient:** Own profile, own permitted medical history (`patient_reported` writable, `clinician_verified` read-only), and own versioned consents.
- **Clinic Admin:** Clinic-scoped patient directory, enrollment (`PatientClinicAssociation`), profile & consent status; restricted from clinical medical history entries (`403`).
- **Ophthalmologist:** Clinic-scoped patient inspection and `clinician_verified` medical history authoring for actively enrolled clinic patients.
- **Technician:** Minimal intake lookup (`patient_ref`, `display_name`, active AI screening consent flag) inside authorized clinics; denied demographics, detail views, and medical histories (`403`).
- **Researcher:** Denied access (`403`) on all identifiable patient/clinic endpoints in Prompt 12.
- **Super Admin:** Denied implicit clinical access (`403`) without explicit clinic membership.

---

## 4. Consent Lifecycle

- Versioned `PatientConsent` records maintain independent status across `ai_screening`, `clinical_data_storage`, `clinic_sharing`, and `research_deidentified`.
- Granting `ai_screening` never enables `research_deidentified`, `clinic_sharing`, or `clinical_data_storage`.
- Withdrawing a consent sets `status="withdrawn"`, `withdrawn_at`, `withdrawn_by_user_id`, and `withdrawal_reason`, revoking active permission immediately.

---

## 5. Patient–Clinic Association

- Patients can hold relationships across multiple clinics via `PatientClinicAssociation`, while partial unique index `uq_patient_clinic_active` blocks duplicate active enrollments for the same `(patient_id, clinic_id)`.
- Deactivating/revoking an association retains the historical record (`ended_at` recorded) and emits `patient.clinic_association.updated` to `audit_logs`.
- Cross-clinic ID guessing returns generic `404` (`patient_not_in_clinic`) without confirming record existence in other clinics.

---

## 6. PostgreSQL Integration Verification

- **CI Service Container Configured:** `.github/workflows/ci.yml` configures an isolated `postgres:16-alpine` service container running `alembic upgrade head`, `alembic downgrade -1`, re-`upgrade head`, and pytest suites (`test_database_and_migrations.py`, `test_auth_and_rbac.py`, `test_patient_management.py`) against `postgresql+psycopg://...`.
- **Host Verification Status:** Live PostgreSQL server binaries (`psql`/`pg_isready`/`D:\PostgreSQL\18\bin`) and a running PostgreSQL service on port `5432`/`5433` remain unavailable on this Windows host. Therefore, automated migration/ORM/API tests executed locally against isolated SQLite databases, and **real PostgreSQL execution remains unverified locally until executed against a live PostgreSQL instance or CI runner**.

---

## 7. Security & Privacy Safeguards

- Strict 1:1 `User` ownership and server-side clinic + enrollment checks prevent IDOR (`403`/`404`).
- Audit logging (`audit_logs`) records profile/history/consent/association events without storing medications, clinical notes, passwords, or tokens.
- Cookie-authenticated POST/PATCH/PUT routes enforce `X-CSRF-Token` validation (`require_csrf_if_cookie_auth`).
- Frontend stores zero medical history, consent records, or auth tokens in `localStorage`/`sessionStorage`.
- Detailed privacy analysis and limitations documented in `backend/docs/patient-data-privacy.md`.

---

## 8. Backend & Frontend Test Results

- **Backend (`python -m pytest backend/tests -v`):** **60 passed**, `0` failed, `0` skipped (`144.78s`), including:
  - `test_database_and_migrations.py` (`3` passed — covers `upgrade head -> downgrade -1 -> downgrade base -> upgrade head`, constraints, rollback)
  - `test_auth_and_rbac.py` (`3` passed)
  - `test_patient_management.py` (`2` comprehensive multi-role/consent/IDOR E2E test suites passed)
  - All existing health, validation, model, Grad-CAM, Clinical RAG, Visual RAG, and unified orchestration regression tests (`52` passed).
- **Frontend (`frontend/`):**
  - `npx tsc --noEmit` -> Exit code `0` (`0` errors)
  - `npm run lint` -> Exit code `0` (`0` errors, `0` warnings)
  - `npm run test` -> Exit code `0` (**12 test files, 39 tests passed** in `38.37s`, including new [PatientsManagement.test.tsx](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/frontend/src/app/(dashboard)/patients/PatientsManagement.test.tsx) (`6` tests) and updated [DataTable.test.tsx](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/frontend/src/components/ui/DataTable.test.tsx) (`3` tests))
  - `npm run build` -> Exit code `0` (`Next.js 16.5.1 (Turbopack)`, all `18` routes built cleanly including `/patients`, `/patients/me`, `/patients/me/medical-history`, `/patients/me/consents`, `/patients/clinic/[clinicId]/[patientId]`)

---

## 9. Known Limitations

1. Live PostgreSQL DDL/constraint execution awaits CI workflow execution (`.github/workflows/ci.yml`) or a host with running PostgreSQL 16+.
2. Interactive Chrome DevTools E2E browser testing was unavailable on this host (`DevToolsActivePort` inactive), so frontend UI/accessibility checks relied on Vitest + React Testing Library + `axe-core`.
3. Granular clarifications flagged in `backend/docs/role-permission-matrix.md` (Clinic Admin viewing non-diagnostic medical summaries, Technician patient intake registration, Researcher cohort scope) remain intentionally conservative (`403`) until explicitly approved.

---

## 10. Remaining Work (Out of Prompt 12 Scope)

- Linking persistent retinal scan records (`RetinalScan` / `AnalysisRecord`) to `PatientProfile` & clinics.
- Ophthalmologist review/approval queue & grade correction workflow.
- Technician fundus image-upload workflow.
- Report PDF generation & clinical sign-off persistence.
- De-identified research data export & admin user/clinic management UIs.
