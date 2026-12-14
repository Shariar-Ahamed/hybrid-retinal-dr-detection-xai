# -*- coding: utf-8 -*-
"""
Verification tests for `hf_api_entry.py` (FastAPI + Mounted Gradio Status UI).
Ensures Free Hugging Face Gradio SDK compatibility while keeping all REST
endpoints, Swagger docs, model lifespan preload, and CORS headers intact.
"""
import io
import unittest

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

import hf_api_entry


def _make_dummy_fundus_png() -> bytes:
    img = Image.new("RGB", (256, 256), color=(0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((24, 24, 232, 232), fill=(195, 88, 42))
    draw.ellipse((150, 100, 182, 132), fill=(235, 190, 110))
    draw.ellipse((78, 95, 92, 109), fill=(120, 22, 18))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestHuggingFaceGradioMountedAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client_cm = TestClient(hf_api_entry.app)
        cls.client = cls.client_cm.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client_cm.__exit__(None, None, None)

    def test_root_serves_gradio_status_page(self) -> None:
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        body_lower = resp.text.lower()
        self.assertIn("gradio", body_lower)

    def test_health_and_lifespan_preload_preserved(self) -> None:
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("efficientnet_b0", data["cached_backbones"])

    def test_openapi_docs_not_shadowed(self) -> None:
        resp = self.client.get("/docs")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("swagger", resp.text.lower())

    def test_cors_preflight_on_api_screen(self) -> None:
        resp = self.client.options(
            "/api/screen",
            headers={
                "Origin": "https://retinarag-demo.vercel.app",
                "Access-Control-Request-Method": "POST",
            },
        )
        self.assertIn(resp.status_code, (200, 204))
        self.assertIn(resp.headers.get("access-control-allow-origin"), ("*", "https://retinarag-demo.vercel.app"))

    def test_screen_and_qa_routes_active(self) -> None:
        png_bytes = _make_dummy_fundus_png()
        screen_resp = self.client.post(
            "/api/screen",
            files={"image": ("fundus.png", png_bytes, "image/png")},
            data={
                "backbone": "efficientnet_b0",
                "use_ben_graham": "true",
                "rag_mode": "dual",
                "hba1c": "8.5",
                "diabetes_years": "10.0",
                "systolic_bp": "145.0",
            },
        )
        self.assertEqual(screen_resp.status_code, 200, screen_resp.text)
        payload = screen_resp.json()
        self.assertIn("prediction", payload)
        self.assertIn("previews", payload)
        self.assertIn("risk_profile", payload)

        qa_resp = self.client.post(
            "/api/qa",
            json={
                "question": "What screening follow-up is recommended for Moderate NPDR?",
                "grade": int(payload["prediction"]["grade_idx"]),
            },
        )
        self.assertEqual(qa_resp.status_code, 200, qa_resp.text)
        self.assertIn("answer", qa_resp.json())


if __name__ == "__main__":
    unittest.main()
