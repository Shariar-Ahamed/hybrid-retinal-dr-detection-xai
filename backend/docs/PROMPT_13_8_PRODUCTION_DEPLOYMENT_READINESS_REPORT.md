# Prompt 13.8 — Production Deployment Readiness & Release Checklist

**Project:** PredictRX Retina — Hybrid Retinal Diabetic Retinopathy Detection with Explainable AI  
**Branch:** `dev`  
**Phase:** Prompt 13.8 (Production Deployment Readiness — Pre-Deployment Only)  
**Target Deployment:** Hugging Face Spaces (`https://huggingface.co/spaces/shariar-ahamed/retinarag-api`) + Railway PostgreSQL 16 (Public TCP Proxy) + Vercel (Next.js App Router)

---

## 1. Executive Recommendation

**Recommendation:** **READY FOR APPROVAL** (code, tests, migrations, storage gate, and checklists are verified; execution remains blocked only on manual operator actions and explicit user approval to configure secrets/storage, migrate Railway, push `dev`, and deploy).

---

## 2. Repository & Release State Audit

- **Git Branch:** `dev` (head commit `ea61dcc`: `chore: prepare Hugging Face Spaces Docker, CPU safeguard, and PostgreSQL CI verification docs`).
- **Working Tree State (preserved untouched):**
  - **Modified (`9`):** `Dockerfile`, `backend/.env.example`, `backend/app/api/v1/health.py`, `backend/app/core/config.py`, `backend/app/core/database.py`, `backend/app/schemas/health.py`, `backend/app/services/storage_service.py`, `frontend/src/app/(dashboard)/analyze/page.tsx`, `frontend/src/components/auth/AuthProvider.tsx`.
  - **Untracked (`10`):** `backend/docs/HUGGINGFACE_RAILWAY_PRODUCTION_SETUP.md`, `backend/docs/PROMPT_13_3_DEPLOYMENT_READINESS_REPORT.md` through `PROMPT_13_7_FINAL_LOCAL_VERIFICATION_REPORT.md`, `backend/docs/production-database-migration.md`, `backend/docs/production-private-storage.md`, `backend/scripts/preflight_production.py`, `backend/tests/test_production_readiness.py`.
- **Credential & `.env` Hygiene:** `git ls-files "*env*"` lists only `backend/.env.example` and `backend/alembic/env.py`. No `.env` or `.env.local` files are tracked or staged.
- **Git LFS Checkpoints (`git lfs ls-files`):**
  - `99402b23aa * models/best_dr_model_densenet121.pth`
  - `827804de64 * models/best_dr_model_efficientnet_b0.pth`
  - `d012777210 * models/best_dr_model_resnet50.pth`
- **Alembic Migration Chain:** `<base> -> 0001_foundational_auth -> 0002_patient_management -> 0003_scan_analysis_persistence (head)`.

---

## 3. Release Readiness Matrix

| Domain | Status | Evidence |
|---|---|---|
| Backend Automated Tests (`pytest`) | **PASSED (Local)** | `77 passed, 1 warning` (Prompt 13.7). |
| PostgreSQL 16 Schema & Persistence CI | **PASSED (CI)** | GitHub Actions Run `#50145607006` (`alembic` upgrade/downgrade/upgrade + `pytest`). |
| Frontend Checks (`tsc`, `lint`, `vitest`, `build`) | **PASSED (Local)** | `tsc` `0`, `eslint` `0`, `vitest` `13 files / 43 tests passed` (0 unhandled errors), `next build` `18/18` static pages. |
| Browser E2E Flow (Playwright + Chrome) | **PASSED (Local Stateless)** | Verified `/` → `/login` redirect, real `POST /api/v1/analysis` (`idrid_test_0039.jpg` → Grade 2 `Moderate NPDR`), Grad-CAM `4288x2848`, Visual RAG, Clinical RAG, and HTTP `422` OOD rejection. |
| Local Docker Build | **NOT VERIFIED** | `docker` CLI not installed on local Windows host. |
| HF Persistent `/data` Mount | **BLOCKED (Manual Operator Step)** | Must attach Hugging Face Persistent Storage before production boot. |
| Railway PostgreSQL Live Migration | **BLOCKED (Manual Operator Step)** | Requires operator backup + explicit `alembic upgrade head` via Public TCP Proxy. |
| Live Vercel ↔ HF Space Smoke Test | **BLOCKED (Post-Deploy)** | Executed after backend and frontend deployments are live. |

---

## 4. Hugging Face Space Deployment Readiness

Target: `https://huggingface.co/spaces/shariar-ahamed/retinarag-api` (`https://shariar-ahamed-retinarag-api.hf.space`)

- **Container & Runtime (`Dockerfile` + `.dockerignore`):**
  - Base image `python:3.12-slim` with `libgl1` and `libglib2.0-0` for OpenCV/PyMuPDF.
  - Runs as non-root `user` (`UID 1000`), `ENV DEVICE=cpu`, `PORT=7860`, startup command `uvicorn backend.app.main:app --host 0.0.0.0 --port 7860` (no automatic Alembic migration on startup).
  - `.dockerignore` excludes `.git/`, `.github/`, `frontend/`, `node_modules/`, `backend/tests/`, `backend/storage/`, `backend/data/visual_reference/`, `.env*`, and SQLite files.
  - All runtime imports match `backend/requirements.txt`; all 3 `.pth` checkpoints are copied into `/home/user/app/models` (requires Git LFS fetch during Space build).
- **Persistent Storage Gate (`PRIVATE_STORAGE_DIR=/data/predictrx/private`):**
  - `backend/app/services/storage_service.py` enforces that in `ENVIRONMENT=production`, `STORAGE_BACKEND=local_private` must resolve under `/data` **and** `/data` must be a genuinely mounted filesystem (`os.path.ismount` or distinct `st_dev`).
  - Creating `/data` as a plain directory inside the container image is rejected; ephemeral fallback is blocked in production (`preflight_production.py` rejects `--allow-ephemeral-storage` when `ENVIRONMENT=production`).
  - `S3PrivateStoragePlaceholder` (`STORAGE_BACKEND=s3_private`) is **not implemented** and raises an explicit unsupported error.
  - **Manual Operator Action:** Enable **Persistent Storage** in Hugging Face Space Settings (mounted at `/data`) before starting the production Space. Ensure UID `1000` has write access to `/data/predictrx/private`.
- **Health Endpoint (`/api/v1/health`):** Reports `model.ready`, `device.resolved`, `database.status` (`connected` vs `unconfigured`/error without leaking credentials), and `storage.ready` / `storage.durable` without exposing internal paths.

---

## 5. Railway PostgreSQL Migration Procedure (Operator Runbook)

1. **Backup First:** Create a manual snapshot/backup of the Railway PostgreSQL 16 database in the Railway dashboard before any schema change.
2. **Use Public TCP Proxy:** Copy Railway's `DATABASE_PUBLIC_URL` (Public TCP Proxy host/port), **not** `postgres.railway.internal`. Format:
   `postgresql+psycopg://<user>:<password>@<public-railway-host>:<port>/railway`
3. **Set Private Operator Shell Env (never commit or paste secrets into chat/logs):**
   - `DATABASE_URL` = `<Railway Public TCP Proxy URL>`
   - `DB_SSLMODE=require`
4. **Inspect Current Revision:**
   ```bash
   python -m alembic -c backend/alembic.ini current
   ```
5. **Run Explicit Upgrade:**
   ```bash
   python -m alembic -c backend/alembic.ini upgrade head
   ```
6. **Verify Head Revision (`0003_scan_analysis_persistence`):**
   ```bash
   python -m alembic -c backend/alembic.ini current
   ```
- **Prohibited Actions:** Never auto-run migrations on container startup, never run `alembic downgrade` on production, never drop tables, and never edit `alembic_version` manually.

---

## 6. Environment Configuration Checklists

### A. Hugging Face Space **Secrets** (never commit or log)
- `DATABASE_URL` — Railway Public TCP Proxy `postgresql+psycopg://...` URL
- `AUTH_JWT_SECRET` — Random secret ≥ 32 characters
- `GEMINI_API_KEY` — *(Optional)* Omit to run Clinical RAG in grounded `retrieval_only` mode

### B. Hugging Face Space **Variables**
- `ENVIRONMENT=production`
- `DEVICE=cpu`
- `DB_SSLMODE=require`
- `CORS_ORIGINS=<exact Vercel HTTPS origin(s), e.g. https://<your-app>.vercel.app>` (no wildcard `*` with credentials)
- `AUTH_COOKIE_SAMESITE=none`
- `AUTH_COOKIE_SECURE=true`
- `STORAGE_BACKEND=local_private`
- `PRIVATE_STORAGE_DIR=/data/predictrx/private`

### C. Vercel **Environment Variables**
- `NEXT_PUBLIC_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space`
- Confirm `frontend/src/lib/api/config.ts` and `AuthProvider` preserve `credentials: "include"` and `X-CSRF-Token` cross-site headers, and zero secrets appear in `NEXT_PUBLIC_*`.

---

## 7. Production Smoke-Test Plan (Post-Deployment, Synthetic/Test Data Only)

| # | Smoke Check | Pre-Verified Status | Requires Live Deploy / Infra |
|---|---|---|---|
| 1 | `GET /api/v1/health` (`model.ready=true`, `database.connected=true`, `storage.durable=true`) | Health schema verified locally | Live HF Space + Railway + `/data` mount |
| 2 | Durable storage preflight (`python backend/scripts/preflight_production.py`) | Unit-tested in `test_production_readiness.py` | Live HF Space + `/data` mount |
| 3 | User registration & login (`POST /api/v1/auth/register`, `/login`) | Verified in PG CI `#50145607006` | Live HF Space + Railway PG |
| 4 | Access/refresh token rotation & CSRF (`POST /api/v1/auth/refresh`) | Verified in PG CI `#50145607006` | Live HF Space + Vercel HTTPS cookies |
| 5 | Logout & session invalidation (`POST /api/v1/auth/logout`) | Verified in PG CI `#50145607006` | Live HF Space + Railway PG |
| 6 | Patient profile & consent grant/withdraw (`/api/v1/patients/*`) | Verified in PG CI `#50145607006` | Live HF Space + Railway PG |
| 7 | Real retinal image upload (`idrid_test_0039.jpg`) via Vercel `/analyze` | Verified locally via Playwright | Live Vercel + HF Space |
| 8 | Persistent AI analysis creation (`persist_scan=true`) | Verified in PG CI `#50145607006` | Live HF Space + Railway PG + `/data` |
| 9 | ICDR prediction & 5-stage probabilities | Verified locally & in CI | Live HF Space |
| 10 | Grad-CAM artifact retrieval | Verified locally & in CI | Live HF Space + `/data` |
| 11 | Visual RAG & Clinical RAG citations | Verified locally & in CI | Live HF Space |
| 12 | Patient scan history pagination (`/api/v1/scans/history`) | Verified in PG CI `#50145607006` | Live HF Space + Railway PG |
| 13 | Protected original-image & artifact retrieval (auth-gated) | Verified in PG CI `#50145607006` | Live HF Space + Railway PG + `/data` |
| 14 | Cross-patient / cross-clinic RBAC isolation (403/404 IDOR checks) | Verified in PG CI `#50145607006` | Live HF Space + Railway PG |
| 15 | Invalid/OOD image rejection (`422` without DB persistence) | Verified locally via Playwright & pytest | Live Vercel + HF Space |

---

## 8. Controlled Deployment Order & Rollback Guidance

1. **User Approval:** Obtain explicit approval to commit/push `dev` and proceed with deployment.
2. **Hugging Face Persistent Storage:** Attach `/data` persistent storage on `shariar-ahamed/retinarag-api`.
3. **Hugging Face Secrets & Variables:** Configure all Secrets and Variables listed in Section 6A–B.
4. **Railway Backup:** Take a manual Railway PostgreSQL snapshot.
5. **Railway Migration:** Run `alembic current`, `alembic upgrade head`, and verify `0003_scan_analysis_persistence`.
6. **Commit & Push (`dev` → remote / HF Space):** Only after approval; ensure Git LFS pushes all 3 `.pth` checkpoints.
7. **Deploy Hugging Face Space:** Build container and wait for `GET /api/v1/health` to report `status: "ok"`, `database.connected: true`, `storage.durable: true`.
8. **Deploy Vercel Frontend:** Set `NEXT_PUBLIC_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space` and deploy.
9. **Execute Production Smoke Tests:** Run Section 7 checks #1–15 using synthetic/test accounts and authorized sample IDRiD images only.

### Rollback Guidance
- **Application Code (HF Space / Vercel):** Roll back by redeploying the previous known-good Git commit or Space/Vercel deployment revision. Note that `/data/predictrx/private` files and Railway rows remain intact.
- **Database Schema (Railway PostgreSQL):** Do **not** use `alembic downgrade` as a routine production rollback (downgrading drops tables/columns and risks data loss). Because migrations `0001`–`0003` are additive, prefer forward-fix patches or, in a severe incident, restore from the pre-deployment Railway snapshot taken in Step 4 while the backend is paused.
