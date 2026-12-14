# -*- coding: utf-8 -*-
"""
Free Hugging Face Spaces Entrypoint — FastAPI + Mounted Gradio Status UI.

Hugging Face Spaces charges for the Docker SDK, whereas the Gradio SDK runs on
the free CPU basic tier (2 vCPU, 16 GB RAM). This module mounts a lightweight
Gradio status page onto the FastAPI inference backend (`api_server.app`) via
`gr.mount_gradio_app(..., path="/")` so Hugging Face serves the Space UI on `/`
while preserving every REST API route (`/health`, `/api/screen`, `/api/qa`,
`/api/report-pdf`, `/api/history`, `/docs`) for the React JS frontend on Vercel.
"""
import os
import sys
from pathlib import Path

import gradio as gr

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import api_server  # noqa: E402


def _get_live_status() -> dict:
    """Return current backend health payload for the Gradio status card."""
    return api_server.health_check()


def build_status_demo() -> gr.Blocks:
    """Construct a lightweight Gradio dashboard showing REST API status."""
    with gr.Blocks(title="RetinaRAG Clinical AI API") as demo:
        gr.Markdown(
            """
# RetinaRAG Clinical AI — REST API Backend
**Status:** Active on FastAPI + Gradio Mount (Hugging Face Free CPU Basic Compatible)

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
        refresh_btn.click(fn=_get_live_status, outputs=[health_json])
    return demo


def create_hf_app():
    """Mount the Gradio status interface onto the FastAPI application."""
    demo = build_status_demo()
    return gr.mount_gradio_app(
        api_server.app,
        demo,
        path="/",
    )


app = create_hf_app()


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", os.environ.get("GRADIO_SERVER_PORT", "7860")))
    uvicorn.run(app, host="0.0.0.0", port=port, reload=False)
