# Project Task Tracker — PredictRX Retina

## Completed Milestones (`Done`)
- [x] **Dataset Pipeline (`src/preprocess.py`):** Implemented black-border cropping, Ben Graham retinal illumination normalization (`224x224`), CLAHE enhancer, and stratified 80/10/10 split generator for Kaggle APTOS 2019.
- [x] **Hybrid CNN-CBAM Architecture (`src/models/hybrid_model.py`):** Built `HybridDRPredictor` supporting `EfficientNet-B0`, `DenseNet121`, and `ResNet50` with sequential Channel + Spatial Attention.
- [x] **Model Training & Checkpoints (`models/`):** Trained and saved all 3 checkpoints (`0.8766` QWK on EfficientNet-B0, `0.8727` on DenseNet121, `0.8588` on ResNet50) tracked in Git LFS.
- [x] **408-Case Real IDRiD Visual FAISS Index (`backend/data/visual_index/`):** Built real `1280-D` CBAM pooled embedding FAISS `IndexFlatIP` index over 408 IDRiD disease grading scans (`visual.index`).
- [x] **Clinical Guideline RAG (`backend/data/clinical_index/`):** Built `BAAI/bge-small-en-v1.5` + `BM25` hybrid RAG engine over WHO, ICO, IDF, and PMC ophthalmology guidelines with optional `Gemini 2.5 Flash` synthesis.
- [x] **Grad-CAM++ Attribution (`backend/app/services/gradcam_service.py`):** Implemented target layer attribution on `cbam_refined_features` (`[1280, 7, 7]`) with interactive frontend overlay/heatmap controls.
- [x] **PostgreSQL 16 + Alembic + RBAC (`backend/alembic/`):** Provisioned 14 relational tables on Railway PostgreSQL 16 for Users, Refresh Tokens, Clinics, Patient Profiles (`PT-*`), Medical History, Consents, Scans (`SCN-*`), Analyses, Artifacts, and Audit Logs.
- [x] **ReportLab Clinical PDF Export (`backend/app/api/v1/reports.py`):** Wired both ad-hoc (`POST /api/v1/reports/pdf`) and persisted (`GET /api/v1/analysis/{id}/report.pdf`) PDF generation.
- [x] **Next.js 16 + TypeScript Platform (`frontend/`):** Migrated frontend to Next.js 16, React 19, TypeScript, Tailwind CSS 4 (`18` routes) deployed live at **https://xai.shariarahamed.com/** with `/api/v1/*` same-origin rewrites, automatic `401` token refresh, and `403` CSRF recovery.
- [x] **Hugging Face Free Gradio/ZeroGPU Deployment (`hf_api_entry.py`):** Deployed v2 FastAPI backend with startup prewarming & CPU ZeroGPU safeguard at **https://shariar-ahamed-retinarag-api.hf.space**.
- [x] **Standalone Streamlit Demo (`app/app.py`):** Maintained live standalone demo at **https://hybrid-retinal-dr-detection-xai.streamlit.app/**.
- [x] **Verification & Clean `dev` → `main` Merge:** Passed backend readiness `pytest` (`15 passed`), core ML `unittest` (`11` OK), frontend `tsc --noEmit`, `eslint`, `vitest` (`45/45` across `13` files), and `next build` (`18/18` routes).

---

## Active Backlog (`Pending`)

### Priority 1 — Future Enhancements
- [ ] **Live Backend Integration on `/knowledge-base`:** Connect the `/knowledge-base` standalone Q&A box directly to `POST /api/v1/clinical-rag/query` (matching the live RAG panel inside `/analyze`).
- [ ] **External Cohort & Longitudinal Progression Analytics:** Evaluate Messidor-2 generalization and surface multi-visit retinal progression trends on `/dashboard`.
- [ ] **Managed Persistent Disk Mount (`/data`):** Attach persistent volume on container hosting when moving beyond ephemeral `/tmp/predictrx/private` scan storage.
