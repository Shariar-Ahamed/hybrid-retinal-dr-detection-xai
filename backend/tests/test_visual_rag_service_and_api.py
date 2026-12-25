"""Tests for VisualRAGService and POST /api/v1/visual-rag/search."""

import io
import json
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
from backend.app.services.model_service import ModelService  # noqa: E402
from backend.app.services.visual_embedding_service import VisualEmbeddingService  # noqa: E402
from backend.app.services.visual_index_service import (  # noqa: E402
    IncompatibleVisualIndexError,
    VisualIndexService,
)
from backend.app.services.visual_rag_service import VisualRAGService  # noqa: E402
from backend.tests.test_visual_embedding_service import _make_retinal_image  # noqa: E402


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestVisualRAGService(unittest.TestCase):
    """Unit tests for VisualRAGService ranking, filtering, self-exclusion, and errors."""

    def test_nearest_neighbor_ordering_filter_and_self_exclusion(self):
        ckpt = get_settings().model_dir / "best_dr_model_efficientnet_b0.pth"
        if not ckpt.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not found in models/.")

        ms = ModelService(model_dir=get_settings().model_dir, device_preference="cpu")
        emb = VisualEmbeddingService(model_service=ms, embedding_layer="cbam_pooled")

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            src_dir = root / "ds"
            idx_dir = root / "idx"
            src_dir.mkdir()

            imgs = [_make_retinal_image(seed=s) for s in (1, 2, 3, 4)]
            meta = []
            for idx, im in enumerate(imgs):
                fname = f"ref_{idx}.png"
                im.save(src_dir / fname)
                meta.append(
                    {
                        "case_id": f"CASE-{idx}",
                        "dataset_id": "unit",
                        "image_id": f"img_{idx}",
                        "split": "train",
                        "icdr_grade": idx % 5,
                        "dataset_label": f"grade_{idx % 5}",
                        "relative_path": fname,
                    }
                )
            (src_dir / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")

            idx_svc = VisualIndexService(index_dir=idx_dir, embedding_service=emb)
            idx_svc.build_index(src_dir, split_filter="train", dataset_id="unit", dataset_name="Unit DS")
            vrag = VisualRAGService(embedding_service=emb, index_service=idx_svc)

            # Querying with exact image 2 should find CASE-2 first with sim ~1.0 when not excluded
            res_self = vrag.search(imgs[2], top_k=3)
            self.assertEqual(res_self.matches[0].case_id, "CASE-2")
            self.assertAlmostEqual(res_self.matches[0].similarity_score, 1.0, places=4)
            self.assertEqual(res_self.returned_count, 3)
            self.assertEqual(
                [m.similarity_score for m in res_self.matches],
                sorted([m.similarity_score for m in res_self.matches], reverse=True),
            )

            # Excluding sha256 of CASE-2 removes self-match cleanly
            sha_case2 = idx_svc.loaded_index.records[2].sha256
            res_excl = vrag.search(imgs[2], top_k=3, exclude_sha256=sha_case2)
            self.assertNotIn("CASE-2", [m.case_id for m in res_excl.matches])

            # Filtering by icdr_grade=1 returns only grade 1 cases
            res_filtered = vrag.search(imgs[0], top_k=5, icdr_grade_filter=1)
            self.assertTrue(all(m.icdr_grade == 1 for m in res_filtered.matches))
            self.assertEqual(res_filtered.returned_count, 1)

            # Incompatible index rejected
            emb_256 = VisualEmbeddingService(model_service=ms, embedding_layer="penultimate_256d")
            vrag_bad = VisualRAGService(embedding_service=emb_256, index_service=idx_svc)
            with self.assertRaises(IncompatibleVisualIndexError):
                vrag_bad.search(imgs[0], top_k=2)


class TestVisualRAGAPI(unittest.TestCase):
    """Integration and failure-mode tests for POST /api/v1/visual-rag/search."""

    def test_api_rejects_invalid_oversized_low_quality_and_bad_params(self):
        custom = Settings(max_upload_size_mb=1, visual_auto_load_index_on_startup=False)
        app = create_app(custom_settings=custom)
        client = TestClient(app)

        txt_resp = client.post(
            "/api/v1/visual-rag/search",
            files={"file": ("notes.txt", b"not an image", "text/plain")},
        )
        self.assertEqual(txt_resp.status_code, 400)
        self.assertEqual(txt_resp.json()["detail"]["code"], "unsupported_format")

        empty_resp = client.post(
            "/api/v1/visual-rag/search",
            files={"file": ("scan.png", b"", "image/png")},
        )
        self.assertEqual(empty_resp.status_code, 400)
        self.assertEqual(empty_resp.json()["detail"]["code"], "empty_upload")

        oversized = b"\x00" * (1024 * 1024 + 64)
        big_resp = client.post(
            "/api/v1/visual-rag/search",
            files={"file": ("huge.png", oversized, "image/png")},
        )
        self.assertEqual(big_resp.status_code, 413)
        self.assertEqual(big_resp.json()["detail"]["code"], "payload_too_large")

        dark_img = Image.fromarray(np.full((256, 256, 3), 6, dtype=np.uint8), mode="RGB")
        dark_resp = client.post(
            "/api/v1/visual-rag/search",
            files={"file": ("dark.png", _to_png_bytes(dark_img), "image/png")},
        )
        self.assertEqual(dark_resp.status_code, 422)
        self.assertEqual(dark_resp.json()["detail"]["code"], "validation_low_quality")

        valid_bytes = _to_png_bytes(_make_retinal_image())
        bad_filter = client.post(
            "/api/v1/visual-rag/search",
            files={"file": ("fundus.png", valid_bytes, "image/png")},
            data={"icdr_grade": "9"},
        )
        self.assertEqual(bad_filter.status_code, 422)
        self.assertEqual(bad_filter.json()["detail"]["code"], "unsupported_filter")

        bad_topk = client.post(
            "/api/v1/visual-rag/search",
            files={"file": ("fundus.png", valid_bytes, "image/png")},
            data={"top_k": "100"},
        )
        self.assertEqual(bad_topk.status_code, 422)
        self.assertEqual(bad_topk.json()["detail"]["code"], "invalid_parameters")

    def test_api_returns_503_when_index_or_model_missing(self):
        valid_bytes = _to_png_bytes(_make_retinal_image())
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            no_idx_app = create_app(
                custom_settings=Settings(
                    visual_index_dir=tmp_path / "missing_idx",
                    visual_auto_load_index_on_startup=False,
                )
            )
            client1 = TestClient(no_idx_app)
            resp1 = client1.post(
                "/api/v1/visual-rag/search",
                files={"file": ("fundus.png", valid_bytes, "image/png")},
            )
            self.assertEqual(resp1.status_code, 503)
            self.assertEqual(resp1.json()["detail"]["code"], "visual_index_unavailable")
            self.assertNotIn(str(tmp_path), str(resp1.json()))

            # Missing checkpoint dir with existing compatible-looking or missing model check
            no_model_app = create_app(
                custom_settings=Settings(
                    model_dir=tmp_path / "missing_models",
                    visual_auto_load_index_on_startup=False,
                )
            )
            client2 = TestClient(no_model_app)
            resp2 = client2.post(
                "/api/v1/visual-rag/search",
                files={"file": ("fundus.png", valid_bytes, "image/png")},
            )
            self.assertEqual(resp2.status_code, 503)
            self.assertNotIn(str(tmp_path), str(resp2.json()))

    def test_real_idrid_visual_rag_search_if_indexed(self):
        settings = get_settings()
        if not (settings.visual_index_dir / "visual.index").exists():
            self.skipTest("Persisted IDRiD FAISS index not built yet.")

        idrid_meta_path = settings.visual_reference_dir / "metadata.json"
        if not idrid_meta_path.exists():
            self.skipTest("IDRiD reference metadata not found.")

        meta = json.loads(idrid_meta_path.read_text(encoding="utf-8"))
        test_entries = [m for m in meta if m["split"] == "test"]
        self.assertTrue(test_entries)
        sample_img_path = settings.visual_reference_dir / test_entries[0]["relative_path"]
        img_bytes = sample_img_path.read_bytes()

        app = create_app()
        client = TestClient(app)
        resp = client.post(
            "/api/v1/visual-rag/search",
            files={"file": ("idrid_test.jpg", img_bytes, "image/jpeg")},
            data={"top_k": "5"},
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["query_id"].startswith("vrag_"))
        self.assertEqual(body["embedding_dimension"], 1280)
        self.assertEqual(body["distance_metric"], "cosine_similarity")
        self.assertEqual(body["total_reference_cases_searched"], 408)
        self.assertEqual(body["returned_count"], 5)
        self.assertEqual(len(body["clinical_restrictions"]), 3)

        # Ensure zero local filesystem paths leak in response
        serialized = json.dumps(body)
        self.assertNotIn(str(REPO_ROOT), serialized)
        self.assertNotIn("relative_path", serialized)

        # Filtered search on grade 3
        filt_resp = client.post(
            "/api/v1/visual-rag/search",
            files={"file": ("idrid_test.jpg", img_bytes, "image/jpeg")},
            data={"top_k": "3", "icdr_grade": "3"},
        )
        self.assertEqual(filt_resp.status_code, 200)
        filt_body = filt_resp.json()
        self.assertEqual(filt_body["returned_count"], 3)
        self.assertTrue(all(item["icdr_grade"] == 3 for item in filt_body["results"]))


if __name__ == "__main__":
    unittest.main()
