# PredictRX Retina — Prompt 13.4: Persistent Storage Verification & Production Deployment Gate Report

**Date:** 2026-12-18  
**Branch:** `dev` (uncommitted/unpushed; waiting for user approval)  
**Target Hugging Face Space:** `https://huggingface.co/spaces/shariar-ahamed/retinarag-api`

---

## 1. Implementation Summary

### A. Persistent Mount & Storage Readiness (`backend/app/services/storage_service.py`)
- Added `StorageReadinessStatus`, `_is_public_static_path`, `_extract_persistent_mount_root`, `is_persistent_mount_active`, `_probe_directory_writable`, and `verify_storage_readiness()`.
- **Production Enforcement (`require_persistent_mount=True`):**
  - Rejects `STORAGE_BACKEND=s3_private` (`unsupported_s3_placeholder`) because `S3PrivateStoragePlaceholder` is not production-ready.
  - Rejects `PRIVATE_STORAGE_DIR` inside public/static directories (`unsafe_public_path`).
  - Requires `PRIVATE_STORAGE_DIR` to reside under `/data` (`invalid_production_path`).
  - Verifies `/data` is an **actual mounted filesystem** (`os.path.ismount` or differing `st_dev` from parent), never treating a plain mkdir `/data` directory as durable (`missing_persistent_mount`).
  - Verifies write/unlink permissions via an isolated `.write_probe_<uuid>` file without touching existing patient files (`not_writable`).
- **Development / CI Preservation:** Local dev/test continues using `LocalPrivateStorage` cleanly (`ready_ephemeral`).

### B. Sanitized Health & Readiness (`backend/app/schemas/health.py`, `backend/app/api/v1/health.py`)
- Added `StorageHealthStatus` (`backend`, `ready`, `durable`, `status`) to `HealthResponse` without exposing filesystem paths or credentials.
- In `ENVIRONMENT=production`, `GET /api/v1/health` reports `status="degraded"` if persistent durable storage is unavailable, while preserving existing non-production consumers.

### C. Production Preflight & `CORS_ORIGINS` Fix (`backend/scripts/preflight_production.py`, `backend/app/core/config.py`)
- Strengthened `preflight_production.py` to output `[PASS]` / `[WARN]` / `[BLOCKED]` / `[FAIL]`, enforce `DB_SSLMODE=require`, reject `postgres.railway.internal`, verify model checkpoints, reject `--allow-ephemeral-storage` when `ENVIRONMENT=production` (allowing it only for acknowledged `staging`/`test`), and redact all secrets/URLs.
- Fixed `CORS_ORIGINS` parsing in `Settings` using `Annotated[List[str], NoDecode]` so both comma-separated strings (HF Space Variables) and JSON arrays parse cleanly.

---

## 2. Changed & Created Files

- `backend/app/services/storage_service.py`
- `backend/app/schemas/health.py`
- `backend/app/api/v1/health.py`
- `backend/app/core/config.py`
- `backend/scripts/preflight_production.py`
- `backend/tests/test_production_readiness.py`
- `backend/docs/production-private-storage.md`
- `backend/docs/HUGGINGFACE_RAILWAY_PRODUCTION_SETUP.md`
- `backend/docs/PROMPT_13_4_STORAGE_READINESS_REPORT.md`

---

## 3. Verification Results (Run After Final Code Edit)

### Backend (`python -m pytest backend/tests -v`)
- **Exit Code:** `0`
- **Result:** **77 passed, 0 failed, 0 skipped, 1 warning** (`98.18s`)
- Includes `backend/tests/test_production_readiness.py` (`5` tests covering valid `/data` mount, missing `/data` mount, unmounted `/data` directory, read-only directory, invalid production path, public static path, unsupported S3 backend, staging `--allow-ephemeral-storage`, production override rejection, `/api/v1/health` DB vs storage status, and zero secret leakage).

### Frontend (`frontend/`)
1. `npx tsc --noEmit`: exit code **`0`** (`0` errors)
2. `npm run lint`: exit code **`0`** (`0` errors, `0` warnings)
3. `npm run test`: exit code **`0`** — **13 test files passed (13), 43 tests passed (43)** (`68.72s`)
4. `npm run build`: exit code **`0`** — `18/18` routes built (`34s`)

---

## 4. Remaining Blockers

1. **Hugging Face Persistent Storage Not Yet Attached:** `/data` Persistent Storage must be enabled in HF Space `shariar-ahamed/retinarag-api` settings (or a real `boto3` S3 adapter must be implemented in a future task) before production persistent scan uploads can pass preflight.
2. **Manual Secrets & Railway Migration:** `DATABASE_URL` (Railway Public TCP Proxy URL), `AUTH_JWT_SECRET`, `DB_SSLMODE=require`, `CORS_ORIGINS`, `AUTH_COOKIE_SAMESITE=none`, `AUTH_COOKIE_SECURE=true`, and `alembic upgrade head` must be applied manually.

---

## 5. Exact Manual Steps Before Deployment

1. Attach **Hugging Face Persistent Storage** (`/data`) on `shariar-ahamed/retinarag-api` (or defer persistent patient uploads if deploying stateless verification only).
2. Configure HF Space Secrets (`DATABASE_URL` with Railway Public TCP Proxy URL, `AUTH_JWT_SECRET`) and Variables (`ENVIRONMENT=production`, `DEVICE=cpu`, `DB_SSLMODE=require`, `CORS_ORIGINS=https://<your-vercel-app>`, `AUTH_COOKIE_SAMESITE=none`, `AUTH_COOKIE_SECURE=true`, `STORAGE_BACKEND=local_private`, `PRIVATE_STORAGE_DIR=/data/predictrx/private`).
3. Run `python backend/scripts/preflight_production.py` in an isolated shell with production env vars and confirm exit code `0`.
4. Run `python -m alembic -c backend/alembic.ini upgrade head` against Railway PostgreSQL.
5. Approve & push `dev`, rebuild HF Space, and verify `GET https://shariar-ahamed-retinarag-api.hf.space/api/v1/health` returns `status="ok"`, `storage.durable=true`, `database.status="connected"`.
