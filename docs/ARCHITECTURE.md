# System Architecture — PredictRX Retina / RetinaRAG

> **Domain:** HealthSphere AI · **Challenge:** PredictRx · **Primary Live URL:** https://xai.shariarahamed.com/ · **Backend API:** https://shariar-ahamed-retinarag-api.hf.space/docs

## 1. Architectural Overview

**PredictRX Retina** is an end-to-end, decoupled clinical screening and triage platform for **5-Stage International Clinical Diabetic Retinopathy (ICDR)** grading, **Grad-CAM++ Visual Explainability**, **408-Case IDRiD Visual Vector Retrieval**, **Citation-Grounded Clinical Guideline RAG**, **Patient Consent & RBAC Governance**, and **ReportLab PDF Reporting**.

```mermaid
flowchart TD
    UI["Next.js 16 + TypeScript UI (Vercel)<br/>https://xai.shariarahamed.com/"] -->|"Same-Origin /api/v1/* Rewrites<br/>(next.config.ts + Auto Refresh/CSRF Sync)"| API["FastAPI v1 + Gradio Prewarmed ASGI (HF Space)<br/>https://shariar-ahamed-retinarag-api.hf.space"]
    API --> AUTH["JWT HttpOnly Cookies + Double-Submit CSRF + RBAC<br/>(Patient Consent & Clinic Access Control)"]
    API --> OOD["Pre-Inference OOD & Quality Gate<br/>(Contrast, Foreground, R/B Ratio, Blur)"]
    OOD -->|"Valid Fundus Scan"| PREP["Retinal Preprocessing<br/>(Border Crop + Ben Graham 224x224)"]
    PREP --> CNN["HybridDRPredictor (CNN + CBAM)<br/>(EfficientNet-B0 / DenseNet121 / ResNet50)"]
    CNN -->|"5-Stage ICDR Logits + 1280-D Features"| CAM["Grad-CAM++ on cbam_refined_features"]
    CNN --> VDB["408-Case Visual Vector DB (FAISS IndexFlatIP)<br/>(IDRiD Disease Grading Reference Cases)"]
    VDB --> CRAG["Clinical Guideline RAG (BGE + BM25 + Optional Gemini 2.5 Flash)<br/>(WHO / ICO / IDF / PMC Corpus)"]
    CRAG --> PDF["ReportLab Clinical PDF Export<br/>(/api/v1/reports/pdf & /api/v1/analysis/{id}/report.pdf)"]
    AUTH --> PG["PostgreSQL 16 + Alembic Migrations<br/>(14 Tables: Users, Patients, Consents, Scans, Analyses, Audit)"]
```

---

## 2. Repository & Module Topology

| Module / Directory | Core Responsibility |
| :--- | :--- |
| [`frontend/`](../frontend/package.json) | **Primary Production UI (Vercel):** Next.js 16 + TypeScript + Tailwind CSS (`18` built routes across Landing, Auth, Dashboard, Analyze, Analysis Result, Patients, History, Reports, Knowledge Base, Settings). Same-origin `/api/v1/*` rewrites in `next.config.ts` and automatic `401` token refresh + `403` CSRF recovery in `frontend/src/lib/api/client.ts`. |
| [`backend/app/`](../backend/app/main.py) | **Production FastAPI `/api/v1/*` Backend:** Auth/RBAC (`auth.py`), Patients & Consents (`patients.py`), Scans (`scans.py`), Unified Analysis (`analysis.py`), Standalone Predict/RAG (`predict.py`, `visual_rag.py`, `clinical_rag.py`), ReportLab PDF (`reports.py`), and Health (`health.py`). |
| [`backend/alembic/`](../backend/alembic/env.py) | **PostgreSQL 16 Schema & Migrations:** Revisions `0001`–`0003` managing 14 tables with SSL (`sslmode=require`), advisory startup locking, and PgBouncer/proxy compatibility. |
| [`backend/data/`](../backend/data/visual_index/index_manifest.json) | Pre-built **408-case IDRiD Visual FAISS Index** (`visual.index`) and indexed **WHO / ICO / IDF / PMC** clinical guideline corpus (`BGE + BM25`). |
| [`hf_api_entry.py`](../hf_api_entry.py) | **Hugging Face Free Space Entrypoint:** Imports `spaces` before `torch`, prewarms DB/models/FAISS before `demo.launch()` (avoiding Gradio's 5s startup timeout), enforces `DEVICE=cpu` safeguard under ZeroGPU, and mounts `/api/v1/*` routes cleanly. |
| [`src/models/hybrid_model.py`](../src/models/hybrid_model.py) | Implements `ChannelAttention`, `SpatialAttention (7x7)`, and `HybridDRPredictor` backbones (`efficientnet_b0`, `densenet121`, `resnet50`). |
| [`src/preprocess.py`](../src/preprocess.py) | Black camera-border cropping, Ben Graham illumination normalization (`224x224`), CLAHE, and APTOS 2019 stratified 80/10/10 split builder. |
| [`app/app.py`](../app/app.py) | **Standalone Streamlit Clinical Workstation:** All-in-one Python Streamlit demo deployed at `https://hybrid-retinal-dr-detection-xai.streamlit.app/` with interactive SVG Knowledge Graph (`app/knowledge_graph.py`). |
| [`backend/tests/`](../backend/tests/) & [`tests/`](../tests/) | Backend readiness/API pytest suite, core ML/RAG `unittest` suite (`tests/test_framework.py`), and frontend `vitest` suite (`45` tests across `13` files). |

---

## 3. Live Cloud Deployment Topology

| Layer | Host / Provider | Live URL / Detail |
| :--- | :--- | :--- |
| **Frontend UI + API Rewrite Proxy** | Vercel (`main` branch, `frontend/`) | https://xai.shariarahamed.com/ (redirects `hybrid-retinal-dr-detection-xai.vercel.app`) |
| **Backend ML, RAG & PDF API** | Hugging Face Spaces (`shariar-ahamed/retinarag-api`) | https://shariar-ahamed-retinarag-api.hf.space |
| **Managed Relational Database** | Railway PostgreSQL 16 | Persistent Users, Patients, Consents, Scans, Analyses & Audit Logs (`DATABASE_URL` secret) |
| **Standalone Streamlit Demo** | Streamlit Community Cloud | https://hybrid-retinal-dr-detection-xai.streamlit.app/ |

---

## 4. Empirical Hold-Out Benchmarks (APTOS 2019 — 366 Val Images)

| Hybrid Architecture | Parameters | Hold-Out Val QWK | Val Accuracy | Macro F1 | Best Convergence |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Hybrid EfficientNet-B0 + CBAM** | ~4.0M | **0.8766** | **80.87%** | **0.6880** | Epoch 16 / 20 |
| **Hybrid DenseNet121 + CBAM** | ~7.0M | **0.8727** | **78.14%** | **0.6281** | Early Stop 17 |
| **Hybrid ResNet50 + CBAM** | ~23.5M | **0.8588** | **74.86%** | **0.5814** | Early Stop 15 |
