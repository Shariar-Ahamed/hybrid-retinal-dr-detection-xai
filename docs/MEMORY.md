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
- **Automated Test Suite:** `tests/test_framework.py` runs `11` unit tests cleanly (`python -m unittest discover -s tests -v`).

---

## 2. Deployment & Platform Decisions
- **Streamlit Community Cloud (Primary Live Deployment):**
  - Live URL: `https://hybrid-retinal-dr-detection-xai.streamlit.app/`
  - Repo: `Shariar-Ahamed/hybrid-retinal-dr-detection-xai` (`PUBLIC`, branch `main`, main file `app/app.py`).
  - **Key Reason:** Streamlit enables unrestricted custom HTML/CSS UI (`app/style.css`, `.streamlit/config.toml`) and built-in `st.session_state` isolation, whereas Gradio/Hugging Face Spaces restricted layout customization.
  - **Linux Hotfix:** `app/app.py` (lines 10–42) preloads `libglib-2.0.so.0` and `libgthread-2.0.so.0` for Debian Bookworm compatibility alongside `packages.txt` (`libgl1`).
  - **Free-Tier RAM Constraint:** Streamlit Community Cloud free containers provide ~1 GB RAM per app; `@st.cache_resource(max_entries=1)` (recommended on `load_trained_model` in `app/app.py`) prevents OOM crashes when switching across all 3 CNN backbones.
- **Hugging Face Spaces Constraint (Historical Finding):**
  - Hugging Face ZeroGPU hardware only supports Gradio SDK (attempting Streamlit on ZeroGPU fails, and downgrading ZeroGPU to `cpu-basic` required PRO).
  - For custom UI + heavy PyTorch backend, the target upgrade path is **Vercel (Next.js frontend)** + **Hugging Face Docker Space (FastAPI backend, 16 GB free CPU RAM)** as documented in [`temp/vercel-deploy.md`](../temp/vercel-deploy.md).

---

## 3. Clinical Guardrails & Design Rules
- **No Grad-CAM Post-Hoc Saliency:** Project strictly uses Dual Vector DB RAG + SVG Knowledge Graph explainability rather than heuristic heatmap overlays.
- **OOD Rejection:** `validate_retinal_fundus` blocks flat contrast (`std < 12`), dark (`fg < 0.15`), monochrome (`channel_diff < 8`), non-retinal spectrum (`r_mean < b_mean * 1.05`), and blurred (`Laplacian var < 4.0`) inputs.
- **HITL Trigger:** Confidence `< 70.0%`, `grade >= 3`, or uncalibrated fallback weights.
