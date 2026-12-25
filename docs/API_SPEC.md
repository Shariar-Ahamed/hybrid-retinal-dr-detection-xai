# Formal API Specification — PredictRX Retina (`v1` REST & Core Python Contracts)

The live production API is served by [`backend/app/main.py`](../backend/app/main.py) and [`hf_api_entry.py`](../hf_api_entry.py) at **https://shariar-ahamed-retinarag-api.hf.space** (interactive OpenAPI docs at **`/docs`**), and consumed by the Next.js 16 frontend at **https://xai.shariarahamed.com/** through same-origin `/api/v1/*` rewrites (`frontend/next.config.ts`).

---

## Part A: Production FastAPI `/api/v1` Endpoints

### 1. System Readiness
- **`GET /api/v1/health`**
  - Returns overall status (`"ok"` or `"degraded"`), loaded CNN-CBAM checkpoints (`efficientnet_b0`, `densenet121`, `resnet50`), execution device (`cpu` safeguard on ZeroGPU), PostgreSQL connection state (`database.connected`), and private storage readiness (`ready_persistent` on mounted `/data` in `production`, or `ready_ephemeral` under `staging` / local).

### 2. Authentication, CSRF & RBAC (`/api/v1/auth/*`)
- **`GET /api/v1/auth/csrf`**: Issues non-HttpOnly `predictrx_csrf_token` cookie + JSON `{ "csrf_token": "..." }`.
- **`POST /api/v1/auth/register`**: Public self-registration (strictly assigns `patient` role) with password complexity validation; sets HttpOnly `predictrx_access_token` (15-min TTL, `Path=/api/v1`), `predictrx_refresh_token` (7-day TTL, `Path=/api/v1/auth`), and `predictrx_csrf_token`.
- **`POST /api/v1/auth/login`**: Verifies credentials, updates `last_login_at`, records audit log, and sets session cookies.
- **`POST /api/v1/auth/refresh`**: Requires `X-CSRF-Token`; rotates refresh token family & issues fresh access + CSRF tokens (automatically invoked by `frontend/src/lib/api/client.ts` on `401`).
- **`GET /api/v1/auth/me`** / **`POST /api/v1/auth/logout`**: Returns authenticated user + clinic memberships, or revokes refresh session and clears cookies.

### 3. Patient Management, Medical History & Consents (`/api/v1/patients/*`)
- **`GET / POST / PATCH /api/v1/patients/me/profile`**: 1:1 Patient onboarding profile (`PT-*` reference, demographics, emergency contact).
- **`GET / POST / DELETE /api/v1/patients/me/medical-history`**: Separates patient-reported vs clinician-verified clinical records (clinician-verified records cannot be modified by patients).
- **`GET / POST /api/v1/patients/me/consents`** & **`POST /api/v1/patients/me/consents/{consent_id}/withdraw`**: Versioned consent governance (`ai_screening`, `clinical_storage`, `clinic_sharing`, `research_use`).
- **Clinic Staff Scoped Routes:** `GET /api/v1/patients/clinic/{clinic_id}`, `POST .../associations`, `GET .../patients/{patient_id}` (RBAC enforced via `clinic_memberships`).

### 4. Unified Screening, Grad-CAM++, Dual RAG & Persistence (`/api/v1/analysis`, `/api/v1/scans`)
- **`POST /api/v1/analysis`** (`multipart/form-data`, requires `X-CSRF-Token` + auth when persisting/patient-scoped)
  - Form fields: `file` (PNG/JPG/JPEG/BMP/TIFF/WEBP up to 20 MB), `model_variant` (`efficientnet_b0 | densenet121 | resnet50`), `use_ben_graham`, `include_gradcam`, `top_k`, `icdr_filter`, `eye_side` (`OD` / `OS` / `OU`), `clinical_question` (optional), `patient_id` (optional), `persist_scan`, `idempotency_key`.
  - Runs:
    1. Role + Active AI Screening / Clinical Storage Consent verification
    2. Pre-inference Fundus OOD & image quality validation (`422 validation_ood` / `validation_low_quality` on invalid inputs)
    3. Ben Graham `224x224` preprocessing + CNN-CBAM inference (`5` ICDR probabilities + `1280-D` pooled embedding)
    4. **Grad-CAM++** attribution on `cbam_refined_features` (original + heatmap + blended overlay data URLs)
    5. **408-case IDRiD Visual FAISS (`IndexFlatIP`)** reference retrieval
    6. **Clinical Guideline RAG** (`BAAI/bge-small-en-v1.5` + `BM25` + optional `Gemini 2.5 Flash` synthesis over WHO/ICO/IDF/PMC corpus) when `clinical_question` is provided
    7. Persists scan, analysis, artifacts & audit event to PostgreSQL + private storage
- **`GET /api/v1/patients/me/scans`**, **`GET /api/v1/patients/{patient_id}/scans`**, **`GET /api/v1/analysis/{analysis_id}`**: Paginated persisted history and detailed authorized artifact retrieval.

### 5. Standalone RAG, Predict & ReportLab PDF (`/api/v1/predict`, `/api/v1/visual-rag/*`, `/api/v1/clinical-rag/*`, `/api/v1/reports/pdf`)
- **`POST /api/v1/clinical-rag/query`**: Standalone BGE + BM25 + optional Gemini clinical guideline query returning grounded answer, `answer_status`, citations, and retrieved chunks.
- **`POST /api/v1/visual-rag/search`**: Standalone 408-case FAISS nearest-neighbor retinal case search.
- **`POST /api/v1/reports/pdf`** (ad-hoc/session payload) & **`GET /api/v1/analysis/{analysis_id}/report.pdf`** (authenticated persisted scan): Compiles and streams a downloadable `application/pdf` clinical screening report via ReportLab.

---

## Part B: Core ML & Standalone Streamlit Pipeline Contracts (`src/`, `app/`)

- **`HybridDRPredictor.forward_with_embedding(x)`** (`src/models/hybrid_model.py`): Accepts `[B, 3, 224, 224]` ImageNet-normalized tensor; returns 5-class ICDR `logits` and L2-normalized embedding.
- **`app/knowledge_graph.py`**: Systemic risk scoring (`0–99` from grade + HbA1c + diabetes years + systolic BP), HITL escalation triggers (`confidence < 70.0%` or `grade >= 3` or fallback weights), and SVG Knowledge Graph rendering for the Streamlit workstation.
