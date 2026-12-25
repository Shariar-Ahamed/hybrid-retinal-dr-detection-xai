"""Tests for GradCAMService on HybridDRPredictor."""

import base64
import io
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image
import torch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import get_settings  # noqa: E402
from backend.app.services.gradcam_service import (  # noqa: E402
    TARGET_LAYER_NAME,
    GradCAMError,
    GradCAMService,
)
from backend.app.services.model_service import ModelService  # noqa: E402
from src.models.hybrid_model import HybridDRPredictor  # noqa: E402
from src.preprocess import DR_CLASS_NAMES  # noqa: E402


def _make_retinal_image(width: int = 320, height: int = 240) -> Image.Image:
    """Create a synthetic retinal-like non-square RGB image."""
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    yy, xx = np.ogrid[:height, :width]
    cx, cy = width // 2, height // 2
    radius = int(min(width, height) * 0.42)
    mask = (xx - cx) ** 2 + (yy - cy) ** 2 <= radius ** 2

    arr[mask, 0] = 192
    arr[mask, 1] = 96
    arr[mask, 2] = 44

    for y in range(40, height - 40, 16):
        arr[y, 50:width - 50] = [130, 48, 28]

    disc = (xx - int(width * 0.35)) ** 2 + (yy - int(height * 0.45)) ** 2 <= 16 ** 2
    arr[disc] = [245, 205, 115]
    return Image.fromarray(arr, mode="RGB")


def _decode_data_url_image(data_url: str) -> Image.Image:
    prefix = "data:image/png;base64,"
    assert data_url.startswith(prefix)
    raw = base64.b64decode(data_url[len(prefix):])
    return Image.open(io.BytesIO(raw))


class TestGradCAMService(unittest.TestCase):
    """Unit and real-checkpoint tests for GradCAMService."""

    def setUp(self):
        self.service = GradCAMService()
        self.model = HybridDRPredictor(
            backbone="efficientnet_b0",
            num_classes=5,
            pretrained=False,
        )
        self.model.eval()
        self.model_service = ModelService(model_dir=get_settings().model_dir)
        self.sample_image = _make_retinal_image(width=320, height=240)
        self.input_tensor = self.model_service.preprocess_for_inference(
            self.sample_image,
            use_ben_graham=True,
        )

    def test_heatmap_dimensions_normalization_and_data_urls(self):
        result = self.service.generate(
            model=self.model,
            input_tensor=self.input_tensor,
            original_image=self.sample_image,
            overlay_opacity=0.45,
        )

        # Original width=320, height=240
        self.assertEqual(result.original_width, 320)
        self.assertEqual(result.original_height, 240)
        self.assertEqual(result.normalized_heatmap.shape, (240, 320))
        self.assertEqual(result.heatmap_rgb.shape, (240, 320, 3))
        self.assertEqual(result.overlay_rgb.shape, (240, 320, 3))
        self.assertTrue(np.all(np.isfinite(result.normalized_heatmap)))
        self.assertGreaterEqual(float(result.normalized_heatmap.min()), 0.0)
        self.assertLessEqual(float(result.normalized_heatmap.max()), 1.0)
        self.assertEqual(result.target_layer, TARGET_LAYER_NAME)
        self.assertEqual(result.activation_shape, [1280, 7, 7])

        heatmap_img = _decode_data_url_image(result.heatmap_data_url)
        overlay_img = _decode_data_url_image(result.overlay_data_url)
        self.assertEqual(heatmap_img.size, (320, 240))
        self.assertEqual(overlay_img.size, (320, 240))

    def test_overlay_opacity_bounds_blend_correctly(self):
        original_np = np.asarray(self.sample_image.convert("RGB"), dtype=np.uint8)

        zero_res = self.service.generate(
            model=self.model,
            input_tensor=self.input_tensor,
            original_image=self.sample_image,
            overlay_opacity=0.0,
        )
        np.testing.assert_array_equal(zero_res.overlay_rgb, original_np)

        full_res = self.service.generate(
            model=self.model,
            input_tensor=self.input_tensor,
            original_image=self.sample_image,
            overlay_opacity=1.0,
        )
        np.testing.assert_array_equal(full_res.overlay_rgb, full_res.heatmap_rgb)

    def test_target_class_override_and_probability_consistency(self):
        result = self.service.generate(
            model=self.model,
            input_tensor=self.input_tensor,
            original_image=self.sample_image,
            target_class=3,
        )
        self.assertEqual(result.target_class, 3)
        self.assertEqual(result.target_class_label, DR_CLASS_NAMES[3])
        self.assertEqual(len(result.probabilities), 5)
        self.assertAlmostEqual(sum(result.probabilities.values()), 100.0, delta=0.05)

    def test_hook_cleanup_on_success_and_error_and_no_param_grad_mutation(self):
        self.assertEqual(len(self.model.avgpool._forward_hooks), 0)

        self.service.generate(
            model=self.model,
            input_tensor=self.input_tensor,
            original_image=self.sample_image,
        )
        self.assertEqual(len(self.model.avgpool._forward_hooks), 0)
        for param in self.model.parameters():
            self.assertIsNone(param.grad)

        # Force an error inside forward pass with incompatible spatial batch/channel tensor
        bad_tensor = torch.zeros((1, 1, 16, 16), dtype=torch.float32)
        with self.assertRaises(Exception):
            self.service.generate(
                model=self.model,
                input_tensor=bad_tensor,
                original_image=self.sample_image,
            )
        self.assertEqual(len(self.model.avgpool._forward_hooks), 0)

    def test_invalid_inputs_raise_expected_errors(self):
        with self.assertRaises(ValueError):
            self.service.generate(
                model=self.model,
                input_tensor=self.input_tensor,
                original_image=self.sample_image,
                overlay_opacity=1.5,
            )

        with self.assertRaises(ValueError):
            self.service.generate(
                model=self.model,
                input_tensor=self.input_tensor,
                original_image=self.sample_image,
                target_class=7,
            )

        with self.assertRaises(GradCAMError):
            self.service.generate(
                model="not-a-model",  # type: ignore[arg-type]
                input_tensor=self.input_tensor,
                original_image=self.sample_image,
            )

    def test_real_checkpoint_gradcam_generation_if_available(self):
        ckpt_path = get_settings().model_dir / "best_dr_model_efficientnet_b0.pth"
        if not ckpt_path.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not found in models/.")

        real_model = self.model_service.get_or_load_model("efficientnet_b0", auto_load=True)
        lock = self.model_service.get_model_lock("efficientnet_b0")
        result = self.service.generate(
            model=real_model,
            input_tensor=self.input_tensor,
            original_image=self.sample_image,
            overlay_opacity=0.45,
            model_lock=lock,
        )
        self.assertIn(result.predicted_grade, range(5))
        self.assertEqual(result.predicted_label, DR_CLASS_NAMES[result.predicted_grade])
        self.assertEqual(result.normalized_heatmap.shape, (240, 320))
        self.assertEqual(len(real_model.avgpool._forward_hooks), 0)


if __name__ == "__main__":
    unittest.main()
