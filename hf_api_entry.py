# -*- coding: utf-8 -*-
"""
Free Hugging Face Spaces Entrypoint — Gradio Native Launch + PredictRX v2 FastAPI API.

Imports `spaces` prior to `torch` / `backend.app.main` so ZeroGPU startup checks
and CPU safeguards (`DEVICE=cpu`) initialize cleanly while hosting every `/api/v1/*`
endpoint (Auth, Patients, Scans, Predict, Visual RAG, Clinical RAG, PDF Reports)
on Hugging Face Free Gradio/ZeroGPU Spaces for the Vercel Next.js frontend.
"""
from contextlib import asynccontextmanager
import os
import sys
from pathlib import Path

try:
    import spaces  # type: ignore  # Must precede torch imports on Hugging Face ZeroGPU
except ImportError:
    spaces = None

import gradio as gr
from fastapi.middleware.cors import CORSMiddleware
from gradio.routes import App

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import get_settings  # noqa: E402
from backend.app.main import create_app, initialize_app_state  # noqa: E402


def _get_backend_health() -> dict:
    """Return lightweight backend status summary without requesting a GPU lease."""
    settings = get_settings()
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "api_prefix": settings.api_v1_prefix,
        "database_configured": bool(settings.get_database_url()),
        "docs_url": "/docs",
        "health_url": f"{settings.api_v1_prefix}/health",
    }


if spaces is not None and hasattr(spaces, "GPU"):

    @spaces.GPU
    def _zerogpu_status_probe() -> dict:
        """ZeroGPU-decorated Gradio handler required by HF ZeroGPU startup checks."""
        return _get_backend_health()

else:

    def _zerogpu_status_probe() -> dict:
        """CPU/local fallback handler when running outside Hugging Face ZeroGPU."""
        return _get_backend_health()


def build_status_demo() -> gr.Blocks:
    """Construct a lightweight Gradio status dashboard exposing API docs & health."""
    with gr.Blocks(title="PredictRX Retina AI — FastAPI v1 Backend") as demo:
        gr.Markdown(
            """
# PredictRX Retina AI — Production FastAPI v1 & PostgreSQL Backend
**Status:** Active on Gradio + FastAPI ASGI Runtime (Hugging Face Free ZeroGPU Compatible)

This Space powers the decoupled Next.js clinical platform on Vercel with:
- **Hybrid CNN-CBAM Inference** (`efficientnet_b0`, `densenet121`, `resnet50`) + **Grad-CAM++**
- **408-Case Visual Vector DB** (`FAISS IndexFlatIP`, 1280-D CBAM pooled embeddings)
- **Clinical Guideline RAG** (ICO, IDF, WHO, PMC via BGE + BM25 Hybrid Retrieval)
- **PostgreSQL 16 + Alembic** (Auth, RBAC, Patients, Scans, Audit Logs) & **ReportLab PDF Export**

### Key API Endpoints
- `GET /api/v1/health` — Readiness, device, and checkpoint integrity status
- `POST /api/v1/auth/login` & `POST /api/v1/auth/register` — Session & CSRF authentication
- `POST /api/v1/analysis` — Unified screening, Grad-CAM++, Visual RAG & Clinical RAG
- `POST /api/v1/reports/pdf` & `GET /api/v1/analysis/{id}/report.pdf` — Clinical PDF reports
- `GET /docs` — Interactive OpenAPI (Swagger) documentation
            """.strip()
        )
        refresh_btn = gr.Button("Refresh Backend Status", variant="primary")
        status_json = gr.JSON(value=_get_backend_health, label="Backend Status")
        refresh_btn.click(fn=_zerogpu_status_probe, outputs=[status_json])
    return demo


def build_custom_fastapi_app(*, prewarm: bool = False) -> tuple[App, object]:
    """Wrap `backend.app.main:create_app()` routes inside a Gradio `App` (FastAPI subclass)."""
    settings = get_settings()
    base_app = create_app(settings)
    custom_app = App(
        title=base_app.title,
        description=base_app.description,
        version=base_app.version,
    )
    # Preserve every /api/v1/* route while letting Gradio serve `/`
    for route in base_app.router.routes:
        if getattr(route, "path", None) != "/":
            custom_app.router.routes.append(route)
    custom_app.exception_handlers.update(base_app.exception_handlers)
    custom_app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if not prewarm:
        return custom_app, base_app.router.lifespan_context

    # Pre-initialize DB migrations, EfficientNet-B0, BGE Clinical RAG, and 408-case FAISS
    # BEFORE `demo.launch()` starts uvicorn, avoiding Gradio's 5s Server.run_in_thread timeout.
    db_manager = initialize_app_state(custom_app, settings, run_startup_tasks=True)

    @asynccontextmanager
    async def prewarmed_lifespan(_app):
        try:
            yield
        finally:
            db_manager.dispose()

    return custom_app, prewarmed_lifespan


def create_hf_app():
    """Assemble Gradio-mounted FastAPI ASGI app for TestClient / Uvicorn."""
    demo = build_status_demo()
    custom_app, lifespan_ctx = build_custom_fastapi_app(prewarm=False)
    custom_app.router.lifespan_context = lifespan_ctx
    return gr.mount_gradio_app(
        custom_app,
        demo,
        path="/",
    )


if __name__ != "__main__" and os.environ.get("RETINARAG_SKIP_IMPORT_APP") != "1":
    app = create_hf_app()


if __name__ == "__main__":
    demo = build_status_demo()
    custom_app, lifespan_ctx = build_custom_fastapi_app(prewarm=True)
    demo.launch(
        _app=custom_app,
        app_kwargs={"lifespan": lifespan_ctx},
        strict_cors=False,
        server_name=os.environ.get("GRADIO_SERVER_NAME", "0.0.0.0"),
        ssr_mode=False,
    )
