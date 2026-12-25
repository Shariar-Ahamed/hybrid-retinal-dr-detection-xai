"""Tests for FastAPI application initialization and GET /api/v1/health."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings  # noqa: E402
from backend.app.main import create_app  # noqa: E402


class TestHealthEndpoint(unittest.TestCase):
    """Verify FastAPI startup and health-check behavior across checkpoint states."""

    def test_root_and_health_when_checkpoint_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            settings = Settings(
                model_dir=Path(tmpdir),
                default_model_variant="efficientnet_b0",
                device="cpu",
                auto_load_model_on_startup=True,
                environment="test",
            )
            test_app = create_app(custom_settings=settings)
            with TestClient(test_app) as client:
                root_resp = client.get("/")
                self.assertEqual(root_resp.status_code, 200)
                root_data = root_resp.json()
                self.assertEqual(root_data["app_name"], settings.app_name)
                self.assertEqual(root_data["health_url"], "/api/v1/health")

                resp = client.get("/api/v1/health")
                self.assertEqual(resp.status_code, 200)
                data = resp.json()
                self.assertEqual(data["status"], "degraded")
                self.assertFalse(data["model"]["ready"])
                self.assertEqual(data["model"]["status"], "missing_checkpoint")
                self.assertFalse(data["model"]["checkpoint_exists"])
                self.assertEqual(data["device"]["resolved"], "cpu")

    def test_health_when_autoload_disabled(self):
        settings = Settings(
            model_dir=REPO_ROOT / "models",
            default_model_variant="efficientnet_b0",
            device="cpu",
            auto_load_model_on_startup=False,
            environment="test",
        )
        test_app = create_app(custom_settings=settings)
        with TestClient(test_app) as client:
            resp = client.get("/api/v1/health")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["status"], "degraded")
            self.assertFalse(data["model"]["ready"])
            self.assertEqual(data["model"]["status"], "uninitialized")

    def test_health_ready_with_existing_checkpoint(self):
        ckpt = REPO_ROOT / "models" / "best_dr_model_efficientnet_b0.pth"
        if not ckpt.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not available locally.")

        settings = Settings(
            model_dir=REPO_ROOT / "models",
            default_model_variant="efficientnet_b0",
            device="cpu",
            auto_load_model_on_startup=True,
            environment="test",
        )
        test_app = create_app(custom_settings=settings)
        with TestClient(test_app) as client:
            resp = client.get("/api/v1/health")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["status"], "ok")
            self.assertTrue(data["model"]["ready"])
            self.assertEqual(data["model"]["status"], "ready")
            self.assertTrue(data["model"]["checkpoint_exists"])
            self.assertIsNone(data["model"]["error"])

    def test_huggingface_space_safeguard_forces_cpu_when_auto(self):
        prior_space = os.environ.get("SPACE_ID")
        try:
            os.environ["SPACE_ID"] = "shariar-ahamed/retinarag-api"
            hf_settings = Settings(device="auto", environment="production", auth_jwt_secret="x" * 32)
            self.assertEqual(hf_settings.device, "cpu")
        finally:
            if prior_space is None:
                os.environ.pop("SPACE_ID", None)
            else:
                os.environ["SPACE_ID"] = prior_space


if __name__ == "__main__":
    unittest.main()
