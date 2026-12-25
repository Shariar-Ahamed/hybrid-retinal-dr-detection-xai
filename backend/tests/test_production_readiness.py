"""Production readiness tests for online PostgreSQL, cross-origin cookies, ZeroGPU, and PDF export."""

from __future__ import annotations

import os
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from backend.app.core.config import Settings
from backend.app.core.database import create_db_engine, normalize_database_url
from backend.app.main import create_app
from backend.app.services.model_service import ModelService


def test_normalize_database_url_adds_ssl_for_cloud_and_strips_pooler_channel_binding() -> None:
    neon_url = (
        "postgres://demo_user@ep-cool-hill-123456-pooler.us-east-2.aws.neon.tech/"
        "neondb?sslmode=require&channel_binding=require"
    )
    normalized = normalize_database_url(neon_url)
    assert normalized.startswith("postgresql+psycopg://demo_user@ep-cool-hill-123456-pooler")
    assert "sslmode=require" in normalized
    assert "channel_binding=" not in normalized

    supabase_url = "postgresql://demo_user@db.xyz.supabase.co:6543/postgres"
    supa_norm = normalize_database_url(supabase_url)
    assert supa_norm.startswith("postgresql+psycopg://")
    assert "sslmode=require" in supa_norm

    local_url = "postgresql://demo_user@localhost:5432/predictrx_test"
    local_norm = normalize_database_url(local_url)
    assert local_norm == "postgresql+psycopg://demo_user@localhost:5432/predictrx_test"


def test_create_db_engine_disables_psycopg_prepared_statements_for_poolers() -> None:
    settings = Settings(_env_file=None, environment="test")
    with patch("backend.app.core.database.create_engine") as mock_create:
        create_db_engine("postgresql://demo_user@db.example.com:6543/app", settings)
        _, kwargs = mock_create.call_args
        assert kwargs["connect_args"]["prepare_threshold"] is None
        assert kwargs["connect_args"]["connect_timeout"] >= 15
        assert kwargs["pool_pre_ping"] is True


def test_cross_origin_cookie_samesite_defaults_to_none_in_production() -> None:
    prod = Settings(_env_file=None, environment="production", auth_jwt_secret="x" * 40)
    assert prod.effective_cookie_secure is True
    assert prod.effective_cookie_samesite == "none"

    dev = Settings(_env_file=None, environment="development")
    assert dev.effective_cookie_secure is False
    assert dev.effective_cookie_samesite == "lax"


def test_model_service_forces_cpu_under_zerogpu() -> None:
    with patch.dict(os.environ, {"SPACES_ZERO_GPU": "true"}):
        with patch("torch.cuda.is_available", return_value=True):
            svc = ModelService(model_dir="models", device_preference="auto")
            assert str(svc.device) == "cpu"


def test_adhoc_pdf_report_endpoint_returns_valid_pdf() -> None:
    test_settings = Settings(
        environment="test",
        auto_load_model_on_startup=False,
        rag_auto_initialize_on_startup=False,
        visual_auto_load_index_on_startup=False,
    )
    app = create_app(test_settings)
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/reports/pdf",
            json={
                "analysis_id": "REQ-TEST-01",
                "patient_name": "Verification Case",
                "patient_id": "DR-999",
                "eye_side": "Right Eye (OD)",
                "predicted_grade": 2,
                "grade_name": "Moderate NPDR",
                "confidence_pct": 89.4,
                "clinical_summary": "Referable moderate NPDR detected.",
                "citations": ["ICDR-G2"],
            },
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/pdf")
        assert resp.content.startswith(b"%PDF")


def test_hf_api_entry_mounts_gradio_and_v1_routes() -> None:
    pytest.importorskip("gradio")
    with patch.dict(
        os.environ,
        {
            "ENVIRONMENT": "test",
            "AUTO_LOAD_MODEL_ON_STARTUP": "false",
            "RAG_AUTO_INITIALIZE_ON_STARTUP": "false",
            "VISUAL_AUTO_LOAD_INDEX_ON_STARTUP": "false",
        },
    ):
        from backend.app.core.config import get_settings

        get_settings.cache_clear()
        import hf_api_entry

        hf_app = hf_api_entry.create_hf_app()
        with TestClient(hf_app) as client:
            root_resp = client.get("/")
            assert root_resp.status_code == 200
            assert "gradio" in root_resp.text.lower()

            docs_resp = client.get("/docs")
            assert docs_resp.status_code == 200

            health_resp = client.get("/api/v1/health")
            assert health_resp.status_code == 200

            pdf_resp = client.post(
                "/api/v1/reports/pdf",
                json={
                    "patient_id": "HF-CHECK",
                    "predicted_grade": 0,
                    "confidence_pct": 95.0,
                },
            )
            assert pdf_resp.status_code == 200
            assert pdf_resp.content.startswith(b"%PDF")
