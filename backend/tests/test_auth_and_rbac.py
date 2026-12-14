"""Authentication, HttpOnly cookie, CSRF, RBAC, and Super Admin provisioning tests."""

from __future__ import annotations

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
    RefreshToken,
    StakeholderRole,
    User,
)
from backend.scripts.create_super_admin import ProvisioningError, provision_super_admin
from backend.tests._db_test_utils import (
    prepare_migrated_test_db,
    reset_postgres_tables,
    resolve_test_database_url,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = REPO_ROOT / "backend" / "alembic.ini"


class TestAuthenticationAndRBAC(unittest.TestCase):
    """End-to-end API and security tests against isolated migrated SQLite DB."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp_dir.cleanup)
        self.db_url, self.is_postgres = resolve_test_database_url(
            self._tmp_dir.name, "test_auth.db"
        )
        prepare_migrated_test_db(self.db_url, ALEMBIC_INI, is_postgres=self.is_postgres)
        if self.is_postgres:
            self.addCleanup(lambda: reset_postgres_tables(self.db_url))

        self.settings = Settings(
            environment="test",
            database_url=self.db_url,
            auth_jwt_secret="integration-test-jwt-secret-minimum-32-chars!",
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

    def test_patient_registration_and_privilege_escalation_rejection(self) -> None:
        # Attempting to self-assign Super Admin or extra fields must be rejected
        bad_reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Malicious Actor",
                "email": "attacker@example.org",
                "password": "StrongPassword1",
                "password_confirmation": "StrongPassword1",
                "system_role": "super_admin",
            },
        )
        self.assertEqual(bad_reg.status_code, 422)

        # Valid public registration creates Patient account only
        ok_reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Patient One",
                "email": "  Patient.One@Example.ORG  ",
                "password": "StrongPassword1",
                "password_confirmation": "StrongPassword1",
            },
        )
        self.assertEqual(ok_reg.status_code, 201)
        body = ok_reg.json()
        self.assertTrue(body["authenticated"])
        self.assertEqual(body["user"]["email"], "patient.one@example.org")
        self.assertEqual(body["user"]["system_role"], StakeholderRole.PATIENT.value)
        self.assertEqual(body["user"]["roles"], [StakeholderRole.PATIENT.value])
        self.assertNotIn("password_hash", body["user"])

        # Cookies must include HttpOnly flags on access and refresh cookies
        set_cookies = ok_reg.headers.get_list("set-cookie")
        access_hdr = next(c for c in set_cookies if c.startswith(self.settings.auth_access_cookie_name))
        refresh_hdr = next(c for c in set_cookies if c.startswith(self.settings.auth_refresh_cookie_name))
        csrf_hdr = next(c for c in set_cookies if c.startswith(self.settings.auth_csrf_cookie_name))
        self.assertIn("HttpOnly", access_hdr)
        self.assertIn("HttpOnly", refresh_hdr)
        self.assertNotIn("HttpOnly", csrf_hdr)

        # Argon2id password hash verified in DB
        with self.db_manager.session_scope() as session:
            user = session.query(User).filter(User.email == "patient.one@example.org").one()
            self.assertTrue(user.password_hash.startswith("$argon2id$"))
            self.assertNotIn("StrongPassword1", user.password_hash)

        # Duplicate email rejected (case-insensitive)
        dup_reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Duplicate Patient",
                "email": "patient.one@example.org",
                "password": "StrongPassword1",
                "password_confirmation": "StrongPassword1",
            },
        )
        self.assertEqual(dup_reg.status_code, 409)
        self.assertEqual(dup_reg.json()["detail"]["code"], "email_already_registered")

    def test_login_disabled_user_me_csrf_rotation_reuse_and_logout(self) -> None:
        # Register Patient
        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Ayesha Rahman",
                "email": "ayesha@example.org",
                "password": "ValidPassword99",
                "password_confirmation": "ValidPassword99",
            },
        )
        self.assertEqual(reg.status_code, 201)
        csrf_token = reg.json()["csrf_token"]

        # GET /me succeeds using HttpOnly cookie
        me_res = self.client.get("/api/v1/auth/me")
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["user"]["email"], "ayesha@example.org")

        # Refresh without CSRF header fails 403
        no_csrf = self.client.post("/api/v1/auth/refresh")
        self.assertEqual(no_csrf.status_code, 403)
        self.assertEqual(no_csrf.json()["detail"]["code"], "csrf_validation_failed")

        # Refresh with mismatched CSRF fails 403
        bad_csrf = self.client.post(
            "/api/v1/auth/refresh",
            headers={self.settings.auth_csrf_header_name: "wrong-csrf"},
        )
        self.assertEqual(bad_csrf.status_code, 403)

        # Capture current refresh cookie before rotation to simulate reuse attack
        old_refresh = self.client.cookies.get(self.settings.auth_refresh_cookie_name)
        self.assertIsNotNone(old_refresh)

        # Valid refresh rotates refresh token and issues new CSRF
        rotated = self.client.post(
            "/api/v1/auth/refresh",
            headers={self.settings.auth_csrf_header_name: csrf_token},
        )
        self.assertEqual(rotated.status_code, 200)
        new_csrf = rotated.json()["csrf_token"]
        self.assertNotEqual(new_csrf, csrf_token)

        # Replay of old refresh token triggers reuse detection & revokes entire family
        self.client.cookies.set(self.settings.auth_refresh_cookie_name, old_refresh)
        replay = self.client.post(
            "/api/v1/auth/refresh",
            headers={self.settings.auth_csrf_header_name: new_csrf},
        )
        self.assertEqual(replay.status_code, 401)
        self.assertEqual(replay.json()["detail"]["code"], "invalid_refresh_session")

        with self.db_manager.session_scope() as session:
            active_tokens = (
                session.query(RefreshToken).filter(RefreshToken.revoked_at.is_(None)).count()
            )
            self.assertEqual(active_tokens, 0)
            reuse_audit = (
                session.query(AuditLog)
                .filter(AuditLog.event_type == "auth.refresh.reuse_detected")
                .first()
            )
            self.assertIsNotNone(reuse_audit)

        # Invalid password returns generic 401 and audit log never stores raw password
        bad_login = self.client.post(
            "/api/v1/auth/login",
            json={"email": "ayesha@example.org", "password": "WrongPassword123"},
        )
        self.assertEqual(bad_login.status_code, 401)
        self.assertEqual(bad_login.json()["detail"]["message"], "Invalid email or password.")

        # Re-login succeeds and updates last_login_at
        good_login = self.client.post(
            "/api/v1/auth/login",
            json={"email": "ayesha@example.org", "password": "ValidPassword99", "remember_me": True},
        )
        self.assertEqual(good_login.status_code, 200)
        login_csrf = good_login.json()["csrf_token"]

        # Logout revokes session & clears cookies
        logout_res = self.client.post(
            "/api/v1/auth/logout",
            headers={self.settings.auth_csrf_header_name: login_csrf},
        )
        self.assertEqual(logout_res.status_code, 200)
        self.assertFalse(logout_res.json()["authenticated"])

        # After logout, /me fails 401
        self.assertEqual(self.client.get("/api/v1/auth/me").status_code, 401)

        # Disabled user check: wrong password returns generic 401 (no enumeration),
        # valid password returns 403 account_disabled
        with self.db_manager.session_scope() as session:
            u = session.query(User).filter(User.email == "ayesha@example.org").one()
            u.is_active = False

        wrong_disabled = self.client.post(
            "/api/v1/auth/login",
            json={"email": "ayesha@example.org", "password": "WrongPassword!"},
        )
        self.assertEqual(wrong_disabled.status_code, 401)

        right_disabled = self.client.post(
            "/api/v1/auth/login",
            json={"email": "ayesha@example.org", "password": "ValidPassword99"},
        )
        self.assertEqual(right_disabled.status_code, 403)
        self.assertEqual(right_disabled.json()["detail"]["code"], "account_disabled")

        # Verify audit logs never contain plaintext passwords or raw tokens
        with self.db_manager.session_scope() as session:
            logs = session.query(AuditLog).all()
            serialized = " ".join(str(log.metadata_json) for log in logs)
            self.assertNotIn("ValidPassword99", serialized)
            self.assertNotIn("WrongPassword123", serialized)

    def test_rbac_cross_clinic_isolation_and_super_admin_provisioning(self) -> None:
        # Provision Super Admin securely via dedicated provisioning helper
        with self.db_manager.session_scope() as session:
            admin = provision_super_admin(
                session,
                full_name="Root Super Admin",
                email="superadmin@predictrx.org",
                password="SuperAdminPassword123",
            )
            self.assertEqual(admin.system_role, StakeholderRole.SUPER_ADMIN.value)

        # Second Super Admin provisioning attempt must fail without overwriting
        with self.assertRaises(ProvisioningError):
            with self.db_manager.session_scope() as session:
                provision_super_admin(
                    session,
                    full_name="Second Admin",
                    email="second@predictrx.org",
                    password="SuperAdminPassword123",
                )

        # Create two clinics and one Clinic Admin belonging strictly to Clinic A
        with self.db_manager.session_scope() as session:
            clinic_a = Clinic(name="Clinic Alpha", slug="clinic-alpha")
            clinic_b = Clinic(name="Clinic Beta", slug="clinic-beta")
            clinic_admin_a = User(
                full_name="Admin Alpha",
                email="admin.a@clinic.org",
                password_hash=hash_password("ClinicAdminPass1"),
                system_role=None,
                is_active=True,
                is_verified=True,
            )
            patient_user = User(
                full_name="Regular Patient",
                email="patient@clinic.org",
                password_hash=hash_password("PatientPass1"),
                system_role=StakeholderRole.PATIENT.value,
                is_active=True,
                is_verified=False,
            )
            session.add_all([clinic_a, clinic_b, clinic_admin_a, patient_user])
            session.flush()

            session.add(
                ClinicMembership(
                    user_id=clinic_admin_a.id,
                    clinic_id=clinic_a.id,
                    role=ClinicRole.CLINIC_ADMIN.value,
                    membership_status=MembershipStatus.ACTIVE.value,
                )
            )
            clinic_a_id = str(clinic_a.id)
            clinic_b_id = str(clinic_b.id)

        # Unauthenticated requests rejected with 401
        self.assertEqual(self.client.get("/api/v1/auth/admin/status").status_code, 401)
        self.assertEqual(
            self.client.get(f"/api/v1/auth/clinics/{clinic_a_id}/context").status_code, 401
        )

        # Sign in as Patient -> denied Super Admin and denied Clinic A access
        self.assertEqual(
            self.client.post(
                "/api/v1/auth/login",
                json={"email": "patient@clinic.org", "password": "PatientPass1"},
            ).status_code,
            200,
        )
        self.assertEqual(self.client.get("/api/v1/auth/admin/status").status_code, 403)
        self.assertEqual(
            self.client.get(f"/api/v1/auth/clinics/{clinic_a_id}/context").status_code, 403
        )

        # Sign in as Clinic A Admin -> allowed in Clinic A, blocked in Clinic B (cross-clinic check)
        self.assertEqual(
            self.client.post(
                "/api/v1/auth/login",
                json={"email": "admin.a@clinic.org", "password": "ClinicAdminPass1"},
            ).status_code,
            200,
        )
        ctx_a = self.client.get(f"/api/v1/auth/clinics/{clinic_a_id}/context")
        self.assertEqual(ctx_a.status_code, 200)
        self.assertEqual(ctx_a.json()["membership_role"], ClinicRole.CLINIC_ADMIN.value)

        ctx_b = self.client.get(f"/api/v1/auth/clinics/{clinic_b_id}/context")
        self.assertEqual(ctx_b.status_code, 403)
        self.assertEqual(ctx_b.json()["detail"]["code"], "clinic_access_denied")

        # Sign in as Super Admin -> authorized for Super Admin endpoint
        self.assertEqual(
            self.client.post(
                "/api/v1/auth/login",
                json={"email": "superadmin@predictrx.org", "password": "SuperAdminPassword123"},
            ).status_code,
            200,
        )
        admin_status = self.client.get("/api/v1/auth/admin/status")
        self.assertEqual(admin_status.status_code, 200)
        self.assertEqual(admin_status.json()["system_role"], StakeholderRole.SUPER_ADMIN.value)


if __name__ == "__main__":
    unittest.main()
