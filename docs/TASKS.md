# Project Task Tracker — RetinaRAG

## Completed Milestones (`Done`)
- [x] **Dataset Pipeline (`src/preprocess.py`):** Implemented black-border cropping, Ben Graham retinal illumination normalization (`224x224`), CLAHE enhancer, and stratified 80/10/10 split generator for Kaggle APTOS 2019.
- [x] **Hybrid CNN-CBAM Architecture (`src/models/hybrid_model.py`):** Built `HybridDRPredictor` supporting `EfficientNet-B0`, `DenseNet121`, and `ResNet50` with sequential Channel + Spatial Attention and `256-D` L2 embeddings.
- [x] **Model Training & Checkpoints (`models/`):** Trained and saved all 3 checkpoints (`0.8766` QWK on EfficientNet-B0, `0.8727` on DenseNet121, `0.8588` on ResNet50) tracked in Git LFS.
- [x] **Dual Vector DB RAG (`app/rag_engine.py`):** Built `RetinalVisualVectorDB` (`10` reference prototypes), `ClinicalGuidelineRAGEngine` (`12` ICDR/ADA/PredictRx docs), Gemini 2.5 Flash integration with offline fallback, and high-DPI chart renderer.
- [x] **Knowledge Graph & Safeguards (`app/knowledge_graph.py`):** Built `DR_KNOWLEDGE_BASE` (Grades 0–4), systemic risk scorer (`0–99`), HITL escalation evaluator, and interactive SVG Knowledge Graph.
- [x] **Zero-PHI PDF Generator (`app/report_generator.py`):** Built RAM-only ReportLab clinical triage certificate generator.
- [x] **Custom Streamlit UI & Cloud Deploy (`app/app.py`):** Deployed dark clinical workstation on Streamlit Community Cloud (`https://hybrid-retinal-dr-detection-xai.streamlit.app/`).
- [x] **Decoupled FastAPI + Zero-PHI PostgreSQL Backend (`api_server.py`, `hf_api_entry.py`, `app/database.py`):** Deployed live on Hugging Face Free Gradio/ZeroGPU Space (`https://shariar-ahamed-retinarag-api.hf.space`).
- [x] **Pure React JS Frontend on Vercel (`frontend/`):** Built custom Vite + React JS + Tailwind CSS clinical UI with 1-click sample fundus presets (`frontend/public/samples/`) live at `https://hybrid-retinal-dr-detection-xai.vercel.app/`.
- [x] **Unit & Integration Test Suite (`tests/`):** Verified 21/21 automated tests passing across `test_framework.py`, `test_api_server.py`, and `test_hf_api_entry.py`.
- [x] **Environment & Live Links Docs (`README.md`, `.env.example`, `frontend/.env.example`):** Synchronized all live endpoints and collaborator setup instructions.
- [x] **Comprehensive Documentation (`docs/`):** Authored & updated technical documentation suite.

---

## Active & Resubmission Backlog (`Pending`)

### Priority 1 — Ongoing Team & Clinical Enhancements
- [ ] **Connect Managed PostgreSQL (`DATABASE_URL`):** Provision Neon / Supabase / Vercel Postgres URI in Hugging Face Space Secrets for persistent Zero-PHI audit history.
- [ ] **Wire Dynamic `rag_mode` Isolation:** Differentiate `Dual Vector DB RAG`, `Clinical Guideline & Medication Safeguard RAG`, and `Visual Case-Based Vector Retrieval` filtering in retrieval synthesis.
- [ ] **Real APTOS 2019 Visual Embedding Index:** Replace seeded centroid prototypes in `RetinalVisualVectorDB` with pre-extracted `256-D` CNN embeddings from verified APTOS validation images.
- [ ] **External Cohort & UI Polishing:** Evaluate Messidor-2 / IDRiD generalization and iterate on custom React UI views in `frontend/src/`.
