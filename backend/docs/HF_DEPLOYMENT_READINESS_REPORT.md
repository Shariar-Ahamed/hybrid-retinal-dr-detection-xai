# PredictRX Retina — Hugging Face Spaces & Online PostgreSQL Readiness Report

**Date:** 2026-12-18  
**Target Space:** `https://huggingface.co/spaces/shariar-ahamed/retinarag-api`  
**Target Live API Base URL:** `https://shariar-ahamed-retinarag-api.hf.space`

---

## 1. Completed Preparation & Safeguards

1. **ZeroGPU / CPU Safeguard (`backend/app/core/config.py`):**
   - Added `_enforce_huggingface_cpu_safeguard` in `Settings`: whenever `SPACE_ID` is present in the container environment and `DEVICE` is `"auto"`, `Settings.device` automatically resolves to `"cpu"` so startup never probes unavailable CUDA devices.
   - Verified via unit test `test_huggingface_space_safeguard_forces_cpu_when_auto` in `backend/tests/test_health.py`.
2. **Docker Configuration for Hugging Face Spaces (`Dockerfile` & `.dockerignore`):**
   - Created `Dockerfile` targeting `backend.app.main:app` on Python `3.12-slim`, non-root user `user` (`UID 1000`), `ENV DEVICE=cpu`, `PORT=7860`, writable private scan storage directory `/home/user/app/backend/storage/private`, automatic `alembic upgrade head` when `DATABASE_URL` is configured, and `uvicorn backend.app.main:app --host 0.0.0.0 --port 7860`.
   - Created `.dockerignore` excluding `frontend/`, `node_modules/`, `.git/`, `backend/tests/`, `backend/storage/`, `backend/data/visual_reference/`, `.env*`, and `*.db`/`*.sqlite*`.
3. **Frontend `.env.local` Cleanup:**
   - Removed the misplaced `DATABASE_URL` line from `frontend/.env.local` so only `NEXT_PUBLIC_API_BASE_URL` remains in frontend config.
4. **PostgreSQL 16 CI Verification Recorded (`backend/docs/PROMPT_13_1_POSTGRESQL_VERIFICATION_REPORT.md`):**
   - Recorded GitHub Actions Run `#50145607006` (`a5a8e2f` on `dev`) as **VERIFIED** across PostgreSQL 16 migrations, PostgreSQL persistence/security tests, full backend pytest suite, and all frontend checks.

---

## 2. Important Railway PostgreSQL Networking Note

- `postgres.railway.internal:5432` is **private to Railway's internal network** and cannot be reached from Hugging Face Spaces (`retinarag-api`) or a local workstation.
- For Hugging Face Spaces deployment, retrieve the **Public TCP Proxy URL** (`DATABASE_PUBLIC_URL`, formatted as `postgresql+psycopg://<user>:<password>@<public-railway-host>:<port>/railway`) from Railway PostgreSQL **Variables / Networking**.
- Never commit database passwords, `AUTH_JWT_SECRET`, or `GEMINI_API_KEY` into Git. Rotate any exposed credential in Railway if needed.

---

## 3. Required Hugging Face Space Secrets & Variables (Next Prompt Checklist)

Configure in **HF Space → Settings → Variables and secrets**:
- **Secret `DATABASE_URL`:** `postgresql+psycopg://<user>:<password>@<public-railway-host>:<port>/railway`
- **Secret `AUTH_JWT_SECRET`:** Random secret (>= 32 characters)
- **Variable `ENVIRONMENT`:** `production`
- **Variable `DEVICE`:** `cpu`
- **Variable `CORS_ORIGINS`:** `http://localhost:3000,<your-vercel-frontend-url>`
- **Variable `AUTH_COOKIE_SAMESITE`:** `none` *(required for cross-site Vercel <-> `.hf.space` HTTPS cookies)*
- **Variable `AUTH_COOKIE_SECURE`:** `true`

Configure in **Vercel Project → Environment Variables**:
- `NEXT_PUBLIC_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space`
