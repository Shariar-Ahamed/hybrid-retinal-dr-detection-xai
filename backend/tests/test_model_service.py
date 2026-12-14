"""Tests for ModelService safety guarantees, checkpoint loading, and inference."""

from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image
import torch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings  # noqa: E402
from backend.app.services.model_service import (  # noqa: E402
    ModelLoadError,
    ModelNotReadyError,
    ModelService,
    SUPPORTED_VARIANTS,
    UnsupportedModelVariantError,
)


class TestModelService(unittest.TestCase):
    """Verify ModelService loading, safety blocks, caching, and CPU inference."""

    def setUp(self):
        self.sample_image = Image.new("RGB", (256, 256), color=(180, 95, 45))

    def test_configuration_and_unsupported_variant(self):
        settings = Settings(environment="test")
        self.assertIn(settings.default_model_variant, SUPPORTED_VARIANTS)

        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(UnsupportedModelVariantError):
                ModelService(model_dir=Path(tmpdir), default_variant="unknown_net")

            service = ModelService(model_dir=Path(tmpdir), device_preference="cpu")
            self.assertEqual(str(service.device), "cpu")
            with self.assertRaises(UnsupportedModelVariantError):
                service.load_model("vgg16")

    def test_missing_checkpoint_never_falls_back_to_predictions(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            service = ModelService(
                model_dir=Path(tmpdir),
                default_variant="efficientnet_b0",
                device_preference="cpu",
            )
            loaded = service.load_model("efficientnet_b0", raise_on_error=False)
            self.assertFalse(loaded)
            self.assertFalse(service.is_ready("efficientnet_b0"))
            status = service.get_status("efficientnet_b0")
            self.assertEqual(status.status, "missing_checkpoint")
            self.assertFalse(status.ready)

            with self.assertRaises(ModelNotReadyError):
                service.predict(self.sample_image, variant="efficientnet_b0")

    def test_corrupted_checkpoint_is_rejected_safely(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            ckpt_path = Path(tmpdir) / "best_dr_model_efficientnet_b0.pth"
            ckpt_path.write_bytes(b"corrupted-not-a-pytorch-checkpoint")

            service = ModelService(
                model_dir=Path(tmpdir),
                default_variant="efficientnet_b0",
                device_preference="cpu",
            )
            loaded = service.load_model("efficientnet_b0", raise_on_error=False)
            self.assertFalse(loaded)
            self.assertFalse(service.is_ready("efficientnet_b0"))
            status = service.get_status("efficientnet_b0")
            self.assertEqual(status.status, "load_error")
            self.assertIsNotNone(status.error)

            with self.assertRaises(ModelLoadError):
                service.load_model("efficientnet_b0", raise_on_error=True)

            with self.assertRaises(ModelLoadError):
                service.predict(self.sample_image, variant="efficientnet_b0", auto_load=True)

            with self.assertRaises(ModelNotReadyError):
                service.predict(self.sample_image, variant="efficientnet_b0", auto_load=False)

    def test_mismatched_state_dict_is_rejected_safely(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            ckpt_path = Path(tmpdir) / "best_dr_model_efficientnet_b0.pth"
            torch.save({"invalid_layer.weight": torch.zeros(2, 2)}, ckpt_path)

            service = ModelService(
                model_dir=Path(tmpdir),
                default_variant="efficientnet_b0",
                device_preference="cpu",
            )
            with self.assertRaises(ModelLoadError):
                service.load_model("efficientnet_b0", raise_on_error=True)
            self.assertFalse(service.is_ready("efficientnet_b0"))

    def test_valid_checkpoints_load_cache_and_infer_on_cpu(self):
        models_dir = REPO_ROOT / "models"
        available = [
            variant
            for variant in SUPPORTED_VARIANTS
            if (models_dir / f"best_dr_model_{variant}.pth").exists()
        ]
        if not available:
            self.skipTest("No trained .pth checkpoints found in models/.")

        service = ModelService(
            model_dir=models_dir,
            default_variant=available[0],
            device_preference="cpu",
        )

        for variant in available:
            self.assertTrue(service.load_model(variant, raise_on_error=True))
            self.assertTrue(service.is_ready(variant))
            model_ref = service._models[variant]
            self.assertFalse(model_ref.training)

            # Second load reuses cached instance
            self.assertTrue(service.load_model(variant, raise_on_error=True))
            self.assertIs(service._models[variant], model_ref)

            result = service.predict(self.sample_image, variant=variant)
            self.assertEqual(result.variant, variant)
            self.assertIn(result.grade, (0, 1, 2, 3, 4))
            self.assertGreater(result.confidence, 0.0)
            self.assertLessEqual(result.confidence, 100.0)
            self.assertEqual(len(result.probabilities), 5)
            self.assertAlmostEqual(sum(result.probabilities.values()), 100.0, delta=0.1)
            self.assertEqual(len(result.embedding_256d), 256)
            self.assertEqual(result.device, "cpu")


if __name__ == "__main__":
    unittest.main()
