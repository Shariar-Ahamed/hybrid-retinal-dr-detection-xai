"""Patient Management, Consent Versioning, Clinic Scoping, RBAC, and IDOR tests."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.security import hash_password
from backend.app.db.session import DatabaseSessionManager
from backend.app.main import create_app
from backend.app.models import (
    AuditLog,
    Clinic,
    ClinicMembership,
    ClinicRole,
    MembershipStatus,
    StakeholderRole,
    User,
)
from backend.tests._db_test_utils import (
    prepare_migrated_test_db,
    reset_postgres_tables,
    resolve_test_database_url,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = REPO_ROOT / "backend" / "alembic.ini"


class TestPatientManagementAPI(unittest.TestCase):
    """End-to-end verification of patient workflows, consent versioning, clinic isolation, and RBAC."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp_dir.cleanup)

        self.db_url, self.is_postgres = resolve_test_database_url(
            self._tmp_dir.name, "test_patient.db"
        )
        prepare_migrated_test_db(self.db_url, ALEMBIC_INI, is_postgres=self.is_postgres)
        if self.is_postgres:
            self.addCleanup(lambda: reset_postgres_tables(self.db_url))

        self.settings = Settings(
            environment="test",
            database_url=self.db_url,
            auth_jwt_secret="patient-test-jwt-secret-minimum-32-chars!!",
            auto_load_model_on_startup=False,
            rag_auto_initialize_on_startup=False,
            visual_auto_load_index_on_startup=False,
        )
        self.app = create_app(self.settings)
        self.db_manager = DatabaseSessionManager(settings=self.settings, database_url=self.db_url)
        self.app.state.db_manager = self.db_manager
        self.client = TestClient(self.app)
        self.addCleanup(self.db_manager.dispose)
        self.addCleanup(self.client.close)

        self._seed_stakeholders()

    def _seed_stakeholders(self) -> None:
        with self.db_manager.session_scope() as session:
            clinic_a = Clinic(name="Clinic Alpha", slug="clinic-alpha-pm")
            clinic_b = Clinic(name="Clinic Beta", slug="clinic-beta-pm")

            admin_a = User(
                full_name="Clinic A Admin",
                email="cadmin.a@clinic.org",
                password_hash=hash_password("ClinicAdminPass1"),
                system_role=None,
                is_active=True,
                is_verified=True,
            )
            ophth_a = User(
                full_name="Dr. Eye A",
                email="doctor.a@clinic.org",
                password_hash=hash_password("DoctorPass1"),
                system_role=None,
                is_active=True,
                is_verified=True,
            )
            ophth_b = User(
                full_name="Dr. Eye B",
                email="doctor.b@clinic.org",
                password_hash=hash_password("DoctorPass1"),
                system_role=None,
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
            researcher = User(
                full_name="Dr. Researcher",
                email="researcher@org.org",
                password_hash=hash_password("ResearchPass1"),
                system_role=StakeholderRole.RESEARCHER.value,
                is_active=True,
                is_verified=True,
            )
            super_admin = User(
                full_name="Super Admin",
                email="super@org.org",
                password_hash=hash_password("SuperPass1"),
                system_role=StakeholderRole.SUPER_ADMIN.value,
                is_active=True,
                is_verified=True,
            )
            session.add_all(
                [clinic_a, clinic_b, admin_a, ophth_a, ophth_b, tech_a, researcher, super_admin]
            )
            session.flush()

            session.add_all(
                [
                    ClinicMembership(
                        user_id=admin_a.id,
                        clinic_id=clinic_a.id,
                        role=ClinicRole.CLINIC_ADMIN.value,
                        membership_status=MembershipStatus.ACTIVE.value,
                    ),
                    ClinicMembership(
                        user_id=ophth_a.id,
                        clinic_id=clinic_a.id,
                        role=ClinicRole.OPHTHALMOLOGIST.value,
                        membership_status=MembershipStatus.ACTIVE.value,
                    ),
                    ClinicMembership(
                        user_id=tech_a.id,
                        clinic_id=clinic_a.id,
                        role=ClinicRole.TECHNICIAN.value,
                        membership_status=MembershipStatus.ACTIVE.value,
                    ),
                    ClinicMembership(
                        user_id=ophth_b.id,
                        clinic_id=clinic_b.id,
                        role=ClinicRole.OPHTHALMOLOGIST.value,
                        membership_status=MembershipStatus.ACTIVE.value,
                    ),
                ]
            )
            self.clinic_a_id = str(clinic_a.id)
            self.clinic_b_id = str(clinic_b.id)

    def _login_as(self, email: str, password: str) -> dict[str, str]:
        res = self.client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        self.assertEqual(res.status_code, 200)
        return {self.settings.auth_csrf_header_name: res.json()["csrf_token"]}

    def _register_patient(self, email: str, name: str) -> dict[str, str]:
        res = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": name,
                "email": email,
                "password": "PatientPassword1",
                "password_confirmation": "PatientPassword1",
            },
        )
        self.assertEqual(res.status_code, 201)
        return {self.settings.auth_csrf_header_name: res.json()["csrf_token"]}

    def test_patient_profile_medical_history_and_consent_lifecycle(self) -> None:
        # Unauthenticated patient access rejected
        self.assertEqual(self.client.get("/api/v1/patients/me/profile").status_code, 401)

        csrf = self._register_patient("pat.one@example.org", "Patient One")

        # Profile missing initially -> 404
        self.assertEqual(self.client.get("/api/v1/patients/me/profile").status_code, 404)

        # Missing CSRF header on cookie POST rejected -> 403
        no_csrf = self.client.post(
            "/api/v1/patients/me/profile",
            json={"display_name": "Patient One"},
        )
        self.assertEqual(no_csrf.status_code, 403)

        # Create own profile cleanly
        created = self.client.post(
            "/api/v1/patients/me/profile",
            headers=csrf,
            json={
                "display_name": "Patient One Preferred",
                "date_of_birth": "1972-05-14",
                "sex": "female",
                "contact_phone": "+8801700000001",
            },
        )
        self.assertEqual(created.status_code, 201)
        profile_data = created.json()
        self.assertTrue(profile_data["patient_ref"].startswith("PT-"))
        self.assertEqual(profile_data["display_name"], "Patient One Preferred")
        patient_id = profile_data["id"]

        # Duplicate profile create rejected -> 409
        dup = self.client.post(
            "/api/v1/patients/me/profile",
            headers=csrf,
            json={"display_name": "Dup"},
        )
        self.assertEqual(dup.status_code, 409)

        # Update own permitted fields
        updated = self.client.patch(
            "/api/v1/patients/me/profile",
            headers=csrf,
            json={"contact_phone": "+8801700000099"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["contact_phone"], "+8801700000099")

        # Patient-reported medical history creation & update
        mh_res = self.client.post(
            "/api/v1/patients/me/medical-history",
            headers=csrf,
            json={
                "diabetes_type": "type_2",
                "diabetes_duration_years": 9.5,
                "existing_diagnoses": ["Hypertension"],
                "current_medications": ["Metformin 500mg"],
                "allergies": ["Sulfa"],
            },
        )
        self.assertEqual(mh_res.status_code, 201)
        mh_entry = mh_res.json()
        self.assertEqual(mh_entry["entry_source"], "patient_reported")
        self.assertIsNone(mh_entry["verified_by_user_id"])

        mh_upd = self.client.put(
            f"/api/v1/patients/me/medical-history/{mh_entry['id']}",
            headers=csrf,
            json={
                "diabetes_type": "type_2",
                "diabetes_duration_years": 10.0,
                "current_medications": ["Metformin 1000mg"],
            },
        )
        self.assertEqual(mh_upd.status_code, 200)
        self.assertEqual(mh_upd.json()["diabetes_duration_years"], 10.0)

        # Grant AI screening consent ONLY -> research and clinic_sharing must stay False!
        c_res = self.client.post(
            "/api/v1/patients/me/consents",
            headers=csrf,
            json={
                "consent_type": "ai_screening",
                "purpose": "AI diabetic retinopathy screening support.",
                "document_version": "v1.0-2026-12",
            },
        )
        self.assertEqual(c_res.status_code, 201)
        consent_id = c_res.json()["id"]

        list_c = self.client.get("/api/v1/patients/me/consents")
        self.assertEqual(list_c.status_code, 200)
        eff = {
            item["consent_type"]: item["is_granted_active"]
            for item in list_c.json()["effective_statuses"]
        }
        self.assertTrue(eff["ai_screening"])
        self.assertFalse(eff["research_deidentified"])
        self.assertFalse(eff["clinic_sharing"])
        self.assertFalse(eff["clinical_data_storage"])

        # Withdraw AI screening consent -> effective active flag becomes False
        w_res = self.client.post(
            f"/api/v1/patients/me/consents/{consent_id}/withdraw",
            headers=csrf,
            json={"withdrawal_reason": "Patient revoked screening consent."},
        )
        self.assertEqual(w_res.status_code, 200)
        self.assertEqual(w_res.json()["status"], "withdrawn")
        self.assertIsNotNone(w_res.json()["withdrawn_at"])

        # Double withdrawal rejected -> 409
        w_dup = self.client.post(
            f"/api/v1/patients/me/consents/{consent_id}/withdraw",
            headers=csrf,
            json={},
        )
        self.assertEqual(w_dup.status_code, 409)

        list_after = self.client.get("/api/v1/patients/me/consents").json()
        eff_after = {
            item["consent_type"]: item["is_granted_active"]
            for item in list_after["effective_statuses"]
        }
        self.assertFalse(eff_after["ai_screening"])
        self.assertEqual(len(list_after["history"]), 1)

        # Patient CANNOT view clinic directory even with valid clinic UUID
        self.assertEqual(
            self.client.get(f"/api/v1/patients/clinic/{self.clinic_a_id}").status_code,
            403,
        )
        self.assertIsNotNone(patient_id)

    def test_clinic_scoping_rbac_idor_and_audit_logging(self) -> None:
        # Register Patient A and Patient B
        csrf_a = self._register_patient("pat.a@example.org", "Patient Alpha")
        p_a = self.client.post(
            "/api/v1/patients/me/profile",
            headers=csrf_a,
            json={"display_name": "Patient Alpha", "sex": "male", "contact_phone": "+880111"},
        ).json()
        # Grant AI screening consent for Patient Alpha
        self.client.post(
            "/api/v1/patients/me/consents",
            headers=csrf_a,
            json={
                "consent_type": "ai_screening",
                "purpose": "AI screening consent.",
                "document_version": "v1.0",
            },
        )
        self.client.post(
            "/api/v1/patients/me/medical-history",
            headers=csrf_a,
            json={
                "diabetes_type": "type_1",
                "current_medications": ["Insulin Glargine"],
                "clinical_notes": "Sensitive patient self-note",
            },
        )

        csrf_b = self._register_patient("pat.b@example.org", "Patient Beta")
        p_b = self.client.post(
            "/api/v1/patients/me/profile",
            headers=csrf_b,
            json={"display_name": "Patient Beta", "sex": "female"},
        ).json()

        # Researcher CANNOT access self-service or clinic patient endpoints -> 403
        self._login_as("researcher@org.org", "ResearchPass1")
        self.assertEqual(self.client.get("/api/v1/patients/me/profile").status_code, 403)
        self.assertEqual(
            self.client.get(f"/api/v1/patients/clinic/{self.clinic_a_id}").status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/patients/clinic/{self.clinic_a_id}/patients/{p_a['id']}"
            ).status_code,
            403,
        )

        # Super Admin CANNOT implicitly browse clinic patient data without membership -> 403
        self._login_as("super@org.org", "SuperPass1")
        self.assertEqual(
            self.client.get(f"/api/v1/patients/clinic/{self.clinic_a_id}").status_code,
            403,
        )

        # Clinic A Admin enrolls Patient Alpha (NOT Patient Beta) into Clinic A
        csrf_admin = self._login_as("cadmin.a@clinic.org", "ClinicAdminPass1")
        enroll = self.client.post(
            f"/api/v1/patients/clinic/{self.clinic_a_id}/associations",
            headers=csrf_admin,
            json={"patient_ref": p_a["patient_ref"], "notes": "Baseline enrollment"},
        )
        self.assertEqual(enroll.status_code, 201)

        # Duplicate active association rejected -> 409
        enroll_dup = self.client.post(
            f"/api/v1/patients/clinic/{self.clinic_a_id}/associations",
            headers=csrf_admin,
            json={"patient_ref": p_a["patient_ref"]},
        )
        self.assertEqual(enroll_dup.status_code, 409)

        # Clinic Admin CANNOT read clinical medical history -> 403; detail hides medical_histories
        self.assertEqual(
            self.client.get(
                f"/api/v1/patients/clinic/{self.clinic_a_id}/patients/{p_a['id']}/medical-history"
            ).status_code,
            403,
        )
        admin_detail = self.client.get(
            f"/api/v1/patients/clinic/{self.clinic_a_id}/patients/{p_a['id']}"
        )
        self.assertEqual(admin_detail.status_code, 200)
        self.assertFalse(admin_detail.json()["medical_history_access_granted"])
        self.assertEqual(admin_detail.json()["medical_histories"], [])

        # Cross-clinic IDOR blocked for Clinic A Admin targeting Clinic B -> 403
        self.assertEqual(
            self.client.get(f"/api/v1/patients/clinic/{self.clinic_b_id}").status_code,
            403,
        )

        # Technician in Clinic A sees minimal intake lookup only (no DOB/sex/medical history)
        self._login_as("tech.a@clinic.org", "TechPass1")
        tech_dir = self.client.get(f"/api/v1/patients/clinic/{self.clinic_a_id}")
        self.assertEqual(tech_dir.status_code, 200)
        tech_row = tech_dir.json()["patients"][0]
        self.assertEqual(tech_row["patient_ref"], p_a["patient_ref"])
        self.assertIsNone(tech_row["date_of_birth"])
        self.assertIsNone(tech_row["sex"])
        self.assertTrue(tech_row["ai_screening_consent_granted"])
        # Technician denied detail & medical history -> 403
        self.assertEqual(
            self.client.get(
                f"/api/v1/patients/clinic/{self.clinic_a_id}/patients/{p_a['id']}"
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/patients/clinic/{self.clinic_a_id}/patients/{p_a['id']}/medical-history"
            ).status_code,
            403,
        )

        # Ophthalmologist in Clinic B CANNOT access Clinic A or Patient Alpha -> 403 / 404
        self._login_as("doctor.b@clinic.org", "DoctorPass1")
        self.assertEqual(
            self.client.get(
                f"/api/v1/patients/clinic/{self.clinic_a_id}/patients/{p_a['id']}"
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/patients/clinic/{self.clinic_b_id}/patients/{p_a['id']}"
            ).status_code,
            404,
        )

        # Ophthalmologist in Clinic A views Patient Alpha + records clinician_verified history,
        # but gets 404 IDOR response when guessing Patient Beta's UUID!
        csrf_doc = self._login_as("doctor.a@clinic.org", "DoctorPass1")
        self.assertEqual(
            self.client.get(
                f"/api/v1/patients/clinic/{self.clinic_a_id}/patients/{p_b['id']}"
            ).status_code,
            404,
        )
        verified_res = self.client.post(
            f"/api/v1/patients/clinic/{self.clinic_a_id}/patients/{p_a['id']}/medical-history",
            headers=csrf_doc,
            json={
                "diabetes_type": "type_1",
                "diabetes_duration_years": 12.0,
                "existing_diagnoses": ["Type 1 Diabetes Mellitus"],
                "clinical_notes": "Confirmed glycemic control review.",
            },
        )
        self.assertEqual(verified_res.status_code, 201)
        verified_id = verified_res.json()["id"]
        self.assertEqual(verified_res.json()["entry_source"], "clinician_verified")
        self.assertIsNotNone(verified_res.json()["verified_by_user_id"])

        # Patient Alpha CANNOT edit the clinician-verified entry -> 403
        csrf_a = self._login_as("pat.a@example.org", "PatientPassword1")
        tamper = self.client.put(
            f"/api/v1/patients/me/medical-history/{verified_id}",
            headers=csrf_a,
            json={"clinical_notes": "Tampered by patient"},
        )
        self.assertEqual(tamper.status_code, 403)
        self.assertEqual(tamper.json()["detail"]["code"], "clinician_record_immutable_by_patient")

        # Clinic Admin can transition association status to inactive while preserving row,
        # and re-enrolling creates a new active association cleanly
        csrf_admin = self._login_as("cadmin.a@clinic.org", "ClinicAdminPass1")
        deact = self.client.patch(
            f"/api/v1/patients/clinic/{self.clinic_a_id}/associations/{p_a['id']}",
            headers=csrf_admin,
            json={"association_status": "inactive", "notes": "Completed visit"},
        )
        self.assertEqual(deact.status_code, 200)
        self.assertEqual(deact.json()["association_status"], "inactive")

        re_enroll = self.client.post(
            f"/api/v1/patients/clinic/{self.clinic_a_id}/associations",
            headers=csrf_admin,
            json={"patient_id": p_a["id"], "notes": "Follow-up enrollment"},
        )
        self.assertEqual(re_enroll.status_code, 201)

        # Verify audit logs recorded events without storing clinical notes or secrets
        with self.db_manager.session_scope() as session:
            logs = session.query(AuditLog).all()
            events = {log.event_type for log in logs}
            self.assertIn("patient.profile.created", events)
            self.assertIn("patient.clinic_association.created", events)
            self.assertIn("patient.medical_history.verified", events)
            metadata_text = " ".join(str(log.metadata_json) for log in logs)
            self.assertNotIn("Insulin Glargine", metadata_text)
            self.assertNotIn("Sensitive patient self-note", metadata_text)


if __name__ == "__main__":
    unittest.main()
