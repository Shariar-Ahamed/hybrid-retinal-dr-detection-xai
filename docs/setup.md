# Environment Setup & Deployment Guide — PredictRX Retina

## 1. Prerequisites
- **Python:** `3.10`, `3.11`, or `3.12` (recommended `3.12`)
- **Node.js & npm:** Node.js `20+` for the Next.js 16 frontend (`frontend/`)
- **Git & Git LFS:** Required to pull the 3 trained `.pth` checkpoints and binary index files (`git lfs pull`)
- **PostgreSQL 16** (or hosted Railway / Neon / Supabase connection URI via `DATABASE_URL`)

---

## 2. Local Installation & Verification

```bash
# 1. Clone repository with Git LFS checkpoints & indexes
git clone https://github.com/Shariar-Ahamed/hybrid-retinal-dr-detection-xai.git
cd hybrid-retinal-dr-detection-xai
git lfs pull

# 2. Create and activate Python virtual environment
python -m venv venv
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Linux / macOS:
source venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

Verify that all 3 checkpoints exist in `models/`:
- `models/best_dr_model_efficientnet_b0.pth`
- `models/best_dr_model_densenet121.pth`
- `models/best_dr_model_resnet50.pth`

---

## 3. Running Locally (Decoupled Production Stack)

Open **two separate terminals** from the repository root:

### Terminal 1 — FastAPI v1 Backend (Port `8000`)
```bash
# Copy backend/.env.example -> .env (set DATABASE_URL, AUTH_JWT_SECRET, optional GEMINI_API_KEY)
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```
- Swagger Docs: `http://127.0.0.1:8000/docs`
- Health Endpoint: `http://127.0.0.1:8000/api/v1/health`

### Terminal 2 — Next.js 16 Frontend (Port `3000`)
```bash
cd frontend
# Copy frontend/.env.example -> frontend/.env.local (NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000)
npm install
npm run dev
```
- Open UI at: `http://localhost:3000`

### Optional — Standalone Streamlit Workstation
```bash
streamlit run app/app.py
```

---

## 4. Production Deployment Architecture (Live)

1. **Vercel (`frontend/`, auto-deployed from `main`):**
   - **Live Custom Domain:** https://xai.shariarahamed.com/
   - **Framework Preset:** `Next.js` | **Root Directory:** `frontend`
   - **Environment Variable (`Config`):** `NEXT_PUBLIC_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space`
   - `frontend/next.config.ts` automatically configures `/api/v1/:path*` same-origin rewrites so browser requests avoid third-party `OPTIONS` preflight/cookie blocking on `.hf.space`.

2. **Hugging Face Free Gradio/ZeroGPU Space (`shariar-ahamed/retinarag-api`):**
   - **Live API:** https://shariar-ahamed-retinarag-api.hf.space (`/docs`)
   - **Entrypoint:** `app.py` synced from `hf_api_entry.py` (prewarms Alembic, models, and FAISS before `demo.launch()` to avoid Gradio's 5-second startup timeout).
   - **Secrets:** `DATABASE_URL` (Railway PostgreSQL 16 with `sslmode=require`), `AUTH_JWT_SECRET`, `GEMINI_API_KEY` (optional).
   - **Variables:** `DEVICE=cpu`, `DB_SSLMODE=require`, `DB_AUTO_INIT_ON_STARTUP=true`, `CORS_ORIGINS=https://xai.shariarahamed.com,https://hybrid-retinal-dr-detection-xai.vercel.app`, `AUTH_COOKIE_SAMESITE=none`, `AUTH_COOKIE_SECURE=true`, `PRIVATE_STORAGE_DIR=/tmp/predictrx/private` (set `ENVIRONMENT=staging` on free HF without mounted `/data` so `/api/v1/health` reports overall `"ok"`, or `production` for strict persistent-mount health gating).

3. **Streamlit Community Cloud (Standalone Demo):**
   - **Live URL:** https://hybrid-retinal-dr-detection-xai.streamlit.app/ (`main`, `app/app.py`).

---

## 5. Automated Test Suites

```bash
# Backend readiness & health suite
python -m pytest backend/tests/test_health.py backend/tests/test_deployment_preflight.py backend/tests/test_production_readiness.py -q

# Core ML, preprocessing & Knowledge Graph unit tests
python -m unittest discover -s tests -v

# Frontend TypeScript, ESLint, Vitest (45 tests) & Production Build
cd frontend && npx tsc --noEmit && npm run lint && npm test && npm run build
```
