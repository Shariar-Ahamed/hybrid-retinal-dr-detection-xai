# PredictRX Retina — Prompt 13.3: Production Deployment Readiness Report
## Hugging Face Spaces + Railway PostgreSQL + Vercel

**Date:** 2026-12-18  
**Branch:** `dev` (not pushed; waiting for user review)  
**Target Backend Space:** `https://huggingface.co/spaces/shariar-ahamed/retinarag-api`  
**Target Live API URL:** `https://shariar-ahamed-retinarag-api.hf.space`

---

## Executive Readiness Matrix

| Area | Status | Notes |
|---|---|---|
| 1. Deployment Architecture & Codebase | **VERIFIED** | Modular FastAPI (`backend.app.main:app`), Next.js App Router (`frontend/`), and Railway PostgreSQL 16 via Public TCP Proxy |
| 2. Docker & Hugging Face Runtime (`Dockerfile`, `DEVICE=cpu`, `SPACE_ID`) | **VERIFIED** | Non-root UID `1000`, port `7860`, `DEVICE=cpu`, `SPACE_ID` safeguard, `.dockerignore` excludes secrets/frontend/tests/raw IDRiD |
| 3. Railway PostgreSQL Configuration & `DB_SSLMODE` | **READY FOR MANUAL CONFIGURATION** | `psycopg` v3 driver + `DB_SSLMODE` TLS support + `/api/v1/health` safe DB probe implemented; requires Railway Public TCP Proxy URL in HF Secrets |
| 4. Production Migration Strategy (`0001`–`0003`) | **VERIFIED** | Removed auto-migration from `Dockerfile` `CMD`; explicit operator pre-deployment procedure documented in `production-database-migration.md` |
| 5. Private Image & Artifact Storage Durability | **NOT IMPLEMENTED** (S3) / **BLOCKED** (HF Persistent `/data`) | `S3PrivateStoragePlaceholder` is not production-ready; standard HF container filesystem is ephemeral unless `/data` Persistent Storage or S3 (`boto3`) is configured |
| 6. Vercel ↔ Hugging Face Authentication & CORS | **VERIFIED** (Code Ready) / **READY FOR MANUAL CONFIGURATION** (Env Vars) | Fixed cross-site `AuthProvider` silent refresh when `document.cookie` cannot read `.hf.space` cookies; enforces `SameSite=none` + `Secure=true` + explicit `CORS_ORIGINS` (no `*`) |
| 7. Production Preflight Validator | **VERIFIED** | `backend/scripts/preflight_production.py` validates env, driver, `.railway.internal` rejection, JWT length, CORS, cookies, storage durability, and checkpoints without printing secrets |
| 8. Backend & Frontend Regression Suites | **VERIFIED** | `76` backend pytest tests passed (`0` failed); frontend `tsc`, `eslint`, `vitest` (`43` tests), `next build` (`18` routes) all passed (`0` errors) |

---

## 1. Deployment Architecture

- **Frontend:** Next.js 16 App Router hosted on **Vercel**, communicating directly with `NEXT_PUBLIC_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space` using `credentials: "include"` and `X-CSRF-Token`.
- **Backend:** FastAPI (`backend.app.main:app`) hosted on **Hugging Face Docker Spaces** (`retinarag-api`, port `7860`, `DEVICE=cpu`), serving `HybridDRPredictor`, `GradCAMService`, `ClinicalRAGService`, `VisualRAGService`, authentication/RBAC, patient management, and scan persistence.
- **Database:** **Railway PostgreSQL 16** accessed via Railway's **Public TCP Proxy URL** (`*.proxy.rlwy.net:<port>`), using SQLAlchemy 2.x + `psycopg` v3 (`postgresql+psycopg://`).

---

## 2. Docker & Hugging Face Runtime Readiness

- [Dockerfile](../../Dockerfile):
  - Uses `python:3.12-slim` with `libgl1` and `libglib2.0-0` for OpenCV headless + PyMuPDF.
  - Runs as non-root `user` (`UID 1000`), sets `ENV DEVICE=cpu` and `PORT=7860`, copies `src/`, `models/`, and `backend/`, creates `/home/user/app/backend/storage/private`, and starts `uvicorn backend.app.main:app --host 0.0.0.0 --port 7860`.
- [.dockerignore](../../.dockerignore):
  - Excludes `.git/`, `.github/`, `frontend/`, `node_modules/`, `backend/tests/`, `backend/storage/`, `backend/data/visual_reference/`, `.env*`, and `*.db`/`*.sqlite*`.
- **CPU / Startup Safeguard:**
  - `backend/app/core/config.py` (`_enforce_huggingface_cpu_safeguard`) forces `device = "cpu"` whenever `SPACE_ID` is set and `DEVICE == "auto"`.
  - `GET /api/v1/health` safely reports `model`, `device`, and sanitized `database` connectivity (`connected` / `unconfigured` / `unreachable`) without crashing or leaking connection URLs.
- **Model Checkpoints:** `models/best_dr_model_efficientnet_b0.pth`, `densenet121`, and `resnet50` are tracked via Git LFS; Hugging Face Space builds pull LFS weights automatically. Preflight verifies checkpoint file presence and size (`>= 1024` bytes).

---

## 3. Railway PostgreSQL Configuration Readiness

- `backend/app/core/database.py`:
  - `normalize_database_url()` converts `postgresql://` / `postgres://` to `postgresql+psycopg://`.
  - Supports `DB_SSLMODE` (e.g., `require`) via `connect_args["sslmode"]` when not already specified in the URL query string.
  - Credentials are masked via `sanitize_database_url()` in all engine logs.
- `backend/scripts/preflight_production.py` explicitly rejects `postgres.railway.internal` (which is unreachable from Hugging Face Spaces).

---

## 4. Migration Execution Strategy

- Automatic `alembic upgrade head` was **removed** from `Dockerfile` `CMD` to prevent concurrent container restart races and unsafe partial rollouts.
- Operators run migrations explicitly before deploying a new backend version, documented in [`backend/docs/production-database-migration.md`](production-database-migration.md):
  - `python -m alembic -c backend/alembic.ini upgrade head` against the Railway Public TCP Proxy URL.

---

## 5. Private Storage Durability Assessment

- **Current State:** `LocalPrivateStorage` works cleanly for local/CI development; `S3PrivateStoragePlaceholder` (`STORAGE_BACKEND=s3_private`) raises `StorageError` and is **NOT IMPLEMENTED** for production S3 yet.
- **Risk:** Standard Hugging Face Docker Space local disk is **ephemeral** across restarts and rebuilds.
- **Required Decision / Action (documented in [`backend/docs/production-private-storage.md`](production-private-storage.md)):**
  - Either attach **Hugging Face Persistent Storage** (`/data`) and set `PRIVATE_STORAGE_DIR=/data/predictrx/private` (`STORAGE_BACKEND=local_private`), **or** implement a real `boto3` S3-compatible private bucket adapter (AWS S3 / Cloudflare R2 / Backblaze B2) before storing durable clinical patient scans.

---

## 6. Authentication & CORS Readiness

- **Backend (`backend/app/core/config.py` + `backend/app/main.py`):**
  - `Settings` rejects wildcard `"*"` CORS origins when `allow_credentials=True`.
  - `Settings` enforces that `AUTH_COOKIE_SAMESITE=none` requires `AUTH_COOKIE_SECURE=true`.
  - `AUTH_JWT_SECRET` (`>= 32` chars) is strictly required when `ENVIRONMENT=production`.
  - Double-submit CSRF (`X-CSRF-Token`), refresh-token rotation, reuse detection, and logout revocation remain fully enforced.
- **Frontend (`frontend/src/components/auth/AuthProvider.tsx`):**
  - Fixed `resolveSessionSnapshot()` so that on `401` it invokes `refreshAuthSession(cookieCsrf, signal)` even when `readCsrfCookie()` returns `null` (as happens cross-site between Vercel and `.hf.space`), allowing `resolveCsrfToken()` to fetch the CSRF token from `GET /api/v1/auth/csrf` cleanly.

---

## 7. Environment Variables to Configure Manually

Full reference in [`backend/docs/HUGGINGFACE_RAILWAY_PRODUCTION_SETUP.md`](HUGGINGFACE_RAILWAY_PRODUCTION_SETUP.md):

- **Hugging Face Space Secrets:** `DATABASE_URL` (Railway Public TCP Proxy URL), `AUTH_JWT_SECRET` (`>= 32` chars), optional `GEMINI_API_KEY`.
- **Hugging Face Space Variables:** `ENVIRONMENT=production`, `DEVICE=cpu`, `DB_SSLMODE=require`, `CORS_ORIGINS=https://<your-vercel-domain>`, `AUTH_COOKIE_SAMESITE=none`, `AUTH_COOKIE_SECURE=true`, `STORAGE_BACKEND=local_private`, `PRIVATE_STORAGE_DIR=/data/predictrx/private`.
- **Vercel Environment Variables:** `NEXT_PUBLIC_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space`.

---

## 8. Regression Test Results (Run After Final Code Edits)

- **Backend (`python -m pytest backend/tests -v`):**
  - Exit code: **`0`** — **76 passed, 0 failed, 0 skipped, 1 warning** (`106.54s`), including [test_production_readiness.py](../../backend/tests/test_production_readiness.py) (`4` tests) and [test_health.py](../../backend/tests/test_health.py) (`4` tests).
- **Frontend (`frontend/`):**
  - `npx tsc --noEmit`: exit code **`0`** (`0` errors)
  - `npm run lint`: exit code **`0`** (`0` errors, `0` warnings)
  - `npm run test`: exit code **`0`** — **13 test files passed (13), 43 tests passed (43)** (`109.79s`)
  - `npm run build`: exit code **`0`** — `18/18` routes built (`42s`)

---

## 9. Remaining Blockers

1. **Private Storage Decision / Implementation:** Real S3-compatible adapter (`boto3`) is not yet implemented, and HF Persistent Storage (`/data`) is not yet attached.
2. **Manual Secrets & Migration Execution:** Railway Public TCP Proxy `DATABASE_URL`, `AUTH_JWT_SECRET`, and exact Vercel origin `CORS_ORIGINS` must be configured manually, and `alembic upgrade head` must be run against Railway PostgreSQL before opening production traffic.
3. **Live Smoke Verification Pending:** Actual Hugging Face Docker build + Vercel live end-to-end smoke check has not been executed yet (awaiting user approval to push and deploy).

---

## 10. Exact Deployment Steps (In Order)

1. **Rotate DB credentials if needed & obtain Railway Public URL:** Copy `DATABASE_PUBLIC_URL` (`postgresql+psycopg://...proxy.rlwy.net:<port>/railway`) from Railway PostgreSQL.
2. **Run Production Preflight (isolated shell, non-destructive):** Run `python backend/scripts/preflight_production.py` with target production env vars.
3. **Run Explicit Alembic Migration against Railway PostgreSQL:** Execute `python -m alembic -c backend/alembic.ini upgrade head` (`backend/docs/production-database-migration.md`) and verify `0003_scan_analysis_persistence (head)`.
4. **Configure Storage:** Attach HF Persistent Storage (`/data`) on `shariar-ahamed/retinarag-api` (or defer persistent patient scan uploads until S3 adapter is added).
5. **Configure Hugging Face Space Secrets & Variables** (`DATABASE_URL`, `AUTH_JWT_SECRET`, `ENVIRONMENT=production`, `DEVICE=cpu`, `DB_SSLMODE=require`, `CORS_ORIGINS`, `AUTH_COOKIE_SAMESITE=none`, `AUTH_COOKIE_SECURE=true`).
6. **Approve & Push Backend to GitHub / HF Space:** Push `dev` (and merge/sync to HF Space repo) so HF builds `Dockerfile` with Git LFS `.pth` weights.
7. **Verify Backend Health:** Check `GET https://shariar-ahamed-retinarag-api.hf.space/api/v1/health` reports `model.ready = true`, `device.resolved = "cpu"`, and `database.status = "connected"`.
8. **Configure Vercel & Deploy Frontend:** Set `NEXT_PUBLIC_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space` in Vercel and deploy; verify `/login`, `/register`, `/analyze`, and `/history` end-to-end.
