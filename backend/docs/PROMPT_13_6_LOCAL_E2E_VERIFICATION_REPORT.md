# Prompt 13.6 — Local End-to-End AI Prediction Verification Report

**Project:** PredictRX Retina — Hybrid Retinal Diabetic Retinopathy Detection with Explainable AI  
**Branch:** `dev`  
**Phase:** Prompt 13.6 (Local End-to-End AI Prediction Verification)

---

## 1. Exact Local Startup Commands & Environment

- **Backend (FastAPI on port `8000`):**
  - Working directory: `d:\Desktop\retina\hybrid-retinal-dr-detection-xai`
  - Command: `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`
  - Environment: Default development settings (`backend/.env` absent; `ENVIRONMENT=development`, `DEVICE=auto` resolved to `cpu`, `STORAGE_BACKEND=local_private`).
- **Frontend (Next.js on port `3000`):**
  - Working directory: `d:\Desktop\retina\hybrid-retinal-dr-detection-xai\frontend`
  - Environment file [`frontend/.env.local`](../../frontend/.env.local): `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`
  - Command: `npm run start` (after `npm run build`) or `npm run dev`
- **Local Health Verification (`GET http://127.0.0.1:8000/api/v1/health`):**
  - Returned HTTP `200`, `status: "ok"`, `model.ready: true` (`active_variant: "efficientnet_b0"`, all 3 variants `efficientnet_b0`, `densenet121`, `resnet50` available), `device.resolved: "cpu"`, `database.status: "unconfigured"`, `storage.status: "ready_ephemeral"`.

---

## 2. Sample Retinal Image & Real Prediction Verification

- **Authorized Sample Image Used:**
  - File: `backend/data/visual_reference/idrid/images/test/idrid_test_0039.jpg`
  - Metadata ([`backend/data/visual_reference/idrid/metadata.json`](../data/visual_reference/idrid/metadata.json)): `case_id: "IDRiD-TEST-0039"`, `split: "test"`, `icdr_grade: 2`, `image_width: 4288`, `image_height: 2848`.
- **Image Validation & OOD Rejection:**
  - `idrid_test_0039.jpg` passed all 6 validation checks (`image_decode`, `contrast_std`, `foreground_ratio`, `rgb_channel_diff`, `red_blue_ratio`, `laplacian_focus`; `std=50.36`, `fg_ratio=69.07`, `channel_diff=218.65`, `r_b_ratio=6.09`, `lap_var=279.61`).
  - Synthetic OOD test image (`512x512` solid blue `(20, 60, 220)` JPEG) was rejected by `POST /api/v1/analysis` with **HTTP `422`** (`code: "validation_low_quality"`, `"Image contrast is too flat to be a clinical retinal fundus photograph."`).
- **Actual CNN-CBAM Prediction (`POST /api/v1/analysis`, `efficientnet_b0` on CPU):**
  - `analysis_id`: `anl_09a9d80bc010` (`request_id: "req_fdbcdb8b092d"`, `status: "completed"`)
  - **Predicted ICDR Grade:** `2` (`Moderate NPDR`) — matches ground truth `icdr_grade: 2`
  - **Confidence:** `0.4797` (`47.97%`) with low-confidence HITL warning (`"Low model confidence (48.0% < 70%). Human-in-the-loop specialist review is strongly recommended."`)
  - **5-Stage Probabilities:**
    - Grade 0 (`No DR`): `0.007997` (`0.8%`)
    - Grade 1 (`Mild NPDR`): `0.018542` (`1.85%`)
    - Grade 2 (`Moderate NPDR`): `0.479742` (`47.97%`)
    - Grade 3 (`Severe NPDR`): `0.273805` (`27.38%`)
    - Grade 4 (`Proliferative DR`): `0.219915` (`21.99%`)

---

## 3. Explainability (Grad-CAM) & Dual-RAG Verification

- **Grad-CAM (`analysis.explainability`):**
  - `status: "completed"`, `target_class: 2` (`Moderate NPDR`), `target_layer: "cbam_refined_features (avgpool.input)"`, `activation_shape: [1280, 7, 7]`.
  - `heatmap_dimensions: 4288 x 2848`, `overlay_opacity: 0.45`.
  - Returned real Base64 PNG/data URLs (`heatmap_data_url` length `2,004,526` chars; `overlay_data_url` length `12,130,874` chars).
- **Visual RAG (`analysis.visual_retrieval`):**
  - `status: "completed"`, `total_reference_cases_searched: 408` (IDRiD reference gallery), `embedding_dimension: 1280`, `returned_count: 5`.
  - Top retrieved matches: `IDRiD-TRAIN-0341` (Grade 3, `0.64013`), `IDRiD-TRAIN-0351` (Grade 3, `0.639762`), `IDRiD-TRAIN-0407` (Grade 4, `0.625099`), `IDRiD-TRAIN-0363` (Grade 3, `0.607986`), `IDRiD-TRAIN-0352` (Grade 3, `0.603283`).
- **Clinical RAG (`analysis.clinical_evidence`):**
  - Query: `"What are the recommended referral and follow-up intervals for moderate non-proliferative diabetic retinopathy?"`
  - `status: "completed"`, `answer_status: "retrieval_only"`, `generation_mode: "extractive_retrieval_only"` (works cleanly without Gemini API key), `evidence_sufficient: true`, `total_indexed_chunks: 880`, `total_indexed_documents: 4`.
  - Returned 5 grounded citations from ICO / VISION 2020 (pp. 7, 8) and WHO DR Screening Short Guide (pp. 37, 81, 89).
  - **Abstention Test (`POST /api/v1/clinical-rag/query`):** Query `"What is the chemotherapy regimen for pancreatic adenocarcinoma?"` returned HTTP `200` with abstention message (`"Question terminology does not sufficiently align with the indexed diabetic retinopathy clinical corpus (term overlap=25%); abstaining to avoid unsupported extrapolation."`).

---

## 4. Actual Performance Measurements (CPU)

| Operation | Measured Latency |
|---|---|
| Cold `ModelService.load_model("efficientnet_b0")` (CPU) | `2,683.11 ms` |
| Cold first `POST /api/v1/analysis` request (includes lazy BGE/index warmup) | `18,961.07 ms` |
| Warm `POST /api/v1/analysis` end-to-end (`processing_duration_ms`) | `1,827.03 ms` |
| Image validation (`metadata.validation_duration_ms`) | `157.22 ms` |
| Prediction (`analysis.prediction.duration_ms`) | `1,286.50 ms` |
| Grad-CAM (`analysis.explainability.duration_ms`) | `1,286.40 ms` |
| Visual RAG (`analysis.visual_retrieval.duration_ms`) | `70.66 ms` |
| Clinical RAG (`analysis.clinical_evidence.duration_ms`) | `63.36 ms` |

---

## 5. Frontend, Browser & Local Database Status

- **Frontend HTTP & CORS Verification (`VERIFIED`):**
  - Next.js on `http://localhost:3000` served `/`, `/login`, and `/analyze` with HTTP `200`.
  - FastAPI CORS preflight `OPTIONS /api/v1/analysis` with `Origin: http://localhost:3000` returned HTTP `200`, `access-control-allow-origin: http://localhost:3000`, `access-control-allow-credentials: true`.
- **Interactive Browser UI Verification (`BLOCKED`):**
  - Invoked `browser` subagent could not connect to Chrome DevTools MCP (`Could not find DevToolsActivePort for chrome at C:\Users\Lenovo\AppData\Local\Google\Chrome\User Data\DevToolsActivePort (ENOENT)`).
  - As a result, live DOM interaction, interactive file upload in Chrome, and visual screenshot capture could not be executed in this environment. Frontend component/page behavior remains covered by the 43 Vitest tests (including `AnalyzePage.test.tsx` and `AnalysisResultPage.test.tsx`).
- **Local Database & Persistence (`UNAVAILABLE LOCALLY`):**
  - Local PostgreSQL service and `psql` CLI are not installed on this Windows host, and `DATABASE_URL` is unconfigured (`health.database.status: "unconfigured"`).
  - Therefore, live PostgreSQL-backed login/registration sessions, patient profile creation, consent recording, and persistent scan history (`/api/v1/auth/*`, `/api/v1/patients/*`, `/api/v1/scans/*`) were not executed against a local PostgreSQL instance during this check (previously verified in GitHub Actions PostgreSQL 16 CI Run `#50145607006`).

---

## 6. Regression Test Results

- **Backend:** `python -m pytest backend/tests -v` → Exit code `0` (**77 passed, 1 warning in 129.41s (0:02:09)**).
- **Frontend:**
  - `npx tsc --noEmit` → Exit code `0`
  - `npm run lint` → Exit code `0`
  - `npm run test` → Exit code `0` (**Test Files: 13 passed (13), Tests: 43 passed (43)**, `51.35s`)
  - `npm run build` → Exit code `0` (Next.js `16.5.1` Turbopack, `18/18` static pages generated)
