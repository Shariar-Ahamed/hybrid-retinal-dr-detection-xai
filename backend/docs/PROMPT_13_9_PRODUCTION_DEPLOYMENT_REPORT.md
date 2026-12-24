# Prompt 13.9 — Controlled Production Deployment & Final Smoke Testing Report

**Project:** PredictRX Retina  
**Branch:** `dev`  
**Targets:** Hugging Face Spaces (`https://huggingface.co/spaces/shariar-ahamed/retinarag-api`) + Railway PostgreSQL 16 (Public TCP Proxy) + Vercel (Next.js App Router)

---

## 1. Deployment Phase Status Summary

| Phase | Status | Summary |
|---|---|---|
| **Phase A** — Manual Infrastructure Readiness | **BLOCKED** | Operator confirmation and dashboard setup required for HF Persistent Storage (`/data`), HF Secrets/Variables, Railway backup & Public TCP Proxy URL, and Vercel env var. |
| **Phase B** — Final Repository Release Check | **COMPLETED (Audit)** / **PENDING APPROVAL (Commit & Push)** | Branch `dev`, 3 Git LFS checkpoints, Alembic head `0003_scan_analysis_persistence`, and zero tracked secrets verified; awaiting explicit approval to commit and push. |
| **Phase C** — Railway Migration | **BLOCKED / PENDING APPROVAL** | Blocked on Railway backup confirmation, private `DATABASE_URL` configuration, and explicit migration approval. |
| **Phase D** — Hugging Face Deployment | **BLOCKED / PENDING APPROVAL** | Blocked on Phase A, Phase B push, and Phase C migration. |
| **Phase E** — Vercel Deployment | **BLOCKED / PENDING APPROVAL** | Blocked on Phase D backend health & durable `/data` storage verification. |
| **Phase F** — Final Production Smoke Test (15 Checks) | **BLOCKED** | Blocked on Phase D and Phase E live deployments. |

---

## 2. Phase A — Manual Infrastructure Readiness & Dashboard Instructions

The following manual prerequisites must be completed by the operator (do **not** paste secrets into chat):

1. **Hugging Face Persistent Storage (`/data`):**
   - Open `https://huggingface.co/spaces/shariar-ahamed/retinarag-api/settings`.
   - Under **Persistent Storage**, attach a persistent disk mounted at `/data`.
2. **Hugging Face Secrets (Space Settings → Variables and secrets → New secret):**
   - `DATABASE_URL`: Railway **Public TCP Proxy** URL (`postgresql+psycopg://<user>:<password>@<public-railway-host>:<port>/railway`, **not** `postgres.railway.internal`).
   - `AUTH_JWT_SECRET`: Cryptographically random secret (≥ 32 characters).
   - `GEMINI_API_KEY`: *(Optional)* Omit if running Clinical RAG in grounded `retrieval_only` mode.
3. **Hugging Face Variables (Space Settings → Variables and secrets → New variable):**
   - `ENVIRONMENT=production`
   - `DEVICE=cpu`
   - `DB_SSLMODE=require`
   - `CORS_ORIGINS=<exact Vercel HTTPS origin, e.g. https://<your-app>.vercel.app>`
   - `AUTH_COOKIE_SAMESITE=none`
   - `AUTH_COOKIE_SECURE=true`
   - `STORAGE_BACKEND=local_private`
   - `PRIVATE_STORAGE_DIR=/data/predictrx/private`
4. **Railway PostgreSQL 16 Backup & Public TCP Proxy:**
   - In the Railway PostgreSQL service dashboard, take a manual **Backup / Snapshot** before running any migration.
   - Verify **Public Networking / TCP Proxy** is enabled and copy `DATABASE_PUBLIC_URL` privately into your local operator shell for Phase C (and into HF Secret `DATABASE_URL`).
5. **Vercel Production Environment Variable:**
   - In the Vercel project settings (**Environment Variables** for Production), set:
     `NEXT_PUBLIC_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space`

---

## 3. Phase B — Final Repository Release Check & Commit Plan

- **Branch:** `dev`
- **Tracked `*env*` files (`git ls-files "*env*"`):** Only `backend/.env.example` and `backend/alembic/env.py` (no `.env` or `.env.local` files tracked).
- **Alembic Head (`python -m alembic -c backend/alembic.ini heads`):** `0003_scan_analysis_persistence (head)`
- **Git LFS Checkpoints (`git lfs ls-files`):**
  - `99402b23aa * models/best_dr_model_densenet121.pth`
  - `827804de64 * models/best_dr_model_efficientnet_b0.pth`
  - `d012777210 * models/best_dr_model_resnet50.pth`

### Proposed Release Commit Plan (Pending Explicit User Approval)
- **Modified files (`9`):**
  - `Dockerfile`
  - `backend/.env.example`
  - `backend/app/api/v1/health.py`
  - `backend/app/core/config.py`
  - `backend/app/core/database.py`
  - `backend/app/schemas/health.py`
  - `backend/app/services/storage_service.py`
  - `frontend/src/app/(dashboard)/analyze/page.tsx`
  - `frontend/src/components/auth/AuthProvider.tsx`
- **New files (`12`):**
  - `backend/docs/HUGGINGFACE_RAILWAY_PRODUCTION_SETUP.md`
  - `backend/docs/PROMPT_13_3_DEPLOYMENT_READINESS_REPORT.md`
  - `backend/docs/PROMPT_13_4_STORAGE_READINESS_REPORT.md`
  - `backend/docs/PROMPT_13_5_RELEASE_CANDIDATE_REPORT.md`
  - `backend/docs/PROMPT_13_6_LOCAL_E2E_VERIFICATION_REPORT.md`
  - `backend/docs/PROMPT_13_7_FINAL_LOCAL_VERIFICATION_REPORT.md`
  - `backend/docs/PROMPT_13_8_PRODUCTION_DEPLOYMENT_READINESS_REPORT.md`
  - `backend/docs/PROMPT_13_9_PRODUCTION_DEPLOYMENT_REPORT.md`
  - `backend/docs/production-database-migration.md`
  - `backend/docs/production-private-storage.md`
  - `backend/scripts/preflight_production.py`
  - `backend/tests/test_production_readiness.py`
- **Proposed Commit Message:** `chore: finalize production storage gate, preflight, and deployment verification`

---

## 4. Phases C–F (Blocked / Pending Approval)

- **Phase C — Railway Migration (`BLOCKED / PENDING APPROVAL`):** Not executed. Requires operator confirmation of Railway backup, private `DATABASE_URL` + `DB_SSLMODE=require` in operator shell, and explicit approval to run `alembic current`, `alembic upgrade head`, and verify `0003_scan_analysis_persistence`.
- **Phase D — Hugging Face Deployment (`BLOCKED / PENDING APPROVAL`):** Not executed. Requires explicit approval to commit/push `dev` (with Git LFS checkpoints) and deploy the Docker Space, then verify `GET https://shariar-ahamed-retinarag-api.hf.space/api/v1/health` reports `status: "ok"`, `model.ready: true`, `database.connected: true`, and `storage.durable: true`.
- **Phase E — Vercel Deployment (`BLOCKED / PENDING APPROVAL`):** Not executed. Blocked until Phase D confirms durable `/data` storage and healthy backend.
- **Phase F — Final Production Smoke Test (`BLOCKED`):** All 15 production smoke checks remain pending live HF Space + Railway + Vercel deployment.
