"""Tests for POST /api/v1/predict endpoint."""

import base64
import io
from pathlib import Path
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings, get_settings  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from src.preprocess import DR_CLASS_NAMES  # noqa: E402


def _make_valid_retinal_image(width: int = 280, height: int = 240) -> Image.Image:
    """Create a synthetic warm red/orange retinal image passing OOD and sharpness gates."""
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    yy, xx = np.ogrid[:height, :width]
    cx, cy = width // 2, height // 2
    radius = int(min(width, height) * 0.42)
    mask = (xx - cx) ** 2 + (yy - cy) ** 2 <= radius ** 2

    arr[mask, 0] = 190
    arr[mask, 1] = 95
    arr[mask, 2] = 45

    for offset in range(36, height - 36, 14):
        arr[offset, 50:width - 50] = [120, 40, 25]

    disc = (xx - int(width * 0.35)) ** 2 + (yy - int(height * 0.45)) ** 2 <= 16 ** 2
    arr[disc] = [245, 200, 110]
    return Image.fromarray(arr, mode="RGB")


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestPredictAPI(unittest.TestCase):
    """Integration and failure-mode tests for POST /api/v1/predict."""

    def test_valid_upload_returns_five_class_prediction_and_gradcam(self):
        ckpt_path = get_settings().model_dir / "best_dr_model_efficientnet_b0.pth"
        if not ckpt_path.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not found in models/.")

        app = create_app()
        client = TestClient(app)

        img = _make_valid_retinal_image(width=280, height=240)
        resp = client.post(
            "/api/v1/predict",
            files={"file": ("fundus.png", _to_png_bytes(img), "image/png")},
            data={"model_variant": "efficientnet_b0", "overlay_opacity": "0.55"},
        )

        self.assertEqual(resp.status_code, 200)
        body = resp.json()

        self.assertTrue(body["analysis_id"].startswith("anl_"))
        self.assertEqual(body["status"], "completed")
        self.assertIn(body["predicted_grade"], [0, 1, 2, 3, 4])
        self.assertEqual(body["predicted_label"], DR_CLASS_NAMES[body["predicted_grade"]])
        self.assertGreaterEqual(body["confidence"], 0.0)
        self.assertLessEqual(body["confidence"], 1.0)

        probs = body["probabilities"]
        self.assertEqual(len(probs), 5)
        self.assertEqual([p["grade"] for p in probs], [0, 1, 2, 3, 4])
        self.assertAlmostEqual(sum(p["probability"] for p in probs), 1.0, places=4)
        self.assertAlmostEqual(sum(p["percentage"] for p in probs), 100.0, delta=0.2)

        self.assertTrue(body["validation"]["is_valid"])
        self.assertEqual(body["validation"]["category"], "valid")
        self.assertEqual(body["image_dimensions"], {"width": 280, "height": 240})

        gradcam = body["gradcam"]
        self.assertIsNotNone(gradcam)
        self.assertEqual(gradcam["heatmap_dimensions"], {"width": 280, "height": 240})
        self.assertEqual(gradcam["overlay_opacity"], 0.55)
        self.assertEqual(gradcam["activation_shape"], [1280, 7, 7])
        for key in ("heatmap_data_url", "overlay_data_url"):
            data_url = gradcam[key]
            self.assertTrue(data_url.startswith("data:image/png;base64,"))
            decoded = Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1])))
            self.assertEqual(decoded.size, (280, 240))

        # Ensure server filesystem paths are not exposed
        serialized = str(body)
        self.assertNotIn("best_dr_model_", serialized)
        self.assertNotIn(str(REPO_ROOT), serialized)

    def test_valid_upload_without_gradcam_and_target_class_override(self):
        ckpt_path = get_settings().model_dir / "best_dr_model_efficientnet_b0.pth"
        if not ckpt_path.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not found in models/.")

        app = create_app()
        client = TestClient(app)
        img_bytes = _to_png_bytes(_make_valid_retinal_image(256, 256))

        no_cam_resp = client.post(
            "/api/v1/predict",
            files={"file": ("fundus.png", img_bytes, "image/png")},
            data={"include_gradcam": "false"},
        )
        self.assertEqual(no_cam_resp.status_code, 200)
        self.assertIsNone(no_cam_resp.json()["gradcam"])

        cam_target_resp = client.post(
            "/api/v1/predict",
            files={"file": ("fundus.png", img_bytes, "image/png")},
            data={"include_gradcam": "true", "target_class": "4"},
        )
        self.assertEqual(cam_target_resp.status_code, 200)
        cam_json = cam_target_resp.json()["gradcam"]
        self.assertEqual(cam_json["target_class"], 4)
        self.assertEqual(cam_json["target_class_label"], DR_CLASS_NAMES[4])

    def test_rejects_invalid_format_empty_and_corrupted_images(self):
        app = create_app()
        client = TestClient(app)

        txt_resp = client.post(
            "/api/v1/predict",
            files={"file": ("notes.txt", b"not an image", "text/plain")},
        )
        self.assertEqual(txt_resp.status_code, 400)
        self.assertEqual(txt_resp.json()["detail"]["code"], "unsupported_format")

        empty_resp = client.post(
            "/api/v1/predict",
            files={"file": ("fundus.png", b"", "image/png")},
        )
        self.assertEqual(empty_resp.status_code, 400)
        self.assertEqual(empty_resp.json()["detail"]["code"], "empty_upload")

        valid_bytes = _to_png_bytes(_make_valid_retinal_image())
        corrupt_resp = client.post(
            "/api/v1/predict",
            files={"file": ("fundus.png", valid_bytes[:24], "image/png")},
        )
        self.assertEqual(corrupt_resp.status_code, 400)
        self.assertEqual(corrupt_resp.json()["detail"]["code"], "invalid_image")

    def test_rejects_oversized_upload_with_413(self):
        custom = Settings(max_upload_size_mb=1)
        app = create_app(custom_settings=custom)
        client = TestClient(app)

        oversized = b"\x00" * (1024 * 1024 + 128)
        resp = client.post(
            "/api/v1/predict",
            files={"file": ("huge.png", oversized, "image/png")},
        )
        self.assertEqual(resp.status_code, 413)
        self.assertEqual(resp.json()["detail"]["code"], "payload_too_large")

    def test_rejects_low_quality_and_ood_images_with_422(self):
        app = create_app()
        client = TestClient(app)

        # Dark uniform image -> low quality
        dark_img = Image.fromarray(np.full((256, 256, 3), 8, dtype=np.uint8), mode="RGB")
        dark_resp = client.post(
            "/api/v1/predict",
            files={"file": ("dark.png", _to_png_bytes(dark_img), "image/png")},
        )
        self.assertEqual(dark_resp.status_code, 422)
        self.assertEqual(dark_resp.json()["detail"]["code"], "validation_low_quality")
        self.assertFalse(dark_resp.json()["detail"]["validation"]["is_valid"])

        # Blue/cyan non-fundus image with high contrast -> OOD
        ood_arr = np.zeros((256, 256, 3), dtype=np.uint8)
        ood_arr[:, :128] = [20, 200, 245]
        ood_arr[:, 128:] = [10, 45, 190]
        ood_arr[::8, :] = [40, 230, 255]
        ood_img = Image.fromarray(ood_arr, mode="RGB")
        ood_resp = client.post(
            "/api/v1/predict",
            files={"file": ("blue_scene.png", _to_png_bytes(ood_img), "image/png")},
        )
        self.assertEqual(ood_resp.status_code, 422)
        self.assertEqual(ood_resp.json()["detail"]["code"], "validation_ood")
        self.assertFalse(ood_resp.json()["detail"]["validation"]["is_valid"])

        # Tiny 16x16 image -> rejected (either OOD/quality or min dimension)
        tiny_img = _make_valid_retinal_image(width=16, height=16)
        tiny_resp = client.post(
            "/api/v1/predict",
            files={"file": ("tiny.png", _to_png_bytes(tiny_img), "image/png")},
        )
        self.assertEqual(tiny_resp.status_code, 422)

    def test_rejects_invalid_parameters_and_unknown_variant(self):
        app = create_app()
        client = TestClient(app)
        valid_bytes = _to_png_bytes(_make_valid_retinal_image())

        bad_opacity = client.post(
            "/api/v1/predict",
            files={"file": ("fundus.png", valid_bytes, "image/png")},
            data={"overlay_opacity": "1.8"},
        )
        self.assertEqual(bad_opacity.status_code, 422)
        self.assertEqual(bad_opacity.json()["detail"]["code"], "invalid_parameters")

        bad_target = client.post(
            "/api/v1/predict",
            files={"file": ("fundus.png", valid_bytes, "image/png")},
            data={"target_class": "9"},
        )
        self.assertEqual(bad_target.status_code, 422)
        self.assertEqual(bad_target.json()["detail"]["code"], "invalid_parameters")

        bad_variant = client.post(
            "/api/v1/predict",
            files={"file": ("fundus.png", valid_bytes, "image/png")},
            data={"model_variant": "vgg16"},
        )
        self.assertEqual(bad_variant.status_code, 400)
        self.assertEqual(bad_variant.json()["detail"]["code"], "unsupported_model_variant")

    def test_missing_and_corrupted_checkpoints_return_503_safely(self):
        valid_bytes = _to_png_bytes(_make_valid_retinal_image())

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            missing_app = create_app(custom_settings=Settings(model_dir=tmp_path))
            missing_client = TestClient(missing_app)

            missing_resp = missing_client.post(
                "/api/v1/predict",
                files={"file": ("fundus.png", valid_bytes, "image/png")},
            )
            self.assertEqual(missing_resp.status_code, 503)
            self.assertEqual(missing_resp.json()["detail"]["code"], "model_not_ready")
            self.assertNotIn(str(tmp_path), str(missing_resp.json()))

            # Create corrupted checkpoint file
            corrupt_ckpt = tmp_path / "best_dr_model_efficientnet_b0.pth"
            corrupt_ckpt.write_bytes(b"corrupted-checkpoint-payload")

            corrupt_app = create_app(custom_settings=Settings(model_dir=tmp_path))
            corrupt_client = TestClient(corrupt_app)
            corrupt_resp = corrupt_client.post(
                "/api/v1/predict",
                files={"file": ("fundus.png", valid_bytes, "image/png")},
            )
            self.assertEqual(corrupt_resp.status_code, 503)
            self.assertEqual(corrupt_resp.json()["detail"]["code"], "model_load_failed")
            self.assertNotIn(str(tmp_path), str(corrupt_resp.json()))


if __name__ == "__main__":
    unittest.main()
