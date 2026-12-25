# PredictRX Retina — Patient Data Privacy & Security Architecture

## 1. Data Minimization & Attribution

- **Minimal Demographic Scope:** `PatientProfile` stores only a server-generated reference (`patient_ref`), display name, optional date of birth, optional sex (`female`, `male`, `other`, `prefer_not_to_say`), optional phone, and emergency contact details. Government IDs, billing details, and street addresses are excluded.
- **No Unverified Clinical Claims:** `PatientMedicalHistory` differentiates `patient_reported` records from `clinician_verified` records. AI screening probabilities from earlier inference phases are never auto-written into confirmed medical diagnoses.

---

## 2. Consent Lifecycle & Scope Isolation

- Consent is modeled as versioned records (`PatientConsent`) carrying `consent_type`, `purpose`, `document_version`, `status` (`granted` / `withdrawn`), `granted_at`, `withdrawn_at`, and actor IDs.
- **Independent Scopes:** Granting `ai_screening` **never** sets or implies `clinical_data_storage`, `clinic_sharing`, or `research_deidentified`.
- **Withdrawal Enforcement:** Withdrawing a consent sets `status="withdrawn"` and `withdrawn_at` immediately; effective-consent calculation treats only unwithdrawn `granted` records as active, and repeated withdrawal attempts are rejected with `409 Conflict`.

---

## 3. Anti-IDOR, Cross-Clinic Isolation & Audit Logging

- **No Implicit Global Clinical Access:** Both `Researcher` and unassociated `Super Admin` accounts are rejected (`403`) on identifiable patient endpoints.
- **Clinic Boundary Enforcement:** All clinic endpoints check `require_clinic_membership(...)` against `clinic_memberships` **and** verify an active `PatientClinicAssociation` in that clinic. Guessing a `patient_id` belonging to another clinic returns `404` (`patient_not_in_clinic`) without confirming record existence elsewhere.
- **Cross-Clinic Association Hiding:** Clinic detail responses (`get_clinic_patient_detail`) filter `profile.clinic_associations` strictly to the requesting `clinic_id` so one clinic cannot observe a patient's other clinic relationships.
- **Technician Field Minimization:** Technicians browsing `/patients/clinic/{clinic_id}` receive only `patient_id`, `patient_ref`, `display_name`, `association_status`, `enrolled_at`, and `ai_screening_consent_granted` (`date_of_birth`, `sex`, contact info, and `medical_histories` are omitted/inaccessible).
- **CSRF Protection:** State-changing cookie-authenticated requests enforce constant-time `X-CSRF-Token` validation (`require_csrf_if_cookie_auth`).
- **Browser Storage Policy:** Medical history and consent payloads are kept strictly in React component state and fetched over authenticated `credentials: "include"` API calls — never stored in `localStorage` or `sessionStorage`.
- **Audit Logging:** Reads and writes to profiles, medical histories, consents, and clinic associations log sanitized events to `audit_logs` without recording medications, free-text clinical notes, passwords, or tokens.
- **Retention & Deletion:** Foreign keys from `patient_clinic_associations`, `patient_medical_histories`, and `patient_consents` use `ondelete="RESTRICT"` on patient and clinic references (`SET NULL` on user actor references) so medical and consent audit trails cannot be cascade-deleted.

---

## 4. Regulatory & Operational Limitations

This codebase establishes technical privacy controls in software and **does not claim HIPAA, GDPR, or medical-device regulatory certification**, which require formal legal, organizational, encryption-at-rest/KMS, backup retention, and clinical governance assessments prior to live patient deployment.
