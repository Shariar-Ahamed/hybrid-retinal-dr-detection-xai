# PredictRX Retina — Role & Permission Matrix (Patient Management Foundation)

## 1. Blueprint Authority (`PredictRX Retina.pdf`, Pages 4–5)

Permissions in this matrix are derived strictly from `PredictRX Retina.pdf`:
- **Super Admin:** System management
- **Clinic Admin:** Staff and clinic management
- **Ophthalmologist:** Review and approve reports (Module 4 clinical supervision)
- **Technician:** Upload retinal images (explicitly cannot give final clinical approval)
- **Researcher:** De-identified research data
- **Patient:** Own records and reports

---

## 2. Prompt 12 Patient Management Permission Matrix

| Capability | Patient | Clinic Admin (Clinic-Scoped) | Ophthalmologist (Clinic-Scoped) | Technician (Clinic-Scoped) | Researcher | Super Admin |
|---|---|---|---|---|---|---|
| Create / complete own `PatientProfile` | Allow (own only) | Deny (`403`) | Deny (`403`) | Deny (`403`) | Deny (`403`) | Deny (`403`) |
| Read / update own `PatientProfile` | Allow (own permitted fields) | N/A | N/A | N/A | Deny | Deny |
| Read own `PatientMedicalHistory` (`patient_reported` & `clinician_verified`) | Allow (own only) | Deny | N/A | Deny | Deny | Deny |
| Create / edit own `patient_reported` medical history | Allow (own only) | Deny (`403`) | Deny (`403`) | Deny (`403`) | Deny (`403`) | Deny (`403`) |
| Grant / view / withdraw own `PatientConsent` | Allow (own only) | Deny (`403`) | Deny (`403`) | Deny (`403`) | Deny (`403`) | Deny (`403`) |
| List clinic enrolled patient directory (`GET /patients/clinic/{clinic_id}`) | Deny (`403`) | Allow (active clinic member) | Allow (active clinic member) | Allow (minimal intake fields only) | Deny (`403`) | Deny unless explicit clinic membership (`403`) |
| Enroll / update patient-clinic association (`POST/PATCH .../associations`) | Deny (`403`) | Allow (active clinic admin only) | Deny (`403`) | Deny (`403`) | Deny (`403`) | Deny unless explicit clinic admin membership (`403`) |
| View clinic-enrolled patient profile & consent status | Deny (`403`) | Allow (enrolled in clinic) | Allow (enrolled in clinic) | Minimal intake ref & screening consent check only | Deny (`403`) | Deny (`403`) |
| View clinic-enrolled patient `PatientMedicalHistory` | Own only (`me/`) | Deny (`403`) — see Clarifications | Allow (enrolled in clinic) | Deny (`403`) | Deny (`403`) | Deny (`403`) |
| Create / verify `clinician_verified` medical history (`entry_source="clinician_verified"`) | Deny (`403`) | Deny (`403`) | Allow (enrolled in clinic) | Deny (`403`) | Deny (`403`) | Deny (`403`) |
| Cross-clinic access (changing `clinic_id` or `patient_id` in URL) | N/A | Deny (`403` / `404`) | Deny (`403` / `404`) | Deny (`403` / `404`) | Deny (`403`) | Deny (`403`) |

---

## 3. Items Marked for Clarification (Not Guessed)

1. **Clinic Admin Access to Granular Medical History:** The blueprint assigns Clinic Admin *"Staff and clinic management"* without explicitly granting clinical diagnosis/medical-history access. Prompt 12 blocks `clinic_admin` from reading or editing `PatientMedicalHistory` (`403`) until product owners confirm whether administrative staff may view non-diagnostic history summaries.
2. **Technician Patient Intake Scope:** The blueprint states Technician *"Upload retinal images"* without specifying patient registration/demographic editing. Prompt 12 restricts Technicians to minimal directory lookup (`patient_ref`, `display_name`, active screening consent flag) without profile/medical history modification.
3. **Researcher Cohort Scope:** The blueprint assigns *"De-identified research data"* without clarifying single-clinic vs cross-clinic cohort scope. All identifiable Prompt 12 endpoints deny Researchers (`403`); de-identified export pipelines belong to a separate future phase.
4. **Super Admin Break-Glass Clinical Access:** Super Admin has *"System management"* without automatic clinical chart access; clinic-scoped patient endpoints enforce explicit clinic membership rather than allowing silent global clinical access.
