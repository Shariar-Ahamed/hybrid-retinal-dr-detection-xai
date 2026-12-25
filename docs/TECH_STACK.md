# Technology Stack — PredictRX Retina / RetinaRAG

## 1. Frontend & Browser Architecture (Vercel)

| Component | Technology | Role in Repository |
| :--- | :--- | :--- |
| **Framework & Language** | **Next.js 16.5.1** (App Router, Turbopack), **React 19**, **TypeScript 5** | Production clinical workstation (`frontend/`) hosted at **https://xai.shariarahamed.com/** (`18` compiled routes). |
| **Styling & UI** | **Tailwind CSS 4**, `lucide-react` | Responsive light clinical UI across Landing, Login/Register, Dashboard, Analyze, Analysis Result, Patients, History, Reports, and Knowledge Base. |
| **Same-Origin Proxy & Session Sync** | `frontend/next.config.ts` `rewrites()` + `frontend/src/lib/api/client.ts` | Proxies `/api/v1/*` through Vercel same-origin to bypass Hugging Face edge `OPTIONS` preflight stripping; includes single-flight `401` token refresh & `403` CSRF auto-recovery. |
| **Frontend Verification** | `Vitest 3`, `@testing-library/react`, `axe-core`, `ESLint` | `45` unit & accessibility tests across `13` test files (`npm test`). |

---

## 2. Backend API, Authentication & Database (Hugging Face + Railway)

| Component | Technology | Role in Repository |
| :--- | :--- | :--- |
| **API Framework & Entrypoint** | **FastAPI**, **Uvicorn**, **Gradio ASGI Mount** (`hf_api_entry.py`, `backend/app/main.py`) | Hosts all `/api/v1/*` endpoints at **https://shariar-ahamed-retinarag-api.hf.space** with startup prewarming to avoid Gradio's 5s timeout and `DEVICE=cpu` ZeroGPU safeguard. |
| **Relational Database & ORM** | **PostgreSQL 16 (Railway)**, **SQLAlchemy 2**, **Psycopg**, **Alembic** (`0001`–`0003`) | Stores Users, Refresh Tokens, Clinics, Clinic Memberships, Patient Profiles, Medical History, Consents, Scans, Analyses, Artifacts & Audit Logs across 14 tables (`sslmode=require`). |
| **Security & Auth** | HttpOnly **JWT** + Rotating Refresh Tokens + Double-Submit **CSRF** + **RBAC** | Protects clinical/patient endpoints, enforces clinic membership scopes and consent checks prior to persistent screening. |
| **PDF Generation** | **ReportLab** (`backend/app/api/v1/reports.py`, `app/report_generator.py`) | Generates downloadable clinical DR screening certificates cleanly in memory (`BytesIO`). |

---

## 3. Deep Learning, XAI & Dual Vector RAG

| Component | Technology | Role in Repository |
| :--- | :--- | :--- |
| **Deep Learning Vision** | **PyTorch** & **Torchvision** (`EfficientNet-B0`, `DenseNet121`, `ResNet50` + **CBAM**) | 5-stage ICDR grading (`QWK 0.8766` on `efficientnet_b0`), Ben Graham illumination preprocessing, and **Grad-CAM++** attribution (`cbam_refined_features`). |
| **Image OOD & Quality** | `opencv-python-headless` & `Pillow (PIL)` | Pre-inference validation gating contrast, foreground ratio, RGB spectrum (`R/B`), and Laplacian focus variance. |
| **Visual Vector DB** | **FAISS (`IndexFlatIP`)** (`backend/data/visual_index/visual.index`) | Indexes **408 verified IDRiD retinal reference cases** (`1280-D` CBAM pooled embeddings) for fast similarity matching. |
| **Clinical Guideline RAG** | **`BAAI/bge-small-en-v1.5`** + **BM25** + optional **Gemini 2.5 Flash** REST API | Hybrid dense-lexical retrieval over indexed WHO, ICO, IDF, and PMC ophthalmology guidelines (`backend/data/clinical_index/`). |
| **Standalone Alt UI** | **Streamlit** (`app/app.py`, `app/style.css`, `.streamlit/config.toml`) | All-in-one standalone demo hosted at **https://hybrid-retinal-dr-detection-xai.streamlit.app/** with interactive Knowledge Graph SVG. |
| **Large Artifacts** | **Git LFS** (`.gitattributes`: `*.pth`, `*.pdf`, `*.index`) | Tracks the 3 trained `.pth` model weights and pre-built clinical/visual index assets. |
