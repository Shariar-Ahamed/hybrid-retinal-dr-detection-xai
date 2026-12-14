"""Isolated database, ORM relationship, constraint, and Alembic migration tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import tempfile
import unittest
import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from backend.app.core.config import Settings, sanitize_database_url
from backend.app.core.security import hash_password, hash_refresh_token
from backend.app.db.base import Base
from backend.app.db.session import DatabaseSessionManager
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
from backend.tests._db_test_utils import (
    prepare_migrated_test_db,
    reset_postgres_tables,
    resolve_test_database_url,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = REPO_ROOT / "backend" / "alembic.ini"


class TestDatabaseAndMigrations(unittest.TestCase):
    """Verify Alembic lifecycle, constraints, foreign keys, and transaction safety."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp_dir.cleanup)
        self.db_url, self.is_postgres = resolve_test_database_url(
            self._tmp_dir.name, "test_migration.db"
        )
        if self.is_postgres:
            self.addCleanup(lambda: reset_postgres_tables(self.db_url))

        self.settings = Settings(
            environment="test",
            database_url=self.db_url,
            auth_jwt_secret="test-jwt-secret-key-at-least-32-chars-long!",
            auto_load_model_on_startup=False,
            rag_auto_initialize_on_startup=False,
            visual_auto_load_index_on_startup=False,
        )

    def _alembic_config(self) -> Config:
        cfg = Config(str(ALEMBIC_INI))
        cfg.set_main_option("sqlalchemy.url", self.db_url)
        return cfg

    def test_alembic_upgrade_downgrade_upgrade_cycle(self) -> None:
        cfg = self._alembic_config()

        command.upgrade(cfg, "head")
        engine = create_engine(self.db_url)
        try:
            tables = set(inspect(engine).get_table_names())
            self.assertTrue(
                {
                    "users",
                    "clinics",
                    "clinic_memberships",
                    "refresh_tokens",
                    "audit_logs",
                    "patient_profiles",
                    "patient_clinic_associations",
                    "patient_medical_histories",
                    "patient_consents",
                    "retinal_scans",
                    "ai_analyses",
                    "analysis_artifacts",
                    "analysis_events",
                    "alembic_version",
                }.issubset(tables)
            )
            # Check Base metadata matches migrated tables cleanly
            for table_name in Base.metadata.tables:
                migrated_cols = {c["name"] for c in inspect(engine).get_columns(table_name)}
                model_cols = {c.name for c in Base.metadata.tables[table_name].columns}
                self.assertEqual(model_cols, migrated_cols)

            if self.is_postgres:
                self.assertEqual(engine.dialect.name, "postgresql")
                with engine.connect() as conn:
                    pg_indexes = {
                        row[0]
                        for row in conn.execute(
                            text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
                        )
                    }
                    self.assertIn("uq_patient_clinic_active", pg_indexes)
                    self.assertIn("uq_retinal_scans_patient_idempotency", pg_indexes)

                    col_types = {
                        (row[0], row[1]): row[2]
                        for row in conn.execute(
                            text(
                                "SELECT table_name, column_name, data_type "
                                "FROM information_schema.columns "
                                "WHERE table_schema = 'public'"
                            )
                        )
                    }
                    self.assertEqual(col_types[("retinal_scans", "id")], "uuid")
                    self.assertEqual(col_types[("ai_analyses", "class_probabilities")], "jsonb")
                    self.assertEqual(col_types[("analysis_artifacts", "metadata")], "jsonb")
                    self.assertEqual(col_types[("retinal_scans", "uploaded_at")], "timestamp with time zone")
        finally:
            engine.dispose()

        command.downgrade(cfg, "-1")
        engine_after_step = create_engine(self.db_url)
        try:
            step_tables = set(inspect(engine_after_step).get_table_names())
            self.assertNotIn("retinal_scans", step_tables)
            self.assertNotIn("ai_analyses", step_tables)
            self.assertNotIn("analysis_artifacts", step_tables)
            self.assertNotIn("analysis_events", step_tables)
            self.assertIn("patient_profiles", step_tables)
            self.assertIn("users", step_tables)
        finally:
            engine_after_step.dispose()

        command.downgrade(cfg, "base")
        engine_after_down = create_engine(self.db_url)
        try:
            remaining = set(inspect(engine_after_down).get_table_names()) - {"alembic_version"}
            self.assertEqual(remaining, set())
        finally:
            engine_after_down.dispose()

        command.upgrade(cfg, "head")
        engine_reup = create_engine(self.db_url)
        try:
            reup_tables = set(inspect(engine_reup).get_table_names())
            self.assertIn("users", reup_tables)
            self.assertIn("patient_profiles", reup_tables)
            self.assertIn("retinal_scans", reup_tables)
            self.assertIn("ai_analyses", reup_tables)
        finally:
            engine_reup.dispose()

    def test_constraints_relationships_and_rollback(self) -> None:
        prepare_migrated_test_db(self.db_url, ALEMBIC_INI, is_postgres=self.is_postgres)
        manager = DatabaseSessionManager(settings=self.settings, database_url=self.db_url)
        self.addCleanup(manager.dispose)
        self.assertTrue(manager.is_healthy())

        # Create user, clinic, membership, refresh token, audit log
        with manager.session_scope() as session:
            user = User(
                full_name="Dr. Rahim",
                email="rahim@clinic.org",
                password_hash=hash_password("ClinicPass123!"),
                system_role=None,
            )
            clinic = Clinic(
                name="Dhaka Retina Center",
                slug="dhaka-retina-center",
                contact_email="info@dhakaretina.org",
            )
            session.add_all([user, clinic])
            session.flush()

            membership = ClinicMembership(
                user_id=user.id,
                clinic_id=clinic.id,
                role=ClinicRole.OPHTHALMOLOGIST.value,
                membership_status=MembershipStatus.ACTIVE.value,
            )
            token = RefreshToken(
                user_id=user.id,
                family_id=uuid.uuid4(),
                token_hash=hash_refresh_token("opaque-secret-value"),
                expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            )
            audit = AuditLog(
                user_id=user.id,
                event_type="auth.test.created",
                resource_type="user",
                resource_id=str(user.id),
                metadata_json={"safe_field": "ok"},
            )
            session.add_all([membership, token, audit])
            user_id = user.id
            clinic_id = clinic.id

        # Duplicate normalized email must fail IntegrityError
        with self.assertRaises(IntegrityError):
            with manager.session_scope() as session:
                session.add(
                    User(
                        full_name="Duplicate",
                        email="rahim@clinic.org",
                        password_hash=hash_password("AnotherPass1!"),
                        system_role=StakeholderRole.PATIENT.value,
                    )
                )

        # Duplicate (user_id, clinic_id) membership must fail IntegrityError
        with self.assertRaises(IntegrityError):
            with manager.session_scope() as session:
                session.add(
                    ClinicMembership(
                        user_id=user_id,
                        clinic_id=clinic_id,
                        role=ClinicRole.TECHNICIAN.value,
                    )
                )

        # Deleting a clinic that has active memberships must fail RESTRICT FK protection
        with self.assertRaises(IntegrityError):
            with manager.session_scope() as session:
                clinic_obj = session.get(Clinic, clinic_id)
                session.delete(clinic_obj)

        # Rollback on unhandled error leaves no uncommitted partial rows
        with self.assertRaises(RuntimeError):
            with manager.session_scope() as session:
                session.add(
                    Clinic(
                        name="Uncommitted Clinic",
                        slug="uncommitted-clinic",
                    )
                )
                raise RuntimeError("Force rollback")

        with manager.session_scope() as session:
            rolled_back = (
                session.query(Clinic).filter(Clinic.slug == "uncommitted-clinic").first()
            )
            self.assertIsNone(rolled_back)

    def test_database_url_credential_masking(self) -> None:
        masked = sanitize_database_url(
            "postgresql+psycopg://retina_app:SuperSecret99!@db.internal:5432/predictrx"
        )
        self.assertNotIn("SuperSecret99!", masked)
        self.assertIn("retina_app:***@", masked)
        self.assertIn("db.internal:5432/predictrx", masked)

    def test_postgresql_test_url_guard_rejects_sqlite_fallback(self) -> None:
        prior = os.environ.get("TEST_DATABASE_URL")
        try:
            os.environ["TEST_DATABASE_URL"] = "sqlite:///tmp/fake_pg.db"
            with self.assertRaises(RuntimeError):
                resolve_test_database_url(self._tmp_dir.name, "unused.db")
        finally:
            if prior is None:
                os.environ.pop("TEST_DATABASE_URL", None)
            else:
                os.environ["TEST_DATABASE_URL"] = prior


if __name__ == "__main__":
    unittest.main()
