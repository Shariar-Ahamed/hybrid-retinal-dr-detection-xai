# -*- coding: utf-8 -*-
"""API Integration Tests for FastAPI Backend (api_server.py)."""
import io
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api_server import app


def _make_png_bytes(rgb_tuple, size=(224, 224), patterned=True) -> bytes:
    import cv2

    arr = np.zeros((size[0], size[1], 3), dtype=np.uint8)
    if not patterned:
        arr[:, :] = rgb_tuple
    else:
        # Synthetic fundus disc surrounded by dark camera margins, optic disc, and vascular arcades
        yy, xx = np.ogrid[:size[0], :size[1]]
        dist_sq = (yy - size[0] // 2) ** 2 + (xx - size[1] // 2) ** 2
        disc_mask = dist_sq < (int(size[0] * 0.44)) ** 2
        arr[disc_mask] = rgb_tuple
        cv2.circle(arr, (size[1] // 2 + 38, size[0] // 2), 18, (245, 200, 110), -1)
        for angle_y in (-42, -22, 0, 22, 42):
            cv2.line(arr, (45, size[0] // 2 + angle_y), (185, size[0] // 2 + angle_y // 2), (110, 32, 18), 2)
        for angle_x in range(55, 175, 18):
            cv2.circle(arr, (angle_x, size[0] // 2 - 20 + (angle_x % 35)), 3, (120, 20, 15), -1)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


class TestFastAPIBackend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._ctx = TestClient(app)
        cls.client = cls._ctx.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls._ctx.__exit__(None, None, None)

    def test_health_endpoint(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("efficientnet_b0", data["cached_backbones"])
        self.assertEqual(data["reference_cases_count"], 10)
        self.assertEqual(data["guideline_docs_count"], 12)

    def test_ood_gate_blocks_grayscale_image(self):
        gray_bytes = _make_png_bytes((120, 120, 120), patterned=False)
        resp = self.client.post(
            "/api/screen",
            files={"image": ("gray.png", gray_bytes, "image/png")},
        )
        self.assertEqual(resp.status_code, 422)
        data = resp.json()
        self.assertFalse(data["ood_passed"])
        self.assertEqual(data["error"], "OOD_BLOCKED")

    def test_screen_valid_retinal_fundus_and_pdf_export(self):
        fundus_bytes = _make_png_bytes((185, 95, 40), patterned=True)
        resp = self.client.post(
            "/api/screen",
            files={"image": ("fundus.png", fundus_bytes, "image/png")},
            data={
                "backbone": "efficientnet_b0",
                "use_ben_graham": "true",
                "rag_mode": "dual",
                "top_k": "3",
                "hba1c": "8.5",
                "diabetes_years": "12",
                "systolic_bp": "148",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ood_passed"])
        self.assertIn("grade_idx", data["prediction"])
        self.assertEqual(len(data["prediction"]["probabilities"]), 5)
        self.assertTrue(data["previews"]["original_b64"].startswith("data:image/png;base64,"))
        self.assertTrue(data["previews"]["ben_graham_b64"].startswith("data:image/png;base64,"))
        self.assertTrue(len(data["rag"]["similar_cases"]) == 3)
        self.assertIn("<svg", data["knowledge_graph_svg"])

        pdf_resp = self.client.post(
            "/api/report-pdf",
            files={"image": ("fundus.png", fundus_bytes, "image/png")},
            data={"patient_id": "DR-TEST-01", "backbone": "efficientnet_b0"},
        )
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp.headers["content-type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

    def test_qa_endpoint(self):
        resp = self.client.post(
            "/api/qa",
            json={
                "question": "What safeguards apply for rapid HbA1c lowering?",
                "grade": 2,
                "hba1c": 9.2,
                "diabetes_years": 10,
                "systolic_bp": 140,
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["grade"], 2)
        self.assertTrue(len(data["chunks"]) >= 2)
        self.assertIn("<svg", data["knowledge_graph_svg"])

    def test_database_manager_persistence_and_history_endpoints(self):
        from app.database import DatabaseManager

        db = DatabaseManager(database_url="sqlite:///:memory:")
        self.assertTrue(db.enabled)
        entry = db.log_screening(
            case_ref="DR-SQL-01",
            eye_side="Left Eye (OS)",
            backbone="efficientnet_b0",
            rag_mode="dual",
            predicted_grade=3,
            grade_name="Severe NPDR",
            confidence_pct=91.2,
            risk_score=84,
            risk_tier="Critical Complication Risk",
            hitl_required=True,
            citations=["ICDR-G3", "PREDICTRX-MED-01"],
        )
        self.assertEqual(entry["case_ref"], "DR-SQL-01")
        summary = db.get_recent_logs()
        self.assertEqual(summary["stats"]["scans"], 1)
        self.assertEqual(summary["stats"]["vtdr"], 1)
        self.assertEqual(len(summary["records"]), 1)

        hist_resp = self.client.get("/api/history")
        self.assertEqual(hist_resp.status_code, 200)
        self.assertIn("records", hist_resp.json())
        self.assertIn("stats", hist_resp.json())


if __name__ == "__main__":
    unittest.main()
