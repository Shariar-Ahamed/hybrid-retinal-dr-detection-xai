# RetinaRAG — Full Implementation Plan (Vercel Next.js Frontend + Hugging Face FastAPI Docker Backend)

> **Parent Concept:** [`vercel-deploy.md`](./vercel-deploy.md) · **API Contract Reference:** [`../docs/API_SPEC.md`](../docs/API_SPEC.md)  
> **Target Repository:** `Shariar-Ahamed/hybrid-retinal-dr-detection-xai`

---

## 1. Architecture Overview (Decoupled Production Split)

Heavy ML libraries (`PyTorch`, `Torchvision`, `OpenCV`, `FAISS`) plus the 3 trained `.pth` model checkpoints (`~147 MB`) exceed Vercel's serverless function size (`250 MB`) and timeout (`10s`) limits. Therefore, the system cleanly separates compute from presentation:

1. **ML Inference & RAG Backend → Hugging Face Spaces (`Docker SDK`, Free `CPU Basic`: 16 GB RAM, 2 vCPU)**
   - Hosts `api_server.py` (FastAPI + Uvicorn on Port `7860`)
   - Reuses existing project modules directly:
     - `src/models/hybrid_model.py` (`HybridDRPredictor`)
     - `src/preprocess.py` (`apply_ben_graham_preprocessing`, `crop_fundus_borders`)
     - `app/rag_engine.py` (`RetinalVisualVectorDB`, `ClinicalGuidelineRAGEngine`, `render_rag_visual_evidence_card`)
     - `app/knowledge_graph.py` (`DR_KNOWLEDGE_BASE`, `compute_systemic_risk_profile`, `evaluate_clinical_safeguards`, `render_knowledge_graph_svg`)
     - `app/report_generator.py` (`generate_pdf_report`)
     - `models/best_dr_model_*.pth` (`efficientnet_b0`, `densenet121`, `resnet50`)
2. **Custom Clinical UI → Vercel (`Next.js App Router + React + TypeScript + Tailwind CSS`)**
   - Lives in `frontend/` (`Root Directory = frontend` on Vercel).
   - Communicates via JSON / `multipart/form-data` REST calls (`NEXT_PUBLIC_API_BASE_URL`).
   - Preserves `app/app.py` (Streamlit Cloud) untouched as an independent live backup.

```text
[ User Browser (Clinician / Evaluator) ]
        │
        ▼
[ Vercel Frontend: frontend/ (Next.js + React + Tailwind CSS) ]
   ├── Silent /health Engine Pre-Warmer (Handles Cold Start)
   ├── Drag & Drop + 1-Click Sample Fundus Gallery
   ├── Before / After Split Slider (Original vs Ben Graham)
   ├── Live "What-If" Systemic Risk Simulator (HbA1c, BP, Years)
   ├── Interactive Knowledge Graph + Tab 2 RAG Q&A + Benchmarks
   └── Zero-PHI Browser Session Log & PDF Stream Downloader
        │
        │  REST API (fetch / FormData / CORS Enabled)
        ▼
[ Hugging Face Docker Space: api_server.py (FastAPI + Port 7860, 16 GB RAM) ]
   ├── Pre-Inference OOD & Laplacian Blur Gate
   ├── Hybrid CNN-CBAM Inference (256-D Embedding + 5 ICDR Logits)
   ├── Dual Vector DB RAG (Visual Cases + ICDR/ADA/PredictRx Guidelines)
   ├── Systemic Risk Engine & HITL Escalation Safeguards
   └── In-Memory ReportLab PDF Compiler (Zero-PHI)
```

---

## 2. Target Monorepo Directory Structure

```text
hybrid-retinal-dr-detection-xai/
├── api_server.py              # [NEW] FastAPI entrypoint with CORS, health, screen, qa, report-pdf
├── Dockerfile                 # [NEW] HF Spaces Docker container (Python 3.12-slim, UID 1000, Port 7860)
├── requirements-api.txt       # [NEW] Slim backend dependencies (fastapi, uvicorn, python-multipart, torch, etc.)
├── src/                       # [EXISTING] Model & preprocessing core
├── app/                       # [EXISTING] RAG engine, knowledge graph, PDF generator, Streamlit backup UI
├── models/                    # [EXISTING] Git LFS trained checkpoints (.pth)
├── frontend/                  # [NEW] Next.js + Tailwind CSS application for Vercel
│   ├── public/
│   │   └── samples/           # [NEW] 1-click sample fundus images (No DR, Moderate, Severe, OOD test)
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx       # Main Clinical Workstation
│   │   │   └── globals.css
│   │   ├── components/
│   │   │   ├── HeaderKPIs.tsx
│   │   │   ├── FundusCompareSlider.tsx
│   │   │   ├── ScreeningForm.tsx
│   │   │   ├── ResultsDashboard.tsx
│   │   │   ├── RiskSimulator.tsx
│   │   │   ├── VectorExplorerTab.tsx
│   │   │   └── BenchmarksTab.tsx
│   │   └── lib/
│   │       ├── api.ts         # Typed REST client calling NEXT_PUBLIC_API_BASE_URL
│   │       └── types.ts
│   ├── package.json
│   └── next.config.ts
└── docs/                      # Architecture, API specs, testing & compliance docs
```

---

## 3. Phase-by-Phase Execution Plan

### Phase 1: FastAPI Backend & Docker Setup (`api_server.py`, `Dockerfile`, `requirements-api.txt`)

1. **REST API Endpoints (`api_server.py`):**
   - `GET /health`
     - Returns `status: "ok"`, preloaded/cached backbones, vector DB backend (`FAISS IndexFlatIP` vs `NumPy`), and active safeguard thresholds.
   - `POST /api/screen` (`multipart/form-data`)
     - **Inputs:** `image`, `backbone` (`efficientnet_b0 | densenet121 | resnet50`), `use_ben_graham`, `rag_mode`, `top_k`, `hba1c`, `diabetes_years`, `systolic_bp`, `symptoms`, `gemini_api_key`.
     - **Processing:**
       1. Run `validate_retinal_fundus()` OOD & blur check (`422` structured error payload if rejected).
       2. Generate Ben Graham normalized preview (`base64 PNG`) + return alongside inference so the React frontend renders an interactive Before/After split slider.
       3. Run `HybridDRPredictor.forward_with_embedding()`.
       4. Query `RetinalVisualVectorDB` + `ClinicalGuidelineRAGEngine`, adapting emphasis dynamically based on `rag_mode` (`dual | guidelines | visual`).
       5. Compute `compute_systemic_risk_profile()`, `evaluate_clinical_safeguards()`, and `render_knowledge_graph_svg()`.
     - **Output:** Typed JSON response matching [`docs/API_SPEC.md`](../docs/API_SPEC.md).
   - `POST /api/qa` (`application/json`)
     - Standalone Vector DB clinician Q&A + Knowledge Graph SVG for Tab 2.
   - `POST /api/report-pdf` (`multipart/form-data`)
     - Compiles `generate_pdf_report()` purely in RAM (`io.BytesIO`) and streams `StreamingResponse(..., media_type="application/pdf")`.
2. **CORS & Memory Management:**
   - Enable `CORSMiddleware` allowing `http://localhost:3000` and `https://*.vercel.app` (configurable via `ALLOWED_ORIGINS` env var).
   - Preload `efficientnet_b0` (~18.5 MB) at FastAPI startup for immediate first-inference speed; lazy-load and cache `densenet121` (~30 MB) and `resnet50` (~98.6 MB) in memory (easily fits within HF Docker Space's 16 GB RAM).
3. **Docker Configuration (`Dockerfile`):**
   - Base: `python:3.12-slim`
   - System deps: `libgl1`, `libglib2.0-0` (for headless OpenCV)
   - Non-root user UID `1000` (`useradd -m -u 1000 user`) per Hugging Face Docker Space specification.
   - Command: `uvicorn api_server:app --host 0.0.0.0 --port 7860`

---

### Phase 2: Hugging Face Docker Space Deployment

> **Crucial Platform Constraint:** The previous HF Space (`ZeroGPU`) only supports Gradio SDK and cannot downgrade hardware without PRO. For Docker + FastAPI, create a **new Free `CPU Basic` Space** (`sdk: docker`, `app_port: 7860`), which includes **16 GB RAM + 2 vCPU** for free.

1. Create a new Space on Hugging Face (e.g., `shariar-ahamed/retinarag-api`) choosing **Docker** SDK (`Blank` template).
2. Add a Space-specific `README.md` (with `sdk: docker` and `app_port: 7860`) and push backend code + Git LFS `.pth` models to that HF Space remote.
3. Verify build logs complete cleanly and test live Swagger UI at:  
   `https://<username>-retinarag-api.hf.space/docs`

---

### Phase 3: Custom React / Next.js Frontend (`frontend/`)

Built with **Next.js (App Router) + TypeScript + Tailwind CSS + Lucide Icons**, keeping the **Dark Graphite Clinical Workstation** aesthetic (`#141517` background, `#181a1e` cards, `#23262d` borders, `#4f75ff` / `#38bdf8` clinical accents, semantic ICDR colors):

1. **Silent Engine Pre-Warmer:** Calls `GET /health` immediately on mount; shows live pill `⏳ Waking ML Engine (~20s)` during HF cold-start and flips to `● Engine Online (FAISS)` once ready.
2. **1-Click Sample Fundus Gallery:** 4 clickable preset scans (`No DR`, `Moderate NPDR`, `Severe NPDR`, `Invalid / Blur OOD Test`) under the drag-and-drop uploader so judges can test immediately without local medical images.
3. **Original vs. Ben Graham Split-Compare Lens:** Interactive horizontal slider over the scan allowing clinicians to compare raw fundus vs. Gaussian-normalized microvascular features + zoom toggle.
4. **Live "What-If" Systemic Risk Simulator:** Interactive `HbA1c`, `Diabetes Duration`, and `Systolic BP` sliders that recalculate risk score (`0–99`) and PredictRx alerts instantly on the client after screening.
5. **Dual Vector DB Evidence & RAG Mode Switching:** Displays matched `APTOS-REF-*` case cards, guideline chunk bars (`[ICDR-G*]`, `[PREDICTRX-MED-*]`), 5-stage probability bars, HITL Escalation banner (`<70%` or `Grade >= 3`), Interactive Knowledge Graph, Zero-PHI session log (browser memory only), and 1-click PDF export (`/api/report-pdf`).
6. **Vector Explorer Q&A (Tab 2) & Empirical Benchmarks (Tab 3):** Interactive clinical Q&A console + APTOS 2019 comparison table (`QWK 0.8766 / 0.8727 / 0.8588`).

---

### Phase 4: Vercel Deployment & Integration

1. Commit and push `api_server.py`, `Dockerfile`, `requirements-api.txt`, and `frontend/` to `Shariar-Ahamed/hybrid-retinal-dr-detection-xai` (`main`).
2. Import repository into **Vercel Dashboard**:
   - **Framework Preset:** `Next.js`
   - **Root Directory:** `frontend`
   - **Environment Variable:** `NEXT_PUBLIC_API_BASE_URL` = `https://<your-hf-space>.hf.space`
3. Deploy and verify end-to-end communication (CORS, image upload, PDF stream download).

---

### Phase 5: End-to-End Verification & Resubmission Sync

1. Run local Python test suite (`python -m unittest discover -s tests -v` → 11/11 passing) and Next.js production build check (`npm run build`).
2. Test live Vercel app across all cases: valid fundus across all 3 backbones, OOD blur/non-retinal block, Tab 2 RAG Q&A, optional Gemini API key flow, and Zero-PHI PDF download.
3. Update `README.md` and `docs/` with the live **Vercel URL** + **Hugging Face FastAPI URL** for final competition resubmission.
