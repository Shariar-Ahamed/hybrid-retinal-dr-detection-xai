# -*- coding: utf-8 -*-
"""
Free Hugging Face Spaces Entrypoint — FastAPI + Mounted Gradio Status UI.

Hugging Face Spaces charges for the Docker SDK, whereas the Gradio SDK runs on
the free tier (including ZeroGPU). `spaces` is imported prior to `torch` so the
ZeroGPU runtime initializes cleanly and detects a `@spaces.GPU` entrypoint,
while mounting Gradio onto `api_server.app` at `/` preserves every FastAPI REST
route (`/health`, `/api/screen`, `/api/qa`, `/api/report-pdf`, `/api/history`,
`/docs`) for the decoupled React JS frontend on Vercel.
"""
import os
import sys
from pathlib import Path

try:
    import spaces  # type: ignore  # Must precede torch imports on Hugging Face ZeroGPU
except ImportError:
    spaces = None

import gradio as gr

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
**Status:** Active on FastAPI + Gradio Mount (Hugging Face Free Gradio / ZeroGPU Compatible)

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
