# Project Memory — Engineering & Deployment Decisions

This file records persistent architectural facts, benchmark baselines, and operational constraints for **RetinaRAG** so future sessions do not re-discover known behavior.

---

## 1. Repository & Model Facts
- **Checkpoints (Git LFS via `.gitattributes` `*.pth`):**
  - `models/best_dr_model_efficientnet_b0.pth` (`18,481,451` bytes, ~4.0M params, **Hold-Out QWK `0.8766`**, Val Acc `80.87%`, Macro F1 `0.6880`)
  - `models/best_dr_model_densenet121.pth` (`30,021,243` bytes, ~7.0M params, **Hold-Out QWK `0.8727`**, Val Acc `78.14%`, Macro F1 `0.6281`)
  - `models/best_dr_model_resnet50.pth` (`98,565,979` bytes, ~23.5M params, **Hold-Out QWK `0.8588`**, Val Acc `74.86%`, Macro F1 `0.5814`)
- **Vector Databases (`app/rag_engine.py`):**
  - `RetinalVisualVectorDB`: `256-D` L2 embeddings, `10` verified reference metadata cases (`APTOS-REF-001`..`409`), FAISS `IndexFlatIP` with exact NumPy dot-product fallback.
  - `ClinicalGuidelineRAGEngine`: `12` curated documents (`[ICDR-G0..G4]`, `[PREDICTRX-MED-01..04]`, `[PREDICTRX-CV-01]`, `[PREDICTRX-RENAL-01]`, `[PREDICTRX-SAFE-01]`), `TfidfVectorizer(ngram_range=(1, 2))` + grade boosting.
- **Automated Test Suite:** `21` unit & integration tests passing cleanly across `tests/test_framework.py` (11), `tests/test_api_server.py` (5), and `tests/test_hf_api_entry.py` (5) via `python -m unittest discover -s tests -v`.

---

## 2. Deployment & Platform Decisions
- **Vercel React JS + Hugging Face FastAPI Space (Primary Decoupled Production Deployment):**
  - **Live Frontend (Vercel):** `https://hybrid-retinal-dr-detection-xai.vercel.app/` (`frontend/` Pure React JS + Vite + Tailwind CSS, zero TypeScript, `VITE_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space`).
  - **Live Backend (Hugging Face Space):** `https://shariar-ahamed-retinarag-api.hf.space` (`shariar-ahamed/retinarag-api`, Swagger at `/docs`, Health at `/health`).
  - **Free-Tier Hugging Face Architecture Note:** Because Hugging Face Spaces moved Docker SDK to paid tiers and free Gradio Spaces run on ZeroGPU (`16 GB` RAM), `hf_api_entry.py` imports `spaces` before `torch`, registers a `@spaces.GPU` probe handler, mounts all `api_server.py` REST endpoints + CORS onto `gradio.routes.App` via native `demo.launch(_app=custom_app)`, and sets `DEVICE = cpu` under ZeroGPU in `api_server.py` so startup `lifespan` and REST requests never trigger raw CUDA initialization outside `@spaces.GPU`.
- **Streamlit Community Cloud (Standalone All-in-One Deployment):**
  - Live URL: `https://hybrid-retinal-dr-detection-xai.streamlit.app/`
  - Repo: `Shariar-Ahamed/hybrid-retinal-dr-detection-xai` (`PUBLIC`, branch `main`, main file `app/app.py`).
  - **Linux Hotfix:** `app/app.py` (lines 10–42) preloads `libglib-2.0.so.0` and `libgthread-2.0.so.0` for Debian Bookworm compatibility alongside `packages.txt` (`libgl1`).

---

## 3. Clinical Guardrails & Design Rules
- **No Grad-CAM Post-Hoc Saliency:** Project strictly uses Dual Vector DB RAG + SVG Knowledge Graph explainability rather than heuristic heatmap overlays.
- **OOD Rejection:** `validate_retinal_fundus` blocks flat contrast (`std < 12`), dark (`fg < 0.15`), monochrome (`channel_diff < 8`), non-retinal spectrum (`r_mean < b_mean * 1.05`), and blurred (`Laplacian var < 4.0`) inputs.
- **HITL Trigger:** Confidence `< 70.0%`, `grade >= 3`, or uncalibrated fallback weights.
