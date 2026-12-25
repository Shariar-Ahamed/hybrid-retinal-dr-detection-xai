"""Tests for AnalysisOrchestrator and POST /api/v1/analysis unified endpoint."""

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings, get_settings  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.app.services.clinical_rag_service import ClinicalRAGService  # noqa: E402
from backend.app.services.gradcam_service import GradCAMError  # noqa: E402
from backend.app.services.model_service import ModelService  # noqa: E402
from backend.app.services.visual_embedding_service import VisualEmbeddingService  # noqa: E402
from backend.app.services.visual_index_service import VisualIndexService  # noqa: E402
from backend.tests.test_clinical_rag_retrieval import _DeterministicConceptEmbedder  # noqa: E402
from backend.tests.test_clinical_rag_service_and_api import _build_conflict_corpus  # noqa: E402
from backend.tests.test_visual_embedding_service import _make_retinal_image  # noqa: E402


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _build_temp_visual_index(tmpdir: Path, model_dir: Path) -> Path:
    src_dir = tmpdir / "vref"
    idx_dir = tmpdir / "vidx"
    src_dir.mkdir(parents=True, exist_ok=True)
    meta = []
    for idx, grade in enumerate((0, 2, 3)):
        im = _make_retinal_image(seed=100 + idx)
        fname = f"ref_{idx}.png"
        im.save(src_dir / fname)
        meta.append(
            {
                "case_id": f"REF-{idx:03d}",
                "dataset_id": "unit_ref",
                "image_id": f"ref_{idx}",
                "split": "train",
                "icdr_grade": grade,
                "dataset_label": f"grade_{grade}",
                "relative_path": fname,
            }
        )
    (src_dir / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")

    ms = ModelService(model_dir=model_dir, device_preference="cpu")
    emb = VisualEmbeddingService(model_service=ms, embedding_layer="cbam_pooled")
    idx_svc = VisualIndexService(index_dir=idx_dir, embedding_service=emb)
    idx_svc.build_index(src_dir, split_filter="train", dataset_id="unit_ref", dataset_name="Unit Reference")
    return idx_dir


class TestUnifiedAnalysisAPI(unittest.TestCase):
    """Comprehensive tests for unified /api/v1/analysis orchestration."""

    def test_successful_workflow_with_and_without_clinical_question(self):
        ckpt = get_settings().model_dir / "best_dr_model_efficientnet_b0.pth"
        if not ckpt.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not found in models/.")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            vidx_dir = _build_temp_visual_index(tmp_path, get_settings().model_dir)
            app = create_app(
                custom_settings=Settings(
                    visual_index_dir=vidx_dir,
                    rag_auto_initialize_on_startup=False,
                    visual_auto_load_index_on_startup=False,
                )
            )
            docs, chunks = _build_conflict_corpus()
            crag = ClinicalRAGService(
                guidelines_dir=tmp_path,
                embedding_provider=_DeterministicConceptEmbedder(),
            )
            crag.load_precomputed(chunks=chunks, documents=docs)
            app.state.clinical_rag_service = crag

            client = TestClient(app)
            img_bytes = _to_png_bytes(_make_retinal_image(seed=7, width=280, height=240))

            # 1. Without clinical_question -> Clinical RAG must be 'skipped'
            resp_no_q = client.post(
                "/api/v1/analysis",
                files={"file": ("fundus.png", img_bytes, "image/png")},
                data={"top_k": "2"},
            )
            self.assertEqual(resp_no_q.status_code, 200)
            body1 = resp_no_q.json()
            self.assertEqual(body1["status"], "completed")
            self.assertTrue(body1["metadata"]["shared_preprocessing_reused"])
            self.assertEqual(body1["analysis"]["prediction"]["status"], "completed")
            self.assertEqual(len(body1["analysis"]["prediction"]["probabilities"]), 5)
            self.assertEqual(body1["analysis"]["explainability"]["status"], "completed")
            self.assertIsNotNone(body1["analysis"]["explainability"]["gradcam"]["heatmap_data_url"])
            self.assertEqual(body1["analysis"]["visual_retrieval"]["status"], "completed")
            self.assertEqual(body1["analysis"]["visual_retrieval"]["returned_count"], 2)
            self.assertEqual(body1["analysis"]["clinical_evidence"]["status"], "skipped")
            self.assertEqual(body1["analysis"]["clinical_evidence"]["citations"], [])

            # 2. With clinical_question -> Clinical RAG completes with verified citations
            resp_with_q = client.post(
                "/api/v1/analysis",
                files={"file": ("fundus.png", img_bytes, "image/png")},
                data={
                    "top_k": "2",
                    "clinical_question": "What is the 4-2-1 rule for severe NPDR?",
                },
            )
            self.assertEqual(resp_with_q.status_code, 200)
            body2 = resp_with_q.json()
            self.assertEqual(body2["status"], "completed")
            clin = body2["analysis"]["clinical_evidence"]
            self.assertEqual(clin["status"], "completed")
            self.assertTrue(clin["evidence_sufficient"])
            self.assertGreaterEqual(len(clin["citations"]), 1)
            self.assertEqual(clin["citations"][0]["chunk_id"], "ico-test__txt_0002")

            # Integrity: zero local paths or raw embedding vectors in serialized JSON
            serialized = json.dumps(body2)
            self.assertNotIn(str(tmp_path), serialized)
            self.assertNotIn(str(REPO_ROOT), serialized)
            self.assertNotIn("embedding_256d", serialized)

    def test_partial_failures_preserve_valid_prediction(self):
        ckpt = get_settings().model_dir / "best_dr_model_efficientnet_b0.pth"
        if not ckpt.exists():
            self.skipTest("Trained efficientnet_b0 checkpoint not found in models/.")

        img_bytes = _to_png_bytes(_make_retinal_image(seed=5))

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            missing_vidx = tmp_path / "no_visual_idx"
            empty_cdir = tmp_path / "no_clinical"
            empty_cdir.mkdir()

            # Case 1: Visual index unavailable + Clinical RAG unavailable
            app = create_app(
                custom_settings=Settings(
                    visual_index_dir=missing_vidx,
                    clinical_guidelines_dir=empty_cdir,
                    clinical_index_dir=tmp_path / "no_cidx",
                    rag_auto_initialize_on_startup=False,
                    visual_auto_load_index_on_startup=False,
                )
            )
            client = TestClient(app)
            resp = client.post(
                "/api/v1/analysis",
                files={"file": ("fundus.png", img_bytes, "image/png")},
                data={"clinical_question": "What is severe NPDR?"},
            )
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["status"], "partial")
            self.assertEqual(body["analysis"]["prediction"]["status"], "completed")
            self.assertEqual(body["analysis"]["explainability"]["status"], "completed")
            self.assertEqual(body["analysis"]["visual_retrieval"]["status"], "failed")
            self.assertEqual(body["analysis"]["clinical_evidence"]["status"], "failed")

            # Case 2: Grad-CAM fails -> prediction still completes, explainability='failed' (no fake heatmap)
            vidx_dir = _build_temp_visual_index(tmp_path, get_settings().model_dir)
            app2 = create_app(
                custom_settings=Settings(
                    visual_index_dir=vidx_dir,
                    rag_auto_initialize_on_startup=False,
                    visual_auto_load_index_on_startup=False,
                )
            )
            app2.state.gradcam_service.generate = MagicMock(
                side_effect=GradCAMError("Simulated Grad-CAM failure")
            )
            client2 = TestClient(app2)
            resp2 = client2.post(
                "/api/v1/analysis",
                files={"file": ("fundus.png", img_bytes, "image/png")},
            )
            self.assertEqual(resp2.status_code, 200)
            body2 = resp2.json()
            self.assertEqual(body2["status"], "partial")
            self.assertEqual(body2["analysis"]["prediction"]["status"], "completed")
            self.assertEqual(body2["analysis"]["explainability"]["status"], "failed")
            self.assertIsNone(body2["analysis"]["explainability"]["gradcam"])
            self.assertEqual(body2["analysis"]["visual_retrieval"]["status"], "completed")

    def test_input_validation_and_safety_gates(self):
        app = create_app(
            custom_settings=Settings(
                max_upload_size_mb=1,
                rag_auto_initialize_on_startup=False,
                visual_auto_load_index_on_startup=False,
            )
        )
        client = TestClient(app)
        valid_bytes = _to_png_bytes(_make_retinal_image())

        # Invalid file format -> 400
        bad_fmt = client.post(
            "/api/v1/analysis",
            files={"file": ("bad.txt", b"not an image", "text/plain")},
        )
        self.assertEqual(bad_fmt.status_code, 400)

        # Oversized upload -> 413
        oversized = b"\x00" * (1024 * 1024 + 64)
        big_resp = client.post(
            "/api/v1/analysis",
            files={"file": ("huge.png", oversized, "image/png")},
        )
        self.assertEqual(big_resp.status_code, 413)

        # Invalid top_k -> 422
        bad_topk = client.post(
            "/api/v1/analysis",
            files={"file": ("fundus.png", valid_bytes, "image/png")},
            data={"top_k": "0"},
        )
        self.assertEqual(bad_topk.status_code, 422)

        # Invalid icdr_grade -> 422
        bad_grade = client.post(
            "/api/v1/analysis",
            files={"file": ("fundus.png", valid_bytes, "image/png")},
            data={"icdr_grade": "7"},
        )
        self.assertEqual(bad_grade.status_code, 422)
        self.assertEqual(bad_grade.json()["detail"]["code"], "unsupported_filter")

        # Empty/whitespace clinical_question when provided -> 422
        empty_q = client.post(
            "/api/v1/analysis",
            files={"file": ("fundus.png", valid_bytes, "image/png")},
            data={"clinical_question": "   "},
        )
        self.assertEqual(empty_q.status_code, 422)
        self.assertEqual(empty_q.json()["detail"]["code"], "invalid_clinical_question")

        # OOD blue image -> 422 rejected before inference
        ood_arr = np.zeros((256, 256, 3), dtype=np.uint8)
        ood_arr[:, :128] = [20, 200, 245]
        ood_arr[:, 128:] = [10, 45, 190]
        ood_resp = client.post(
            "/api/v1/analysis",
            files={"file": ("ood.png", _to_png_bytes(Image.fromarray(ood_arr)), "image/png")},
        )
        self.assertEqual(ood_resp.status_code, 422)
        self.assertEqual(ood_resp.json()["detail"]["code"], "validation_ood")

    def test_missing_or_corrupt_checkpoint_never_emits_fake_prediction(self):
        valid_bytes = _to_png_bytes(_make_retinal_image())
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            app_missing = create_app(
                custom_settings=Settings(
                    model_dir=tmp_path,
                    rag_auto_initialize_on_startup=False,
                    visual_auto_load_index_on_startup=False,
                )
            )
            resp1 = TestClient(app_missing).post(
                "/api/v1/analysis",
                files={"file": ("fundus.png", valid_bytes, "image/png")},
            )
            self.assertEqual(resp1.status_code, 503)
            self.assertEqual(resp1.json()["detail"]["code"], "model_not_ready")
            self.assertNotIn(str(tmp_path), str(resp1.json()))

            (tmp_path / "best_dr_model_efficientnet_b0.pth").write_bytes(b"corrupt")
            app_corrupt = create_app(
                custom_settings=Settings(
                    model_dir=tmp_path,
                    rag_auto_initialize_on_startup=False,
                    visual_auto_load_index_on_startup=False,
                )
            )
            resp2 = TestClient(app_corrupt).post(
                "/api/v1/analysis",
                files={"file": ("fundus.png", valid_bytes, "image/png")},
            )
            self.assertEqual(resp2.status_code, 503)
            self.assertEqual(resp2.json()["detail"]["code"], "model_load_failed")
            self.assertNotIn(str(tmp_path), str(resp2.json()))

    def test_real_idrid_unseen_analysis_end_to_end(self):
        settings = get_settings()
        if not (settings.visual_index_dir / "visual.index").exists():
            self.skipTest("Persisted IDRiD visual index not built.")
        if not (settings.clinical_guidelines_dir / "sources_manifest.json").exists():
            self.skipTest("Clinical guideline corpus not present.")
        if not (settings.visual_reference_dir / "metadata.json").exists():
            self.skipTest("IDRiD reference metadata not found.")

        meta = json.loads((settings.visual_reference_dir / "metadata.json").read_text(encoding="utf-8"))
        sample = next(m for m in meta if m["split"] == "test")
        img_bytes = (settings.visual_reference_dir / sample["relative_path"]).read_bytes()

        app = create_app()
        client = TestClient(app)
        resp = client.post(
            "/api/v1/analysis",
            files={"file": ("idrid_test.jpg", img_bytes, "image/jpeg")},
            data={
                "top_k": "3",
                "clinical_question": "What are the defining clinical features and triage urgency for severe NPDR and PDR?",
            },
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "completed")
        self.assertEqual(body["analysis"]["prediction"]["status"], "completed")
        self.assertEqual(body["analysis"]["explainability"]["status"], "completed")
        self.assertEqual(body["analysis"]["visual_retrieval"]["status"], "completed")
        self.assertEqual(body["analysis"]["visual_retrieval"]["total_reference_cases_searched"], 408)
        self.assertEqual(body["analysis"]["visual_retrieval"]["returned_count"], 3)
        self.assertEqual(body["analysis"]["clinical_evidence"]["status"], "completed")
        self.assertGreaterEqual(len(body["analysis"]["clinical_evidence"]["citations"]), 1)

        serialized = json.dumps(body)
        self.assertNotIn(str(REPO_ROOT), serialized)
        self.assertNotIn("relative_path", serialized)


if __name__ == "__main__":
    unittest.main()
