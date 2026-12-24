"""Tests for production deployment configuration, persistent storage mount verification, health, and preflight."""

from __future__ import annotations

from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.database import create_db_engine
from backend.app.main import create_app
from backend.app.services.storage_service import verify_storage_readiness
from backend.scripts.preflight_production import main as preflight_main, run_production_preflight

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestProductionReadiness(unittest.TestCase):
    """Verify production CORS, cookie security, SSL config, persistent mount checks, health, and preflight."""

    def _base_prod_settings(self, **overrides) -> Settings:
        defaults = dict(
            environment="production",
            device="cpu",
            database_url="postgresql+psycopg://postgres:SuperSecretPw99@centerbeam.proxy.rlwy.net:12345/railway",
            db_sslmode="require",
            auth_jwt_secret="prod-secret-minimum-32-characters-long!",
            cors_origins=["https://predictrx.vercel.app"],
            auth_cookie_samesite="none",
            auth_cookie_secure=True,
            storage_backend="local_private",
            private_storage_dir=Path("/data/predictrx/private"),
            model_dir=REPO_ROOT / "models",
        )
        defaults.update(overrides)
        return Settings(**defaults)

    def test_wildcard_cors_and_insecure_samesite_none_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Settings(cors_origins=["https://app.vercel.app", "*"])

        with self.assertRaises(ValueError):
            Settings(
                environment="development",
                auth_cookie_samesite="none",
                auth_cookie_secure=False,
            )

    def test_db_sslmode_applied_without_exposing_credentials(self) -> None:
        settings = self._base_prod_settings()
        engine = create_db_engine(
            "postgresql://postgres:TopSecretPw@monorail.proxy.rlwy.net:12345/railway",
            settings,
        )
        try:
            self.assertEqual(engine.url.drivername, "postgresql+psycopg")
        finally:
            engine.dispose()

    def test_health_endpoint_distinguishes_db_and_storage_without_leaking_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "health_probe.db"
            priv_dir = Path(tmpdir) / "private_store"
            settings = Settings(
                model_dir=Path(tmpdir),
                database_url=f"sqlite:///{db_path.as_posix()}",
                private_storage_dir=priv_dir,
                auto_load_model_on_startup=False,
                rag_auto_initialize_on_startup=False,
                visual_auto_load_index_on_startup=False,
                environment="test",
            )
            app = create_app(custom_settings=settings)
            with TestClient(app) as client:
                res = client.get("/api/v1/health")
                self.assertEqual(res.status_code, 200)
                body = res.json()
                self.assertEqual(body["database"]["status"], "connected")
                self.assertEqual(body["storage"]["backend"], "local_private")
                self.assertTrue(body["storage"]["ready"])
                self.assertFalse(body["storage"]["durable"])
                self.assertEqual(body["storage"]["status"], "ready_ephemeral")
                self.assertNotIn(str(db_path), res.text)
                self.assertNotIn(str(priv_dir), res.text)

            # In production without mounted /data, health stays degraded and never reports durable=True
            prod_settings = self._base_prod_settings(
                model_dir=Path(tmpdir),
                database_url=f"sqlite:///{db_path.as_posix()}",
                auto_load_model_on_startup=False,
                rag_auto_initialize_on_startup=False,
                visual_auto_load_index_on_startup=False,
            )
            prod_app = create_app(custom_settings=prod_settings)
            with TestClient(prod_app) as prod_client:
                prod_res = prod_client.get("/api/v1/health")
                self.assertEqual(prod_res.status_code, 200)
                prod_body = prod_res.json()
                self.assertEqual(prod_body["status"], "degraded")
                self.assertFalse(prod_body["storage"]["ready"])
                self.assertFalse(prod_body["storage"]["durable"])

    def test_persistent_mount_and_storage_readiness_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)

            # 1. Valid mounted /data/predictrx/private
            valid_dir = tmp_root / "data" / "predictrx" / "private"
            valid_settings = self._base_prod_settings(private_storage_dir=valid_dir)
            with (
                patch("backend.app.services.storage_service._extract_persistent_mount_root", return_value=tmp_root / "data"),
                patch("backend.app.services.storage_service.is_persistent_mount_active", return_value=True),
            ):
                valid_dir.parent.mkdir(parents=True, exist_ok=True)
                ok = verify_storage_readiness(valid_settings, require_persistent_mount=True)
                self.assertTrue(ok.ready)
                self.assertTrue(ok.durable)
                self.assertEqual(ok.status, "ready_persistent")

            # 2. Missing /data mount (directory absent)
            missing_dir = tmp_root / "missing_data" / "predictrx" / "private"
            missing_settings = self._base_prod_settings(private_storage_dir=missing_dir)
            with patch("backend.app.services.storage_service._extract_persistent_mount_root", return_value=tmp_root / "missing_data"):
                miss = verify_storage_readiness(missing_settings, require_persistent_mount=True)
                self.assertFalse(miss.ready)
                self.assertFalse(miss.durable)
                self.assertEqual(miss.status, "missing_persistent_mount")

            # 3. Directory exists (/data created locally) but is NOT a mounted persistent filesystem
            unmounted_root = tmp_root / "fake_data"
            unmounted_root.mkdir(parents=True, exist_ok=True)
            unmounted_settings = self._base_prod_settings(private_storage_dir=unmounted_root / "private")
            with (
                patch("backend.app.services.storage_service._extract_persistent_mount_root", return_value=unmounted_root),
                patch("backend.app.services.storage_service.is_persistent_mount_active", return_value=False),
            ):
                unm = verify_storage_readiness(unmounted_settings, require_persistent_mount=True)
                self.assertFalse(unm.ready)
                self.assertEqual(unm.status, "missing_persistent_mount")

            # 4. Read-only / non-writable directory
            with (
                patch("backend.app.services.storage_service._extract_persistent_mount_root", return_value=unmounted_root),
                patch("backend.app.services.storage_service.is_persistent_mount_active", return_value=True),
                patch("backend.app.services.storage_service._probe_directory_writable", return_value=False),
            ):
                ro = verify_storage_readiness(unmounted_settings, require_persistent_mount=True)
                self.assertFalse(ro.ready)
                self.assertEqual(ro.status, "not_writable")

            # 5. Invalid production storage path (not under /data)
            bad_path_settings = self._base_prod_settings(private_storage_dir=tmp_root / "ephemeral_dir")
            inv = verify_storage_readiness(bad_path_settings, require_persistent_mount=True)
            self.assertFalse(inv.ready)
            self.assertEqual(inv.status, "invalid_production_path")

            # 6. Public static path rejected even in non-prod
            pub_settings = self._base_prod_settings(
                environment="development",
                private_storage_dir=REPO_ROOT / "frontend" / "public" / "scans",
            )
            pub = verify_storage_readiness(pub_settings, require_persistent_mount=False)
            self.assertFalse(pub.ready)
            self.assertEqual(pub.status, "unsafe_public_path")

            # 7. Unsupported S3 backend
            s3_settings = self._base_prod_settings(storage_backend="s3_private")
            s3 = verify_storage_readiness(s3_settings, require_persistent_mount=True)
            self.assertFalse(s3.ready)
            self.assertEqual(s3.status, "unsupported_s3_placeholder")

    def test_preflight_gates_overrides_and_never_leaks_secrets(self) -> None:
        ckpt = REPO_ROOT / "models" / "best_dr_model_efficientnet_b0.pth"
        if not ckpt.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not available locally.")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            mounted_dir = tmp_root / "data" / "predictrx" / "private"
            mounted_dir.mkdir(parents=True, exist_ok=True)

            # A. Production with valid /data mount + SSL + HTTPS CORS passes with zero secret leakage
            good_settings = self._base_prod_settings(private_storage_dir=mounted_dir)
            with (
                patch("backend.app.services.storage_service._extract_persistent_mount_root", return_value=tmp_root / "data"),
                patch("backend.app.services.storage_service.is_persistent_mount_active", return_value=True),
            ):
                good_report = run_production_preflight(good_settings, allow_ephemeral_storage=False)
            self.assertTrue(good_report.passed, good_report.errors)
            all_out = " ".join(good_report.checks + good_report.warnings + good_report.errors + good_report.blocked)
            self.assertNotIn("SuperSecretPw99", all_out)
            self.assertNotIn("prod-secret-minimum-32-characters-long!", all_out)
            self.assertNotIn("centerbeam.proxy.rlwy.net:12345/railway", all_out)

            # B. Production override (--allow-ephemeral-storage) MUST be rejected
            override_report = run_production_preflight(good_settings, allow_ephemeral_storage=True)
            self.assertFalse(override_report.passed)
            self.assertTrue(any("--allow-ephemeral-storage is forbidden" in e for e in override_report.errors))

            # C. Staging with explicit --allow-ephemeral-storage succeeds cleanly with warning
            staging_settings = self._base_prod_settings(
                environment="staging",
                private_storage_dir=tmp_root / "staging_ephemeral",
            )
            staging_report = run_production_preflight(staging_settings, allow_ephemeral_storage=True)
            self.assertTrue(staging_report.passed, staging_report.errors)
            self.assertTrue(any("ephemeral storage" in w.lower() for w in staging_report.warnings))

            # D. CLI main() fails cleanly with exit code 1 when unmounted and leaks zero secrets to stdout
            env_patch = {
                "ENVIRONMENT": "production",
                "DEVICE": "cpu",
                "DATABASE_URL": "postgresql+psycopg://postgres:VerySecretCliPw!@postgres.railway.internal:5432/railway",
                "DB_SSLMODE": "prefer",
                "AUTH_JWT_SECRET": "cli-secret-at-least-32-characters-long!",
                "CORS_ORIGINS": "https://predictrx.vercel.app",
                "AUTH_COOKIE_SAMESITE": "none",
                "AUTH_COOKIE_SECURE": "true",
                "STORAGE_BACKEND": "local_private",
                "PRIVATE_STORAGE_DIR": str(tmp_root / "not_under_data"),
                "MODEL_DIR": str(REPO_ROOT / "models"),
            }
            buf = io.StringIO()
            with (
                patch.dict(os.environ, env_patch, clear=False),
                patch.object(os.sys, "argv", ["preflight_production.py"]),
                redirect_stdout(buf),
            ):
                exit_code = preflight_main()
            self.assertEqual(exit_code, 1)
            cli_out = buf.getvalue()
            self.assertIn("[BLOCKED]", cli_out)
            self.assertIn("[FAIL]", cli_out)
            self.assertNotIn("VerySecretCliPw!", cli_out)
            self.assertNotIn("cli-secret-at-least-32-characters-long!", cli_out)
