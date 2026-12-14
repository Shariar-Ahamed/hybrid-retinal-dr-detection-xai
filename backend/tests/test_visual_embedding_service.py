"""Tests for VisualEmbeddingService."""

from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import get_settings  # noqa: E402
from backend.app.services.model_service import ModelNotReadyError, ModelService  # noqa: E402
from backend.app.services.visual_embedding_service import (  # noqa: E402
    VisualEmbeddingError,
    VisualEmbeddingService,
)


def _make_retinal_image(seed: int = 0, width: int = 256, height: int = 256) -> Image.Image:
    rng = np.random.RandomState(seed)
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    yy, xx = np.ogrid[:height, :width]
    cx, cy = width // 2, height // 2
    mask = (xx - cx) ** 2 + (yy - cy) ** 2 <= int(min(width, height) * 0.42) ** 2

    arr[mask, 0] = 188 + (seed % 15)
    arr[mask, 1] = 92 + (seed % 10)
    arr[mask, 2] = 44
    for y in range(40, height - 40, 14):
        arr[y, 55:width - 55] = [118, 42, 24]
    # Add deterministic micro-lesions
    for _ in range(8):
        lx = int(rng.randint(70, width - 70))
        ly = int(rng.randint(70, height - 70))
        arr[ly - 2 : ly + 2, lx - 2 : lx + 2] = [235, 195, 95]
    return Image.fromarray(arr, mode="RGB")


class TestVisualEmbeddingService(unittest.TestCase):
    """Verify embedding extraction, determinism, validation, and checkpoint safety."""

    def test_missing_checkpoint_raises_model_not_ready(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            ms = ModelService(model_dir=Path(tmpdir), device_preference="cpu")
            emb_svc = VisualEmbeddingService(model_service=ms, variant="efficientnet_b0")
            self.assertEqual(emb_svc.get_checkpoint_fingerprint(), "missing_checkpoint")
            with self.assertRaises(ModelNotReadyError):
                emb_svc.embed_image(_make_retinal_image(), auto_load=True)

    def test_invalid_embedding_batch_values_are_rejected(self):
        ms = ModelService(model_dir=get_settings().model_dir, device_preference="cpu")
        emb_svc = VisualEmbeddingService(model_service=ms, embedding_layer="cbam_pooled")

        with self.assertRaises(VisualEmbeddingError):
            emb_svc._validate_and_normalize_batch(np.zeros((1, 256), dtype=np.float32))

        nan_vec = np.ones((1, 1280), dtype=np.float32)
        nan_vec[0, 10] = np.nan
        with self.assertRaises(VisualEmbeddingError):
            emb_svc._validate_and_normalize_batch(nan_vec)

        inf_vec = np.ones((1, 1280), dtype=np.float32)
        inf_vec[0, 5] = np.inf
        with self.assertRaises(VisualEmbeddingError):
            emb_svc._validate_and_normalize_batch(inf_vec)

        zero_vec = np.zeros((1, 1280), dtype=np.float32)
        with self.assertRaises(VisualEmbeddingError):
            emb_svc._validate_and_normalize_batch(zero_vec)

    def test_deterministic_normalized_embeddings_and_fingerprints(self):
        ckpt = get_settings().model_dir / "best_dr_model_efficientnet_b0.pth"
        if not ckpt.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not found in models/.")

        ms = ModelService(model_dir=get_settings().model_dir, device_preference="cpu")
        img = _make_retinal_image(seed=3)

        pooled_svc = VisualEmbeddingService(model_service=ms, embedding_layer="cbam_pooled")
        r1 = pooled_svc.embed_image(img)
        r2 = pooled_svc.embed_image(img)

        self.assertEqual(r1.dimension, 1280)
        self.assertEqual(r1.vector.shape, (1280,))
        self.assertTrue(np.all(np.isfinite(r1.vector)))
        self.assertAlmostEqual(float(np.linalg.norm(r1.vector)), 1.0, places=5)
        np.testing.assert_allclose(r1.vector, r2.vector, atol=1e-6)
        self.assertEqual(r1.device, "cpu")

        # Batch mode matches single-image extraction
        batch_vecs = pooled_svc.embed_images_batch([img, _make_retinal_image(seed=7)], batch_size=2)
        self.assertEqual(batch_vecs.shape, (2, 1280))
        np.testing.assert_allclose(batch_vecs[0], r1.vector, atol=1e-5)

        # Penultimate 256-D produces different dimension and incompatible fingerprint
        pen_svc = VisualEmbeddingService(model_service=ms, embedding_layer="penultimate_256d")
        r256 = pen_svc.embed_image(img)
        self.assertEqual(r256.dimension, 256)
        self.assertNotEqual(r1.fingerprint.fingerprint_hash, r256.fingerprint.fingerprint_hash)


if __name__ == "__main__":
    unittest.main()
