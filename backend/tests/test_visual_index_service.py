"""Tests for VisualIndexService (ingestion, dedup, persistence, compatibility)."""

import json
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
from backend.app.services.image_validation_service import ImageValidationService  # noqa: E402
from backend.app.services.model_service import ModelService  # noqa: E402
from backend.app.services.visual_embedding_service import VisualEmbeddingService  # noqa: E402
from backend.app.services.visual_index_service import (  # noqa: E402
    IncompatibleVisualIndexError,
    VisualIndexNotReadyError,
    VisualIndexService,
)
from backend.tests.test_visual_embedding_service import _make_retinal_image  # noqa: E402


class TestVisualIndexService(unittest.TestCase):
    """Verify Visual RAG dataset ingestion, deduplication, persistence, and mismatch checks."""

    def test_empty_directory_raises_not_ready(self):
        ms = ModelService(model_dir=get_settings().model_dir, device_preference="cpu")
        emb = VisualEmbeddingService(model_service=ms)
        with tempfile.TemporaryDirectory() as tmpdir:
            src_dir = Path(tmpdir) / "empty_ds"
            idx_dir = Path(tmpdir) / "idx"
            src_dir.mkdir()
            idx_svc = VisualIndexService(index_dir=idx_dir, embedding_service=emb)
            with self.assertRaises(VisualIndexNotReadyError):
                idx_svc.build_index(src_dir)

    def test_ingestion_dedup_validation_persistence_incremental_and_mismatch(self):
        ckpt = get_settings().model_dir / "best_dr_model_efficientnet_b0.pth"
        if not ckpt.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not found in models/.")

        ms = ModelService(model_dir=get_settings().model_dir, device_preference="cpu")
        emb_1280 = VisualEmbeddingService(model_service=ms, embedding_layer="cbam_pooled")
        emb_256 = VisualEmbeddingService(model_service=ms, embedding_layer="penultimate_256d")

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            src_dir = root / "ref_ds"
            idx_dir = root / "visual_index"
            src_dir.mkdir()

            img1 = _make_retinal_image(seed=1)
            img2 = _make_retinal_image(seed=2)
            dark_bad = Image.fromarray(np.full((256, 256, 3), 5, dtype=np.uint8), mode="RGB")

            img1.save(src_dir / "case_1.png")
            img1.save(src_dir / "case_1_dup.png")  # Exact pixel/byte duplicate
            img2.save(src_dir / "case_2.png")
            dark_bad.save(src_dir / "bad_dark.png")

            meta = [
                {
                    "case_id": "REF-001",
                    "dataset_id": "unit_ds",
                    "image_id": "img_1",
                    "split": "train",
                    "icdr_grade": 1,
                    "dataset_label": "mild",
                    "relative_path": "case_1.png",
                },
                {
                    "case_id": "REF-001-DUP",
                    "dataset_id": "unit_ds",
                    "image_id": "img_1_dup",
                    "split": "train",
                    "icdr_grade": 1,
                    "dataset_label": "mild",
                    "relative_path": "case_1_dup.png",
                },
                {
                    "case_id": "REF-002",
                    "dataset_id": "unit_ds",
                    "image_id": "img_2",
                    "split": "train",
                    "icdr_grade": 3,
                    "dataset_label": "severe",
                    "relative_path": "case_2.png",
                },
                {
                    "case_id": "REF-BAD",
                    "dataset_id": "unit_ds",
                    "image_id": "img_bad",
                    "split": "train",
                    "icdr_grade": 0,
                    "dataset_label": "no_dr",
                    "relative_path": "bad_dark.png",
                },
            ]
            (src_dir / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")

            idx_svc = VisualIndexService(
                index_dir=idx_dir,
                embedding_service=emb_1280,
                validation_service=ImageValidationService(),
            )
            report = idx_svc.build_index(
                source_dir=src_dir,
                split_filter="train",
                dataset_id="unit_ds",
                dataset_name="Unit Test Retinal Dataset",
            )
            self.assertEqual(report.total_indexed, 2)
            self.assertEqual(report.duplicates_skipped, 1)
            self.assertEqual(report.invalid_skipped, 1)
            self.assertEqual(report.dimension, 1280)

            # Verify records.json omits vectors & local disk paths
            saved_records = json.loads((idx_dir / "records.json").read_text(encoding="utf-8"))
            self.assertEqual(len(saved_records), 2)
            self.assertNotIn("relative_path", saved_records[0])

            # Reload from disk into a fresh VisualIndexService instance
            reloaded = VisualIndexService(index_dir=idx_dir, embedding_service=emb_1280)
            self.assertTrue(reloaded.load_index(check_model_compatibility=True, raise_on_error=True))
            self.assertEqual(reloaded.loaded_index.faiss_index.ntotal, 2)

            # Incremental add 1 new unique image
            img3 = _make_retinal_image(seed=11)
            img3.save(src_dir / "case_3.png")
            meta.append(
                {
                    "case_id": "REF-003",
                    "dataset_id": "unit_ds",
                    "image_id": "img_3",
                    "split": "train",
                    "icdr_grade": 4,
                    "dataset_label": "pdr",
                    "relative_path": "case_3.png",
                }
            )
            (src_dir / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
            inc_report = reloaded.build_index(
                source_dir=src_dir,
                split_filter="train",
                incremental=True,
            )
            self.assertEqual(inc_report.newly_added, 1)
            self.assertEqual(inc_report.total_indexed, 3)

            # Incompatible model layer/dimension fingerprint must fail cleanly
            mismatched = VisualIndexService(index_dir=idx_dir, embedding_service=emb_256)
            with self.assertRaises(IncompatibleVisualIndexError):
                mismatched.load_index(check_model_compatibility=True, raise_on_error=True)


if __name__ == "__main__":
    unittest.main()
