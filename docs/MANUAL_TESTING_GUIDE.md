# Manual Testing & Live Showcase Verification Guide

Use this checklist to verify the **live decoupled Next.js + FastAPI + Railway PostgreSQL production site** (**https://xai.shariarahamed.com/**) as well as the standalone Streamlit app (**https://hybrid-retinal-dr-detection-xai.streamlit.app/**).

---

## 1. Automated Verification Commands

```bash
# Backend API & readiness tests
python -m pytest backend/tests/test_health.py backend/tests/test_deployment_preflight.py backend/tests/test_production_readiness.py -q

# Core ML & Knowledge Graph unit tests
python -m unittest discover -s tests -v

# Frontend checks (TypeScript, ESLint, 45 Vitest specs, 18 Next.js routes)
cd frontend && npx tsc --noEmit && npm run lint && npm test && npm run build
```

---

## 2. Live Production Smoke Checks (`https://xai.shariarahamed.com/`)

1. **Same-Origin Proxy & Health:**
   - Open `https://xai.shariarahamed.com/api/v1/health` → expect `200 OK` with `model.ready: true` (`efficientnet_b0`, `densenet121`, `resnet50`) and `database.connected: true`.
2. **Account Onboarding & Consent Flow:**
   - Visit `/register` → create a Patient account → confirm redirect to `/dashboard` with `FastAPI Backend Connected`.
   - Visit `/patients/me` → complete Patient Profile (`PT-*` reference generated).
   - Visit `/patients/me/consents` → grant **`AI Retinal Screening`** and **`Clinical Record Storage`** consent versions.
3. **OOD & Quality Gate (`Analyze Image` → `/analyze`):**
   - Upload a non-retinal image (e.g., handwritten notes, logo, grayscale/blurred image) → verify backend cleanly rejects inference without fabricating predictions.
4. **End-to-End Retinal Screening, Grad-CAM++, Dual RAG & PDF (`/analyze` → `/reports`):**
   - Upload a valid retinal fundus scan, select `Eye Laterality` (`OD` / `OS` / `OU`) and `Model Variant`, optionally enter a Clinical RAG question (e.g., *"What is the 4-2-1 rule and referral urgency for diabetic retinopathy?"*), and submit.
   - Verify:
     - 5-Stage ICDR prediction & class probability breakdown
     - HITL escalation banner whenever `confidence < 70%` or `grade >= 3`
     - Interactive **Grad-CAM++** (`Side-by-Side`, `Overlay`, `Heatmap`, `Original`) on `cbam_refined_features`
     - Top-K matches from the **408-case IDRiD Visual FAISS DB**
     - Citation-grounded **Clinical Guideline RAG** response (WHO / ICO / IDF / PMC)
   - Visit **`/history`** and **`/reports`** → download the generated **ReportLab PDF** clinical report and confirm valid formatting.
5. **Silent Session Refresh & CSRF Sync:**
   - Leave the tab open beyond the 15-minute access token TTL (`Max-Age=900`), then run another scan or profile load → verify `frontend/src/lib/api/client.ts` transparently calls `/api/v1/auth/refresh`, syncs the rotated `predictrx_csrf_token`, and completes without requiring manual re-login.
