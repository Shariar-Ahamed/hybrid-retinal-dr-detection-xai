# Project Task Tracker — RetinaRAG

## Completed Milestones (`Done`)
- [x] **Dataset Pipeline (`src/preprocess.py`):** Implemented black-border cropping, Ben Graham retinal illumination normalization (`224x224`), CLAHE enhancer, and stratified 80/10/10 split generator for Kaggle APTOS 2019.
- [x] **Hybrid CNN-CBAM Architecture (`src/models/hybrid_model.py`):** Built `HybridDRPredictor` supporting `EfficientNet-B0`, `DenseNet121`, and `ResNet50` with sequential Channel + Spatial Attention and `256-D` L2 embeddings.
- [x] **Model Training & Checkpoints (`models/`):** Trained and saved all 3 checkpoints (`0.8766` QWK on EfficientNet-B0, `0.8727` on DenseNet121, `0.8588` on ResNet50) tracked in Git LFS.
- [x] **Dual Vector DB RAG (`app/rag_engine.py`):** Built `RetinalVisualVectorDB` (`10` reference prototypes), `ClinicalGuidelineRAGEngine` (`12` ICDR/ADA/PredictRx docs), Gemini 2.5 Flash integration with offline fallback, and high-DPI chart renderer.
- [x] **Knowledge Graph & Safeguards (`app/knowledge_graph.py`):** Built `DR_KNOWLEDGE_BASE` (Grades 0–4), systemic risk scorer (`0–99`), HITL escalation evaluator, and interactive SVG Knowledge Graph.
- [x] **Zero-PHI PDF Generator (`app/report_generator.py`):** Built RAM-only ReportLab clinical triage certificate generator.
- [x] **Custom Streamlit UI & Cloud Deploy (`app/app.py`):** Deployed dark clinical workstation on Streamlit Community Cloud (`https://hybrid-retinal-dr-detection-xai.streamlit.app/`).
- [x] **Unit Test Suite (`tests/test_framework.py`):** Verified 11/11 automated unit tests passing.
- [x] **Comprehensive Documentation (`docs/`):** Authored full 15-file technical documentation suite.

---

## Active & Resubmission Backlog (`Pending`)

### Priority 1 — Competition Resubmission Enhancements
- [ ] **Sync Streamlit Cloud Theme & Cache Optimizations in Active Repo:** Ensure `.streamlit/config.toml` and `@st.cache_resource(max_entries=1)` are synchronized across active working trees.
- [ ] **Add 1-Click Sample Fundus Presets:** Bundle 3–4 lightweight public sample fundus images (e.g., No DR, Moderate NPDR, Severe NPDR) in `app/app.py` so evaluators can run instant demos without uploading local scans.
- [ ] **Wire `rag_mode` Selector Logic:** Make `"Dual Vector DB RAG"`, `"Clinical Guideline & Medication Safeguard RAG"`, and `"Visual Case-Based Vector Retrieval"` dynamically filter UI evidence sections and synthesis prompts.
- [ ] **Real APTOS 2019 Visual Embedding Index:** Replace seeded centroid prototypes in `RetinalVisualVectorDB` with pre-extracted `256-D` CNN embeddings from verified APTOS validation images.

### Priority 2 — Cleanup & Decoupled Vercel + FastAPI Architecture
- [ ] **Update Root `README.md`:** Align `README.md` header, badges, and repository tree with Streamlit Cloud (`app/app.py`) as the active deployment.
- [ ] **Root Directory Hygiene:** Remove or archive unused temporary artifacts (`temp/`, `app_gradio.py`, `build_report.py` if obsolete).
- [ ] **FastAPI Backend (`api_server.py` + `Dockerfile`):** Package PyTorch + `.pth` weights + RAG as REST endpoints (`/api/screen`, `/api/qa`, `/api/report-pdf`) on Hugging Face Docker Spaces.
- [ ] **Vercel Next.js Frontend:** Build custom React/Tailwind clinical UI consuming the FastAPI inference backend.
