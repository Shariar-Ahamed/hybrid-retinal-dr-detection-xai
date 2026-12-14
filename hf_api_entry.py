# -*- coding: utf-8 -*-
"""
Free Hugging Face Spaces Entrypoint — Gradio Native Launch + FastAPI API Routes.

Uses Gradio's `App` (a subclass of `fastapi.FastAPI`) via `_app` in
`demo.launch(...)` so Hugging Face Gradio / ZeroGPU handles server binding,
ports, Node/SSR proxying, and `@spaces.GPU` lifecycle natively without port-7860
collisions, while exposing all REST endpoints (`/health`, `/api/screen`,
`/api/qa`, `/api/report-pdf`, `/api/history`, `/docs`) for the React JS UI.
"""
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

import api_server  # noqa: E402


def _get_live_status() -> dict:
    """Return current backend health payload without requiring GPU allocation."""
    return api_server.health_check()


if spaces is not None and hasattr(spaces, "GPU"):

    @spaces.GPU
    def _zerogpu_status_probe() -> dict:
        """ZeroGPU-decorated Gradio handler required by HF ZeroGPU startup checks."""
        return api_server.health_check()

else:

    def _zerogpu_status_probe() -> dict:
        """CPU/local fallback handler when running outside Hugging Face ZeroGPU."""
        return api_server.health_check()


def build_status_demo() -> gr.Blocks:
    """Construct a lightweight Gradio dashboard showing REST API status."""
    with gr.Blocks(title="RetinaRAG Clinical AI API") as demo:
        gr.Markdown(
            """
# RetinaRAG Clinical AI — REST API Backend
**Status:** Active on Gradio + FastAPI ASGI Runtime (Hugging Face Free ZeroGPU Compatible)

This Space hosts the **PyTorch EfficientNet-B0**, **Grad-CAM++**, **FAISS Dual Vector RAG**,
**PredictRx Systemic Pharmacovigilance**, **Zero-PHI PostgreSQL Audit Log**, and **PDF Report**
inference backend for the decoupled React JS clinical workstation.

### Available REST API Endpoints
- `GET /health` — Backend readiness, device, vector DB, PostgreSQL/Memory DB & benchmarks
- `POST /api/screen` — Fundus image screening + Grad-CAM++ + PredictRx + RAG synthesis
- `POST /api/qa` — Dual Vector DB + Gemini Clinical Q&A
- `POST /api/report-pdf` — Download clinical screening PDF report
- `GET /api/history` & `DELETE /api/history` — Zero-PHI anonymized screening history
- `GET /docs` — Interactive OpenAPI (Swagger) documentation
            """.strip()
        )
        refresh_btn = gr.Button("Refresh Backend Health Status", variant="primary")
        health_json = gr.JSON(
            value=_get_live_status,
            label="Live /health Status",
        )
        refresh_btn.click(fn=_zerogpu_status_probe, outputs=[health_json])
    return demo


def build_custom_fastapi_app() -> App:
    """Create a Gradio `App` (FastAPI subclass) loaded with all REST routes and CORS."""
    custom_app = App(
        title=api_server.app.title,
        description=api_server.app.description,
        version=api_server.app.version,
    )
    custom_app.include_router(api_server.app.router)
    custom_app.add_middleware(
        CORSMiddleware,
        allow_origins=api_server.allowed_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return custom_app


def create_hf_app():
    """Assemble the Gradio-mounted FastAPI ASGI app (used by TestClient / ASGI)."""
    demo = build_status_demo()
    return gr.mount_gradio_app(
        api_server.app,
        demo,
        path="/",
    )


if __name__ != "__main__" and os.environ.get("RETINARAG_SKIP_IMPORT_APP") != "1":
    app = create_hf_app()


if __name__ == "__main__":
    demo = build_status_demo()
    custom_app = build_custom_fastapi_app()
    demo.launch(
        _app=custom_app,
        app_kwargs={"lifespan": api_server.lifespan},
        strict_cors=False,
        server_name=os.environ.get("GRADIO_SERVER_NAME", "0.0.0.0"),
        ssr_mode=False,
    )
