# Project Memory — Engineering & Deployment Decisions

This file records verified architectural facts, production deployment workarounds, and operational constraints for **PredictRX Retina** so future sessions do not re-discover solved problems.

---

## 1. Repository & Model Baselines
- **Checkpoints (Git LFS via `.gitattributes` `*.pth`):**
  - `models/best_dr_model_efficientnet_b0.pth` (~4.0M params, **Hold-Out QWK `0.8766`**, Val Acc `80.87%`, Macro F1 `0.6880`)
  - `models/best_dr_model_densenet121.pth` (~7.0M params, **Hold-Out QWK `0.8727`**, Val Acc `78.14%`, Macro F1 `0.6281`)
  - `models/best_dr_model_resnet50.pth` (~23.5M params, **Hold-Out QWK `0.8588`**, Val Acc `74.86%`, Macro F1 `0.5814`)
- **Vector Indexes (`backend/data/`):**
  - **Visual Index:** `408`-case IDRiD FAISS `IndexFlatIP` (`visual.index`, `1280-D` CBAM pooled embeddings).
  - **Clinical Index:** `BAAI/bge-small-en-v1.5` + `BM25` indexed chunks over WHO, ICO, IDF, and PMC ophthalmology guidelines.

---

## 2. Production Deployment Architecture & Key Solved Constraints
- **Frontend (Vercel — Next.js 16 + TypeScript):**
  - Live Custom Domain: `https://xai.shariarahamed.com/` (`frontend/` on `main`, `NEXT_PUBLIC_API_BASE_URL=https://shariar-ahamed-retinarag-api.hf.space`).
  - **HF Edge `OPTIONS` Preflight Workaround:** Hugging Face's `*.hf.space` edge proxy intercepts browser `OPTIONS` preflights and strips `Access-Control-Allow-Credentials: true`, causing browsers to block credentialed `fetch` calls. Solved permanently by proxying `/api/v1/:path*` cleanly through Next.js same-origin `rewrites()` in `frontend/next.config.ts` and `buildApiUrl()` in `frontend/src/lib/api/config.ts`.
  - **15-Minute JWT + Rotating CSRF Fix:** Because `predictrx_access_token` has a 15-minute TTL (`Max-Age=900`) and `/api/v1/auth/refresh` rotates `predictrx_csrf_token`, `frontend/src/lib/api/client.ts` performs single-flight auto-refresh on `401`, syncs rotated CSRF tokens to `AuthProvider` (`subscribeCsrfToken`), and retries `403 csrf_validation_failed` cleanly once.
- **Backend (Hugging Face Free Gradio/ZeroGPU Space — `shariar-ahamed/retinarag-api`):**
  - **Gradio 5s Startup Timeout Fix:** `gradio/http_server.py` enforces a 5-second uvicorn lifespan timeout. `hf_api_entry.py` calls `initialize_app_state(..., prewarm=True)` (running Railway PostgreSQL Alembic, loading EfficientNet-B0, BGE, and FAISS) *before* `demo.launch()`, leaving only shutdown cleanup in lifespan.
  - **ZeroGPU Safeguard:** `hf_api_entry.py` imports `spaces` prior to `torch` and registers `@spaces.GPU`, while `DEVICE=cpu` prevents CUDA init failures outside GPU leases.
  - **Free HF Storage Health Note:** Without paid `/data` persistent mount, `ENVIRONMENT=production` sets `storage.status="invalid_production_path"` on `/api/v1/health` (keeping `overall_status="degraded"` while still writing to `/tmp/predictrx/private` cleanly); setting `ENVIRONMENT=staging` with explicit CORS/cookie/JWT settings enables `"status": "ok"`.
- **Database (Railway PostgreSQL 16 + Alembic):**
  - Migrations `0001`–`0003` (`14` tables), SSL enforced (`sslmode=require`), advisory lock on startup migrations, `disable_existing_loggers=False` in `backend/alembic/env.py`.
- **Streamlit Community Cloud (Standalone Demo):**
  - Live URL: `https://hybrid-retinal-dr-detection-xai.streamlit.app/` (`app/app.py`), with Debian Bookworm `libglib-2.0`/`libgthread-2.0` preload hotfix.
