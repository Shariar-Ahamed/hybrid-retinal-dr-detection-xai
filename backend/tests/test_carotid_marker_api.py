"""Tests for POST /api/v1/carotid-marker."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.app.main import app
from backend.app.services.carotid_service import CarotidService

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "frontend" / "public" / "samples"
WEIGHTS = ROOT / "models" / "retina_cimt.pth"
URL = "/api/v1/carotid-marker"


def _post(name: str):
    return TestClient(app).post(URL, files={"file": (name, (SAMPLES / name).read_bytes(), "image/png")})


@pytest.mark.skipif(not WEIGHTS.exists() or WEIGHTS.stat().st_size < 1_000_000, reason="weights not pulled")
def test_marker_returns_score_and_honest_metrics():
    app.state.carotid_service = CarotidService(ROOT / "models")
    res = _post("sample-moderate.png")
    assert res.status_code == 200, res.text
    body = res.json()
    assert 0 <= body["score"] <= 1
    assert body["above_cutoff"] == (body["score"] >= body["threshold"])
    assert body["overlay_data_url"].startswith("data:image/png;base64,")
    assert body["test_results"]["patients"] == 411
    assert _post("sample-moderate.png").json()["score"] == body["score"]


def test_non_retinal_image_is_rejected():
    assert _post("sample-ood-invalid.png").status_code == 422


def test_missing_checkpoint_returns_503(tmp_path):
    app.state.carotid_service = CarotidService(tmp_path)
    try:
        assert _post("sample-moderate.png").status_code == 503
    finally:
        app.state.carotid_service = None
