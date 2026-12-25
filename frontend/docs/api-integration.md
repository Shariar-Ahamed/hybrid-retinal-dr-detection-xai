# PredictRX Retina — Frontend–Backend API Integration Guide

## 1. Environment Configuration

### Frontend (`frontend/.env.local` & `frontend/.env.example`)

Configure the FastAPI base URL without hardcoding hostnames in components:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

- Resolved centrally in `frontend/src/lib/api/config.ts` via `getApiBaseUrl()`.
- Missing or non-`http(s)://` values raise `ApiConfigurationError` with a clear actionable message rather than silently falling back to a default URL or mock predictions.
- Trailing slashes are normalized automatically before constructing endpoint URLs.

### Backend CORS (`backend/app/core/config.py` & `backend/.env.example`)

Explicit development origins are configured without unrestricted wildcards:

- `http://localhost:3000`
- `http://127.0.0.1:3000`
- `http://localhost:8501`
- `http://127.0.0.1:8501`

Override in deployment via comma-separated `CORS_ORIGINS`.

---

## 2. Centralized API Client (`frontend/src/lib/api/`)

| Module | Responsibility |
|---|---|
| `config.ts` | Validates `NEXT_PUBLIC_API_BASE_URL`, builds URLs, defines `DEFAULT_API_TIMEOUT_MS` (`30000` ms) and `ANALYSIS_API_TIMEOUT_MS` (`120000` ms). |
| `client.ts` | `apiRequestJson<T>()` with `AbortController` timeout + external cancellation, safe JSON parsing, `ApiClientError`, and mapping of FastAPI error codes (`validation_ood`, `validation_low_quality`, `model_not_ready`, `payload_too_large`, etc.). |
| `types.ts` | TypeScript interfaces matching FastAPI Pydantic responses (`HealthResponse`, `UnifiedAnalysisResponse`, `ClinicalRagQueryResponse`). |
| `analysis.ts` | `fetchBackendHealth()`, `buildUnifiedAnalysisFormData()`, `submitUnifiedAnalysis()`, and `queryClinicalRag()`. Strict payload validation refuses incomplete analysis responses (`malformed_response`). |

---

## 3. Integrated Endpoints & Payload Contracts

### `GET /api/v1/health`
- Consumed by `/dashboard` and `/analyze` to report real backend connectivity, model readiness (`model.ready`), active/available variants, and compute device (`device.resolved`).

### `POST /api/v1/analysis`
Submitted as `multipart/form-data` **without** manually setting a `Content-Type` header so the browser attaches the correct multipart boundary.

| Form Field | Required | Mapping in `buildUnifiedAnalysisFormData` |
|---|---|---|
| `file` | Yes | Uploaded `File` binary + filename |
| `clinical_question` | No | Omitted when blank/whitespace; otherwise trimmed string |
| `top_k` | No | Stringified integer (3, 5, or 10 in `/analyze`) |
| `icdr_grade` | No | Omitted when `"ALL"` / `null`; otherwise `"0"`..`"4"` |
| `model_variant` | No | `"efficientnet_b0"`, `"densenet121"`, or `"resnet50"` |
| `use_ben_graham` | No | `"true"` / `"false"` |
| `include_gradcam` | No | `"true"` / `"false"` |
| `overlay_opacity` | No | Optional float string (`0.0`..`1.0`) |

### `POST /api/v1/clinical-rag/query`
Submitted as `application/json` (`question`, `top_k`, `include_sources`) from the follow-up query form inside `/analysis/[id]`, displaying grounded answers, `retrieval_only` excerpts, verified citations (`chunk_id`, `document_title`, `page_number`, `source_url`), or explicit `insufficient_evidence` abstentions.

---

## 4. State, Partial Failures & Session Storage

- **Request Lifecycle Phases (`/analyze`):** `idle`, `submitting`, `analyzing`, `completed`, `partial`, `failed`, `cancelled`. Double submission is guarded by `submittingLockRef`, and in-flight calls support abort via `Cancel`.
- **Partial Completion (`status === "partial"`):** Core ICDR prediction and confidence probabilities render normally while failed or skipped optional modules (`explainability`, `visual_retrieval`, `clinical_evidence`) show module-specific alerts or skipped badges.
- **Session Storage (`frontend/src/lib/real-analysis-store.ts`):**
  - Stores full `UnifiedAnalysisResponse` entries in in-memory `Map` (`memoryStore`) for SPA navigation.
  - Persists a compact copy to browser `sessionStorage` (`predictrx_real_analyses_v1`), stripping bulky Base64 Grad-CAM PNG strings (`heatmap_data_url`, `overlay_data_url`) when browser `sessionStorage` quota is exceeded.

---

## 5. Honest Separation from Demo/Unintegrated Pages

- **Connected to FastAPI:** `/analyze`, `/analysis/[id]` (for live request IDs), `/dashboard` (live `/api/v1/health` + current browser session analyses), `/history` (current browser session analyses).
- **Explicitly Separated Demonstration / Unimplemented Features:** `/patients`, `/reports`, `/knowledge-base`, seeded sample record `ANL-2041`, and SVG preview placeholders (`isSamplePlaceholder`) remain clearly labeled as UI demonstrations or session-only previews and are never mixed into real inference.

---

## 6. Local Verification Commands

Start FastAPI from the repository root and Next.js from `frontend/`:

```powershell
# Terminal 1 (Repository root)
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 (frontend/)
npm run dev -- -p 3000
```
