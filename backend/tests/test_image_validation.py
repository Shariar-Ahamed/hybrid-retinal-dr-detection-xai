"""Tests for ImageValidationService (valid, invalid, corrupted, low-quality, OOD)."""

import io
from pathlib import Path
import sys
import unittest

import cv2
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.image_validation_service import ImageValidationService  # noqa: E402


def _make_valid_retinal_image(size: int = 256) -> Image.Image:
    """Create a synthetic warm red/orange fundus-like image with sharp vessel texture."""
    arr = np.zeros((size, size, 3), dtype=np.uint8)
    yy, xx = np.ogrid[:size, :size]
    center = size // 2
    dist2 = (xx - center) ** 2 + (yy - center) ** 2
    mask = dist2 <= (int(size * 0.42)) ** 2

    arr[mask, 0] = 190
    arr[mask, 1] = 95
    arr[mask, 2] = 45

    # Add deterministic sharp vessel-like edges so Laplacian focus variance passes >= 4.0
    for offset in range(40, size - 40, 14):
        arr[offset, 60:size - 60, 0] = 120
        arr[offset, 60:size - 60, 1] = 40
        arr[offset, 60:size - 60, 2] = 25
    # Bright optic disc region
    disc = (xx - int(size * 0.35)) ** 2 + (yy - int(size * 0.45)) ** 2 <= 18 ** 2
    arr[disc] = [245, 200, 110]
    return Image.fromarray(arr, mode="RGB")


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestImageValidationService(unittest.TestCase):
    """Verify retinal image decoding, quality checks, and OOD categorization."""

    def setUp(self):
        self.service = ImageValidationService()

    def test_valid_retinal_image_passes_from_pil_bytes_and_array(self):
        pil_img = _make_valid_retinal_image()
        res_pil = self.service.validate(pil_img)
        self.assertTrue(res_pil.is_valid)
        self.assertEqual(res_pil.category, "valid")
        self.assertEqual(res_pil.failed_checks, [])
        self.assertIn("laplacian_focus", res_pil.passed_checks)
        self.assertIn("r_b_ratio", res_pil.metrics)
        self.assertIn("min_laplacian_var", res_pil.thresholds)

        res_bytes = self.service.validate(_to_png_bytes(pil_img))
        self.assertTrue(res_bytes.is_valid)
        self.assertEqual(res_bytes.category, "valid")

        res_arr = self.service.validate(np.array(pil_img))
        self.assertTrue(res_arr.is_valid)
        self.assertEqual(res_arr.category, "valid")

    def test_invalid_and_corrupted_inputs(self):
        for bad_input in (None, b"", b"not an image", np.zeros((0, 0, 3), dtype=np.uint8)):
            res = self.service.validate(bad_input)
            self.assertFalse(res.is_valid)
            self.assertEqual(res.category, "invalid")
            self.assertIn("image_decode", res.failed_checks)

        # Truncated PNG bytes (corrupted image)
        valid_bytes = _to_png_bytes(_make_valid_retinal_image())
        corrupted = valid_bytes[:24]
        res_corrupt = self.service.validate(corrupted)
        self.assertFalse(res_corrupt.is_valid)
        self.assertEqual(res_corrupt.category, "invalid")

    def test_low_quality_flat_dark_and_blurred_images(self):
        # 1. Flat contrast
        flat = np.full((224, 224, 3), 120, dtype=np.uint8)
        res_flat = self.service.validate(flat)
        self.assertFalse(res_flat.is_valid)
        self.assertEqual(res_flat.category, "low_quality")
        self.assertEqual(res_flat.failed_checks, ["contrast_std"])

        # 2. Dark/underexposed (high std tiny spot, <15% foreground)
        dark = np.zeros((224, 224, 3), dtype=np.uint8)
        dark[100:125, 100:125] = [250, 120, 40]
        res_dark = self.service.validate(dark)
        self.assertFalse(res_dark.is_valid)
        self.assertEqual(res_dark.category, "low_quality")
        self.assertEqual(res_dark.failed_checks, ["foreground_ratio"])

        # 3. Severely blurred (heavily Gaussian-blurred retinal image: high contrast & warm spectrum, low Laplacian focus)
        valid_arr = np.array(_make_valid_retinal_image(256))
        blurred = cv2.GaussianBlur(valid_arr, (61, 61), sigmaX=25)
        res_blur = self.service.validate(blurred)
        self.assertFalse(res_blur.is_valid)
        self.assertEqual(res_blur.category, "low_quality")
        self.assertEqual(res_blur.failed_checks, ["laplacian_focus"])

    def test_ood_monochrome_and_non_fundus_color_images(self):
        # 1. Grayscale / monochrome with contrast & foreground
        yy, xx = np.mgrid[0:224, 0:224]
        gray_rgb = np.zeros((224, 224, 3), dtype=np.uint8)
        pattern = ((xx + yy) % 2 * 180 + 40).astype(np.uint8)
        gray_rgb[:, :, 0] = pattern
        gray_rgb[:, :, 1] = pattern
        gray_rgb[:, :, 2] = pattern
        res_gray = self.service.validate(gray_rgb)
        self.assertFalse(res_gray.is_valid)
        self.assertEqual(res_gray.category, "ood")
        self.assertEqual(res_gray.failed_checks, ["rgb_channel_diff"])

        # 2. Blue/cyan non-fundus RGB image with strong luminance contrast
        blue_img = np.zeros((224, 224, 3), dtype=np.uint8)
        stripe = ((xx // 16) % 2)
        blue_img[:, :, 0] = 30
        blue_img[:, :, 1] = (stripe * 140 + 50).astype(np.uint8)
        blue_img[:, :, 2] = (stripe * 160 + 70).astype(np.uint8)
        res_blue = self.service.validate(blue_img)
        self.assertFalse(res_blue.is_valid)
        self.assertEqual(res_blue.category, "ood")
        self.assertEqual(res_blue.failed_checks, ["red_blue_ratio"])


if __name__ == "__main__":
    unittest.main()
