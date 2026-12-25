<h1 align="center">👁️ Hybrid Explainable AI Framework for Automated Diabetic Retinopathy Detection and Severity Assessment from Retinal Fundus Images</h1>

## 🌐 Important Live Links

- **Live Clinical Platform (Custom Domain):** https://xai.shariarahamed.com/
- **Live Retinal Screening Workspace:** https://xai.shariarahamed.com/analyze
- **Live Clinical Knowledge Base (RAG):** https://xai.shariarahamed.com/knowledge-base
- **Live Next.js App (Vercel):** https://hybrid-retinal-dr-detection-xai.vercel.app/
- **Live FastAPI Backend API (Hugging Face):** https://shariar-ahamed-retinarag-api.hf.space
- **Interactive Swagger API Docs:** https://shariar-ahamed-retinarag-api.hf.space/docs
- **Backend Health Endpoint:** https://shariar-ahamed-retinarag-api.hf.space/api/v1/health
- **Carotid cIMT Marker Endpoint (POST):** https://shariar-ahamed-retinarag-api.hf.space/api/v1/carotid-marker
- **Hugging Face Space Repo:** https://huggingface.co/spaces/shariar-ahamed/retinarag-api
- **Live Streamlit App (Standalone):** https://hybrid-retinal-dr-detection-xai.streamlit.app/
- **GitHub Source Repository:** https://github.com/Shariar-Ahamed/hybrid-retinal-dr-detection-xai
- **APTOS 2019 Dataset (Kaggle):** https://www.kaggle.com/competitions/aptos2019-blindness-detection
- **China-Fundus-CIMT Dataset (Springer Nature / Figshare):** https://springernature.figshare.com/articles/dataset/High-resolution_fundus_images_for_ophthalmomics_and_early_cardiovascular_disease_prediction_China_Fundus_Carotid_Intima-Media_Thickness_dataset/27907056

| Service / Resource | Live URL | Purpose |
| :--- | :--- | :--- |
| **PredictRX Clinical UI (Custom Domain)** | https://xai.shariarahamed.com/ | Primary Next.js 16 + TypeScript + Tailwind clinical workstation |
| **Live Retinal Screening & Carotid View** | https://xai.shariarahamed.com/analyze | Upload retinal fundus scans for DR grading, Grad-CAM++, Dual RAG & Carotid marker |
| **Live Clinical Knowledge Base RAG** | https://xai.shariarahamed.com/knowledge-base | Direct WHO / ICO / IDF / PMC guideline Q&A (`BAAI/bge-small-en-v1.5` + `BM25`) |
| **Vercel Deployment URL** | https://hybrid-retinal-dr-detection-xai.vercel.app/ | Vercel hosting endpoint (redirects to custom domain) |
| **FastAPI v1 Inference & Auth API (HF Space)** | https://shariar-ahamed-retinarag-api.hf.space | PyTorch CBAM, Grad-CAM++, 408-case FAISS Visual RAG, Clinical RAG, Carotid cIMT, RBAC Auth & PostgreSQL backend |
| **Interactive Swagger API Docs** | https://shariar-ahamed-retinarag-api.hf.space/docs | Live OpenAPI endpoint explorer (`/api/v1/analysis`, `/api/v1/carotid-marker`, `/api/v1/clinical-rag/query`, `/api/v1/reports/pdf`) |
| **Backend Health Endpoint** | https://shariar-ahamed-retinarag-api.hf.space/api/v1/health | Real-time status of checkpoints, PostgreSQL, storage & device |
| **Hugging Face Space Repository** | https://huggingface.co/spaces/shariar-ahamed/retinarag-api | Hugging Face Gradio-mounted FastAPI Space (ZeroGPU compatible) |
| **Streamlit Workstation (Standalone)** | https://hybrid-retinal-dr-detection-xai.streamlit.app/ | All-in-one Python Streamlit clinical demo |
| **GitHub Source Repository** | https://github.com/Shariar-Ahamed/hybrid-retinal-dr-detection-xai | Active codebase (`main` auto-deploys `frontend/` to Vercel) |
| **APTOS 2019 Dataset (Kaggle)** | https://www.kaggle.com/competitions/aptos2019-blindness-detection | 5-stage ICDR retinal fundus benchmark dataset |
| **China-Fundus-CIMT Dataset (Figshare)** | https://springernature.figshare.com/articles/dataset/High-resolution_fundus_images_for_ophthalmomics_and_early_cardiovascular_disease_prediction_China_Fundus_Carotid_Intima-Media_Thickness_dataset/27907056 | High-resolution fundus + carotid intima-media thickness dataset (`DOI: 10.6084/m9.figshare.27907056`) |

<p align="center">
  <img src="https://img.shields.io/badge/Competition-AI%20Builders%20Congress-0ea5e9">
  <img src="https://img.shields.io/badge/Domain-HealthSphere%20AI-22c55e">
  <img src="https://img.shields.io/badge/Challenge-PredictRx-a855f7">
  <img src="https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-blue?logo=python&logoColor=white">
  <img src="https://img.shields.io/badge/PyTorch-2.0%2B-ee4c2c?logo=pytorch&logoColor=white">
  <img src="https://img.shields.io/badge/Vector%20DB-FAISS%20%2F%20Cosine%20Index-00a67e">
  <img src="https://img.shields.io/badge/XAI%20Engine-Dual%20RAG%20%2B%20Knowledge%20Graph-purple">
  <img src="https://img.shields.io/badge/Dataset-APTOS%202019%20(5%20ICDR%20Grades)-green">
  <img src="https://img.shields.io/badge/Privacy-Zero--PHI%20Audit%20%26%20Memory-teal">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg">
</p>

---

## 🎯 Problem & Proposed Solution

- **Problem:** Diabetic retinopathy (DR) can progress silently without obvious early symptoms. Delayed screening and limited access to ophthalmologists frequently lead to preventable vision impairment and irreversible blindness.
- **Proposed Solution:** An end-to-end **Hybrid CNN-CBAM + Grad-CAM++ + Dual Vector Database RAG & Consent-Governed Clinical Screening Platform (`PredictRX Retina`)** built with **Next.js 16 + TypeScript**, **FastAPI `/api/v1/*`**, **FAISS (408 IDRiD reference cases)**, **BGE+BM25 WHO/ICO/IDF Clinical RAG**, **PostgreSQL 16 + Alembic**, and **ReportLab PDF export**.

---

## 🏆 Key Platform Capabilities

| Pillar | What It Delivers |
| :--- | :--- |
| **Hybrid CNN-CBAM Vision** | Trains & runs **EfficientNet-B0 (`0.8766` QWK)**, **DenseNet121 (`0.8727` QWK)**, and **ResNet50 (`0.8588` QWK)** with Ben Graham `224×224` illumination normalization for 5-stage ICDR grading. |
| **Grad-CAM++ Visual Attribution** | Generates interactive `Side-by-Side`, `Overlay`, `Heatmap`, and `Original` explainability views directly from `cbam_refined_features` activations. |
| **408-Case Visual FAISS + Clinical RAG** | Combines a **408-case IDRiD FAISS `IndexFlatIP` Visual Vector DB (`1280-D`)** with a **`BAAI/bge-small-en-v1.5` + `BM25`** Clinical Guideline RAG engine (WHO, ICO, IDF, PMC + optional **Gemini 2.5 Flash**). |
| **RBAC, Patient Consent & PostgreSQL 16** | Cookie-based JWT + rotating refresh + CSRF auth (`backend/app/api/v1/auth.py`), automatic silent refresh/CSRF sync (`frontend/src/lib/api/client.ts`), versioned patient consents, medical history separation, and scan persistence across **14 Alembic-managed tables**. |
| **Responsible AI & Clinical PDF Reports** | Pre-inference Fundus OOD & quality gate (`validation_ood`), automatic **HITL Escalation** (`confidence < 70%` or `Grade >= 3`), and downloadable **ReportLab PDF** clinical screening reports. |

---

## 🧠 Production System Architecture

```mermaid
graph TD
    UI["Next.js 16 + TypeScript UI (Vercel)<br/>https://xai.shariarahamed.com/"] -->|"Same-Origin /api/v1/* Rewrites<br/>(next.config.ts + Auto Refresh/CSRF Sync)"| API["FastAPI v1 Backend (Hugging Face Space)<br/>https://shariar-ahamed-retinarag-api.hf.space"]
    API --> B["Fundus OOD & Quality Safeguard<br/>(Contrast, Foreground, R/B Ratio, Blur)"]
    B -- "Invalid / Non-Fundus" --> C["Block Inference & Alert Clinician"]
    B -- "Valid Fundus Scan" --> D["Retinal Preprocessing<br/>(Border Crop + Ben Graham 224x224)"]
    D --> E["Hybrid CNN-CBAM Backbone<br/>(EfficientNet-B0 / DenseNet121 / ResNet50)"]
    E --> F["Grad-CAM++ (cbam_refined_features) + 5-Stage ICDR Logits"]
    E --> H1["408-Case IDRiD Visual FAISS DB (1280-D)"]
    E --> H2["Clinical Guideline RAG (BGE + BM25 + Optional Gemini 2.5 Flash)"]
    F --> I["HITL Safeguards (<70% Conf or VTDR >= G3)"]
    H1 --> I
    H2 --> I
    API --> PG["Railway PostgreSQL 16 + Alembic (14 Tables)<br/>Auth, Consents, Patients, Scans, Analyses & Audit"]
    I --> K["ReportLab Clinical Screening PDF Export"]
```

---

## 📋 5-Stage ICDR Severity Grading & Triage Protocol

| ICDR Grade | Severity Stage | Clinical Triage Flag | Recommended Referral Window |
| :---: | :--- | :--- | :--- |
| **0** | **No DR** | Non-Referable (`Low Priority`) | 12–24 Months Routine Screening |
| **1** | **Mild NPDR** | Non-Referable (`Low-Moderate`) | 6–12 Months Ophthalmology Follow-Up |
| **2** | **Moderate NPDR** | **Referable DR (`Priority`)** | Within 3–6 Months (Dilated Exam + OCT) |
| **3** | **Severe NPDR** | **Vision-Threatening DR (`Urgent`)** | Within 2–4 Weeks (Retina Specialist) |
| **4** | **Proliferative DR (PDR)** | **Vision-Threatening DR (`Immediate`)** | Immediate / < 1 Week (Vitreoretinal Care) |

---

## 🔬 Key Technical Components

1. **Hybrid CNN + CBAM Architecture (`src/models/hybrid_model.py`, `backend/app/services/model_service.py`)**
   - Supports trained **EfficientNet-B0**, **DenseNet121**, and **ResNet50** backbones with sequential **CBAM Dual Attention** (`ChannelAttention` + `SpatialAttention`) and `Grad-CAM++` overlays (`gradcam_service.py`).

2. **Dual Vector Database & Clinical RAG Engine (`backend/app/services/`, `app/rag_engine.py`)**
   - **Pillar 1 — 408-Case Visual FAISS Vector DB (`visual_index_service.py`):** Indexes real `1280-D` IDRiD CBAM retinal representations (`visual.index`) for Top-K cosine similarity matching across all or filtered ICDR grades.
   - **Pillar 2 — Clinical Guideline RAG (`clinical_rag_service.py`):** Searches indexed **WHO**, **ICO**, **IDF**, and **PMC** ophthalmology documents via **`BAAI/bge-small-en-v1.5` + `BM25`**, with optional live **Gemini 2.5 Flash** grounded synthesis.

3. **Consent Governance, RBAC & Persistent Clinical Records (`backend/app/`)**
   - Manages **PostgreSQL 16 + Alembic** persistence (`14` tables), HttpOnly JWT + CSRF double-submit cookies, patient profiles (`PT-*`), medical history separation, versioned consents, and paginated scan history (`SCN-*`).
   - Next.js uses same-origin `/api/v1/*` rewrites (`frontend/next.config.ts`) plus silent `401` token refresh & `403` CSRF auto-recovery (`frontend/src/lib/api/client.ts`).

4. **Clinical PDF Reports (`backend/app/api/v1/reports.py`, `app/report_generator.py`)**
   - Generates structured **ReportLab** clinical DR triage PDFs with severity badges, side-by-side fundus & Grad-CAM++ visuals, safeguard notices, and citations.

5. **Experimental Carotid cIMT Risk Marker (`backend/app/api/v1/carotid.py`, `carotid_service.py`, `models/retina_cimt.pth`):**
   - Evaluates carotid artery wall thickening risk (`0–1` score, cut-off `0.5675`, retinal attention overlay) via `POST /api/v1/carotid-marker` alongside DR screening (`CarotidMarkerCard.tsx`), benchmarked on `411` held-out **China-Fundus-CIMT** patients (`Image AUC 0.785`, `Age+Sex AUC 0.833`).

6. **Standalone Streamlit Workstation (`app/app.py`)**
   - Maintained alongside the Next.js + FastAPI platform for standalone single-process demos, including an interactive **PredictRx SVG Knowledge Graph** (`app/knowledge_graph.py`).

---

## 📊 Datasets Used & Setup

### 1. APTOS 2019 Blindness Detection (DR Grading)
1. Download the dataset from Kaggle:  
   **https://www.kaggle.com/competitions/aptos2019-blindness-detection**
2. Extract `train.csv` and `train_images/` into `data/aptos2019/` (or mount in Google Colab / Kaggle).
3. Generate the stratified `data/metadata.csv`:
   ```bash
   python src/preprocess.py --aptos-dir data/aptos2019
   ```

### 2. IDRiD Disease Grading Corpus (Visual Vector DB)
- Pre-extracted `408` verified retinal reference cases (`CC BY 4.0`, `1280-D` CBAM embeddings) indexed in `backend/data/visual_index/visual.index`.

### 3. China-Fundus-CIMT Dataset (Experimental Carotid Risk Marker)
- **Dataset Source (Springer Nature / Figshare):**  
  **https://springernature.figshare.com/articles/dataset/High-resolution_fundus_images_for_ophthalmomics_and_early_cardiovascular_disease_prediction_China_Fundus_Carotid_Intima-Media_Thickness_dataset/27907056**  
  (`DOI: 10.6084/m9.figshare.27907056` — pre-trained checkpoint saved at `models/retina_cimt.pth` + calibration in `models/retina_cimt.json`).

---

## 📊 Empirical Validation Benchmarks (APTOS 2019 Blindness Detection)

Trained end-to-end with **Lossless Ben Graham illumination normalization**, 5-stage ICDR balanced cross-entropy, Adam optimizer (`lr=1e-4`), batch size 16, and checkpoint tracking on the 366-image stratified hold-out validation set:

| Model Architecture | Attention Module | Parameter Count | Embedding Dim | Hold-Out Val QWK | Hold-Out Val Accuracy | Macro F1-Score | Best Convergence Epoch | Benchmark Ranking |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Hybrid EfficientNet-B0** | CBAM (Channel + 7×7 Spatial) | **~4.0M** | `256-D L2-Norm` | **0.8766** | **80.87%** | **0.6880** | Epoch 16 / 20 | 🏆 **Top Performer** (Edge / Rural Screening) |
| **Hybrid DenseNet121** | CBAM (Channel + 7×7 Spatial) | **~7.0M** | `256-D L2-Norm` | **0.8727** | **78.14%** | **0.6281** | Epoch 12 / 20 (Early Stop 17) | 🥈 **Runner-Up** (Hospital Ophthalmology Desk) |
| **Hybrid ResNet50** | CBAM (Channel + 7×7 Spatial) | **~23.5M** | `256-D L2-Norm` | **0.8588** | **74.86%** | **0.5814** | Epoch 10 / 20 (Early Stop 15) | 🥉 **Verified Baseline** (Secondary Audit) |

> [!NOTE]
> All three hybrid architectures achieve **Quadratic Weighted Kappa (QWK) > 0.85**, meeting the strict criteria for clinical-grade diabetic retinopathy automated screening systems. **Hybrid EfficientNet-B0 + CBAM** achieves the optimal balance of highest QWK (**0.8766**), highest validation accuracy (**80.87%**), and smallest footprint (~4.0M parameters), enabling seamless offline edge inference.

---

## 🚀 Quick Start & Training

### 1. Environment Setup
```bash
python -m venv venv
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# macOS / Linux:
source venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Launch Locally (Team & Collaborator Guide)

#### Option A: Decoupled FastAPI v1 Backend + Next.js 16 Frontend (Recommended)
Open **two separate terminals** from the project root:

**Terminal 1 — FastAPI ML, Dual RAG, Auth & PostgreSQL Backend (Port `8000`):**
```bash
# Run PostgreSQL migrations (uses backend/.env or root .env DATABASE_URL)
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```
- Interactive Swagger API Docs: `http://localhost:8000/docs`

**Terminal 2 — Next.js 16 + TypeScript + Tailwind UI (Port `3000`):**
```bash
cd frontend
npm install
npm run dev
```
- Open UI at: `http://localhost:3000`
- *(Copy [`frontend/.env.example`](frontend/.env.example) to `frontend/.env.local` and set `NEXT_PUBLIC_API_BASE_URL` to `http://127.0.0.1:8000` locally or `https://shariar-ahamed-retinarag-api.hf.space` in Vercel.)*

#### Environment Variables Reference
| Variable | Scope | Required | Description |
| :--- | :--- | :---: | :--- |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend (`frontend/.env.local` / Vercel) | Optional | Backend API base URL (defaults to `http://127.0.0.1:8000`; set to `https://shariar-ahamed-retinarag-api.hf.space` in Vercel) |
| `DATABASE_URL` | Backend (`.env` / HF Secret) | Recommended | PostgreSQL 16 connection URI (Railway / Neon / Supabase) for Auth, Patients, Scans & Analyses |
| `AUTH_JWT_SECRET` | Backend (`.env` / HF Secret) | Required in Prod | ≥32-char cryptographic signing secret for HttpOnly JWT & CSRF tokens |
| `GEMINI_API_KEY` | Backend (`.env` / HF Secret) | Optional | Enables optional Gemini 2.5 Flash grounded synthesis; BGE+BM25 clinical retrieval runs deterministically when unset |
| `CORS_ORIGINS` | Backend (`.env` / HF Variable) | Optional | Comma-separated allowed origins (e.g. `https://xai.shariarahamed.com,https://hybrid-retinal-dr-detection-xai.vercel.app`) |
| `DEVICE` | Backend (`.env` / HF Variable) | Optional | `cpu` (enforced safely on HF ZeroGPU) or `auto` |

> [!TIP]
> **Collaborator Git Workflow:** Pull the latest `dev` or `main`, create a feature branch (`git checkout -b feat/your-task`), push to your branch, and open a Pull Request so the team lead can merge cleanly into `main` for automatic Vercel deployment.

#### Option B: Streamlit Clinical Workstation (Standalone)
```bash
streamlit run app/app.py
```

### 3. Train Hybrid CNN + CBAM Models (CLI)
```bash
# Train Hybrid EfficientNet-B0 + CBAM (Tracks Best Validation QWK)
python src/train.py --backbone efficientnet_b0 --epochs 20 --batch-size 16 --lr 0.0001

# Train Hybrid DenseNet121 + CBAM
python src/train.py --backbone densenet121 --epochs 20 --batch-size 16 --lr 0.0001

# Train Hybrid ResNet50 + CBAM
python src/train.py --backbone resnet50 --epochs 20 --batch-size 16 --lr 0.0001
```

You can also run end-to-end GPU training in Google Colab or Kaggle using the dedicated notebooks:
- [`notebooks/01_aptos2019_preprocessing.ipynb`](notebooks/01_aptos2019_preprocessing.ipynb)
- [`notebooks/02_hybrid_dr_efficientnet_b0.ipynb`](notebooks/02_hybrid_dr_efficientnet_b0.ipynb)
- [`notebooks/02_hybrid_dr_densenet121.ipynb`](notebooks/02_hybrid_dr_densenet121.ipynb)
- [`notebooks/02_hybrid_dr_resnet50.ipynb`](notebooks/02_hybrid_dr_resnet50.ipynb)

### 4. Run Automated Tests
```bash
# Backend API, RBAC, RAG, Database & Production Readiness Suite
python -m pytest backend/tests -v

# Core ML & Knowledge Graph Suite
python -m unittest discover -s tests -v

# Frontend Typecheck, Lint, Unit Tests & Production Build
cd frontend && npx tsc --noEmit && npm run lint && npm test && npm run build
```

---

## 📁 Repository Structure

```text
├── .github/workflows/ci.yml               # Automated Backend PostgreSQL + Next.js CI pipeline
├── .streamlit/config.toml                 # Dark clinical theme configuration
├── app/
│   ├── app.py                             # Standalone Streamlit clinical workstation
│   ├── knowledge_graph.py                 # PredictRx Knowledge Graph, CV Risk & Safeguards Engine
│   ├── rag_engine.py                      # Standalone Streamlit Dual RAG Engine
│   ├── report_generator.py                # ReportLab PDF triage report generator
│   └── style.css                          # Glassmorphic dark clinical UI stylesheet
├── backend/
│   ├── alembic/                           # PostgreSQL 16 schema migrations (Auth, Patients, Scans, Analyses)
│   ├── app/
│   │   ├── api/v1/                        # FastAPI routers (auth, patients, scans, analysis, rag, reports, health)
│   │   ├── core/                          # Settings, PostgreSQL/SSL engine & JWT/CSRF security
│   │   ├── models/                        # SQLAlchemy 2.0 ORM models
│   │   ├── repositories/                  # Data access repositories
│   │   ├── schemas/                       # Pydantic request/response contracts
│   │   └── services/                      # Inference, Grad-CAM++, Visual FAISS, Clinical RAG, RBAC & Storage
│   ├── data/
│   │   ├── clinical_guidelines/           # ICO, IDF, WHO & PMC ophthalmology guidelines
│   │   ├── clinical_index/                # BGE + BM25 indexed clinical chunks
│   │   └── visual_index/                  # 408-case FAISS IndexFlatIP retinal reference index
│   └── tests/                             # Comprehensive FastAPI & PostgreSQL pytest suite
├── docs/                                  # System architecture, PRD, API specs & verification guides
├── frontend/                              # Next.js 16 + TypeScript + Tailwind CSS Clinical Platform (Vercel)
│   ├── .env.example                       # Frontend NEXT_PUBLIC_API_BASE_URL template
│   ├── src/app/                           # Landing, Auth, Dashboard, Analyze, Patients, Scans, Reports, KB
│   ├── src/components/                    # Reusable clinical UI components & charts
│   ├── src/lib/api/                       # Typed FastAPI v1 API clients with CSRF & cookie auth
│   └── package.json
├── models/                                # Saved APTOS 2019 Hybrid CNN-CBAM .pth checkpoints
├── notebooks/                             # Colab/Kaggle training & preprocessing notebooks
├── src/
│   ├── models/hybrid_model.py             # HybridDRPredictor (CNN + CBAM, 5 classes + embedding)
│   ├── preprocess.py                      # Ben Graham / CLAHE preprocessing & metadata builder
│   └── train.py                           # CLI training script with QWK & class weighting
├── tests/test_framework.py                # Core ML, RAG & Knowledge Graph unit tests
├── hf_api_entry.py                        # Hugging Face Gradio-mounted FastAPI v1 entrypoint
├── Dockerfile                             # Container configuration for Hugging Face Spaces / Docker
├── packages.txt                           # Linux system deps for Streamlit Cloud / HF
├── requirements.txt                       # Unified Python dependencies
└── README.md                              # Project documentation & live deployment links
```

---

## ⚠️ Responsible AI & Medical Disclaimer

> [!WARNING]
> This platform is an AI-assisted **screening and triage decision-support prototype** developed for research and competition evaluation. It **does not** provide a definitive medical diagnosis. All predicted DR severity grades, Grad-CAM++ overlays, Visual/Clinical RAG outputs, and systemic risk flags must be reviewed and verified by a qualified ophthalmologist before any clinical action. Persistent clinical records in the production workspace require explicit patient consent under role-based access control, while the standalone Streamlit app operates in-memory only.

### License
Licensed under the **MIT License** — see [`LICENSE`](LICENSE).

