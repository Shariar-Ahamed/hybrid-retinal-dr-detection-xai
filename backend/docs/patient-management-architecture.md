# PredictRX Retina — Patient Management Architecture (Prompt 12)

## 1. Architecture Overview

Prompt 12 extends the Prompt 11 relational schema (`users`, `clinics`, `clinic_memberships`, `refresh_tokens`, `audit_logs`) with the foundational Patient Management domain across SQLAlchemy 2.x, Alembic (`0002_patient_management`), FastAPI (`/api/v1/patients`), and Next.js App Router (`/patients/...`).

---

## 2. Database Schema & Relationships (`backend/alembic/versions/0002_patient_management_foundation.py`)

```mermaid
erDiagram
    users ||--o| patient_profiles : "1:1 identity"
    patient_profiles ||--o{ patient_clinic_associations : "enrolled in"
    clinics ||--o{ patient_clinic_associations : "manages care for"
    patient_profiles ||--o{ patient_medical_histories : "owns history"
    clinics ||--o{ patient_medical_histories : "verifies context (optional)"
    patient_profiles ||--o{ patient_consents : "grants / withdraws"
    clinics ||--o{ patient_consents : "scoped to (optional)"

    patient_profiles {
        uuid id PK
        uuid user_id UK
        varchar patient_ref UK
        varchar display_name
        date date_of_birth
        varchar sex
        varchar contact_phone
        varchar emergency_contact_name
        varchar emergency_contact_phone
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    patient_clinic_associations {
        uuid id PK
        uuid patient_id FK
        uuid clinic_id FK
        varchar association_status
        uuid enrolled_by_user_id FK
        varchar notes
        timestamptz enrolled_at
        timestamptz ended_at
    }

    patient_medical_histories {
        uuid id PK
        uuid patient_id FK
        uuid clinic_id FK
        varchar entry_source
        varchar diabetes_type
        float diabetes_duration_years
        jsonb existing_diagnoses
        jsonb medical_conditions
        jsonb family_history
        jsonb current_medications
        jsonb allergies
        text clinical_notes
        uuid recorded_by_user_id FK
        uuid verified_by_user_id FK
        timestamptz verified_at
        boolean is_active
    }

    patient_consents {
        uuid id PK
        uuid patient_id FK
        uuid clinic_id FK
        varchar consent_type
        varchar purpose
        varchar document_version
        varchar status
        timestamptz granted_at
        timestamptz withdrawn_at
        varchar withdrawal_reason
        uuid recorded_by_user_id FK
        uuid withdrawn_by_user_id FK
    }
```

### Key Design Choices
1. **`PatientProfile` (`patient_profiles`)**
   - 1:1 foreign key `user_id -> users.id` (`ondelete="RESTRICT"`), unique non-sequential `patient_ref` (`PT-XXXXXXXX`).
   - Stores only minimal demographics (`display_name`, optional `date_of_birth`, optional `sex`, optional phones).
2. **`PatientClinicAssociation` (`patient_clinic_associations`)**
   - Separates care-clinic enrollment from `ClinicMembership` (staff/organization login roles), permitting multi-clinic patient enrollment while preserving historical transitions (`active`, `inactive`, `revoked`, `transferred`).
   - Enforces partial unique index `uq_patient_clinic_active` (`WHERE association_status = 'active'`) on PostgreSQL and SQLite so duplicate active associations are prevented while prior inactive/revoked records remain intact.
3. **`PatientMedicalHistory` (`patient_medical_histories`)**
   - Explicitly separates `entry_source = "patient_reported"` from `"clinician_verified"`.
   - Patients can write/update only `patient_reported` rows; only an `Ophthalmologist` in an actively associated clinic can create `clinician_verified` rows (`verified_by_user_id`, `verified_at`, `clinic_id`).
4. **`PatientConsent` (`patient_consents`)**
   - Append-only versioned consent log over four independent scopes: `ai_screening`, `clinical_data_storage`, `clinic_sharing`, and `research_deidentified`.
   - Withdrawing a consent sets `status = "withdrawn"`, `withdrawn_at`, `withdrawn_by_user_id`, and `withdrawal_reason`, and immediately revokes active authorization for that scope.

---

## 3. API Endpoints (`/api/v1/patients`)

| Endpoint | Methods | Allowed Roles | Purpose |
|---|---|---|---|
| `/patients/me/profile` | `POST`, `GET`, `PATCH` | `Patient` (own 1:1 record only) | Create, retrieve, and update own minimal demographic profile |
| `/patients/me/medical-history` | `GET`, `POST` | `Patient` (own only) | View all own history entries; add `patient_reported` entries |
| `/patients/me/medical-history/{entry_id}` | `PUT` | `Patient` (own `patient_reported` only) | Edit own self-reported entry (`403` on clinician-verified rows) |
| `/patients/me/consents` | `GET`, `POST` | `Patient` (own only) | View version history & effective scopes; grant new consent version |
| `/patients/me/consents/{consent_id}/withdraw` | `POST` | `Patient` (own only) | Withdraw an active consent record |
| `/patients/clinic/{clinic_id}` | `GET` | `Clinic Admin`, `Ophthalmologist`, `Technician` (active clinic member) | List patients actively associated with `{clinic_id}` (role-minimized fields) |
| `/patients/clinic/{clinic_id}/associations` | `POST` | `Clinic Admin` (active clinic member) | Enroll existing patient via `patient_ref` or `patient_id` |
| `/patients/clinic/{clinic_id}/associations/{patient_id}` | `PATCH` | `Clinic Admin` (active clinic member) | Transition active association status while preserving history |
| `/patients/clinic/{clinic_id}/patients/{patient_id}` | `GET` | `Clinic Admin`, `Ophthalmologist` (enrolled patient only) | Clinic-scoped profile + consents + gated medical history |
| `/patients/clinic/{clinic_id}/patients/{patient_id}/medical-history` | `GET`, `POST` | `Ophthalmologist` (enrolled patient only) | View full history and create `clinician_verified` entries |

---

## 4. PostgreSQL Compatibility & CI Integration

A dedicated PostgreSQL 16 service container workflow is configured at `.github/workflows/ci.yml` to run:
1. `python -m alembic -c backend/alembic.ini upgrade head`
2. `python -m alembic -c backend/alembic.ini downgrade -1` and `upgrade head`
3. `python -m pytest backend/tests/test_database_and_migrations.py backend/tests/test_auth_and_rbac.py backend/tests/test_patient_management.py -v` against `postgresql+psycopg://...`.
