# Future Features & Resubmission Roadmap — RetinaRAG

This document outlines high-impact engineering and clinical upgrades planned to strengthen subsequent iterations and competition resubmissions.

---

## 1. Real CNN-Extracted Visual Vector DB Index (High Priority)
- **Current State:** `RetinalVisualVectorDB` in [`app/rag_engine.py`](../app/rag_engine.py) uses seeded centroid-anchored prototype embeddings (`seed=42`) alongside 10 curated clinical metadata records (`APTOS-REF-001`..`409`).
- **Planned Upgrade:** Run `HybridDRPredictor.extract_embedding()` over real verified APTOS 2019 validation scans (per backbone: `efficientnet_b0`, `densenet121`, `resnet50`) and persist the index + non-PHI de-identified lesion thumbnails so Top-3 matching reflects true backbone-specific latent image distances and displays reference fundus crops side-by-side.

## 2. Dynamic RAG Retrieval Mode Differentiation
- **Current State:** Both UIs display a `RAG Retrieval Mode` selector (`Dual Vector DB RAG`, `Clinical Guideline & Medication Safeguard RAG`, `Visual Case-Based Vector Retrieval`), but the underlying retrieval function runs both pillars identically.
- **Planned Upgrade:** Route `rag_mode` explicitly inside `app/app.py` and `app.py` so users can isolate Case-Based Retrieval, Guideline/PredictRx Retrieval, or Combined Dual RAG with dynamically tailored evidence cards and prompts.

## 3. One-Click Clinical Sample Fundus Presets
- **Planned Upgrade:** Bundle 3–5 verified, resized public sample retinal scans (e.g., Grade 0 Healthy, Grade 2 Moderate NPDR, Grade 3 Severe NPDR) with 1-click preset buttons on the main screening tab so evaluators can test the live Streamlit app immediately without hunting for local fundus photos.

## 4. Decoupled FastAPI Backend (HF Spaces) + Next.js Frontend (Vercel)
- **Planned Upgrade (documented in [`temp/vercel-deploy.md`](../temp/vercel-deploy.md)):**
  - Package PyTorch, `.pth` weights, FAISS, and ReportLab inside a dedicated **FastAPI Docker container** on Hugging Face Spaces (16 GB RAM free tier).
  - Build a fully custom **Next.js + Tailwind CSS** clinical dashboard on **Vercel** communicating over REST (`/api/screen`, `/api/qa`, `/api/report-pdf`).

## 5. Clinical & Multi-Cohort Enhancements
- **External Dataset Validation:** Evaluate domain generalization on Messidor-2, IDRiD, and DDR cohorts alongside APTOS 2019.
- **Probability Calibration & Uncertainty Quantification:** Apply temperature scaling / Monte Carlo dropout so the `<70%` HITL escalation threshold is statistically calibrated.
- **Longitudinal Progression Tracking:** Compare current patient 256-D embeddings and systemic scores (`HbA1c`, `SBP`) against historical visits (with clinician-managed exportable JSON summaries, preserving Zero-PHI server state).
- **Per-User Session Isolation in Gradio:** Replace the module-global `SESSION_STATS` dict in root [`app.py`](../app.py) with `gr.State` so concurrent cloud users do not share session KPI counters.
