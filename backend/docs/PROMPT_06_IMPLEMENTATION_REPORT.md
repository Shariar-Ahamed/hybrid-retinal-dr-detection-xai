# Prompt 06 — Final Implementation Report: Backend Grad-CAM Explainability & Prediction API

## A. Existing Backend Audit

Before implementing Prompt 06, the existing backend (`backend/`) from Prompt 02 already provided:
- `backend/app/main.py`: FastAPI `create_app()` factory with `lifespan` initialization, CORS configuration, root route (`/`), and `GET /api/v1/health`.
- `backend/app/core/config.py`: Pydantic `Settings` managing `model_dir`, `default_model_variant`, `device`, `cors_origins`, and `auto_load_model_on_startup`.
- `backend/app/services/model_service.py`: `ModelService` wrapping `HybridDRPredictor` across `efficientnet_b0`, `densenet121`, and `resnet50`, strictly refusing to fall back to untrained weights when checkpoints are missing/corrupted, plus Ben Graham / resize preprocessing.
- `backend/app/services/image_validation_service.py`: `ImageValidationService` classifying uploads into `"valid"`, `"low_quality"`, `"ood"`, and `"invalid"` via grayscale contrast std, foreground ratio, RGB channel difference, red/blue ratio, and green-channel Laplacian variance checks.
- Existing test coverage: `test_health.py`, `test_image_validation.py`, `test_model_service.py`, plus `tests/test_framework.py`.

**Gaps identified for Prompt 06:**
1. No `GradCAMService` existed for extracting spatial attributions and blended overlays from `HybridDRPredictor`.
2. No `POST /api/v1/predict` endpoint or request/response Pydantic schemas existed.
3. `ModelService` needed public helpers to return cached loaded models (`get_or_load_model`), preprocessed tensors (`preprocess_for_inference`), and per-variant synchronization locks (`get_model_lock`) so forward hooks remain thread-safe across concurrent requests.

---

## B. Architecture Changes

### Files Created
1. `backend/app/services/gradcam_service.py` — Implements `GradCAMService`, `GradCAMResult`, `GradCAMError`, and `TARGET_LAYER_NAME`. Computes spatial attribution heatmaps, normalized arrays, `COLORMAP_JET` heatmaps, opacity-configurable overlays, and Base64 PNG Data URLs.
2. `backend/app/schemas/predict.py` — Defines Pydantic v2 models: `ProbabilityItem`, `ImageDimensions`, `ValidationSummary`, `GradCAMPayload`, `ModelMetadataPayload`, `PredictResponse`, and `PredictErrorDetail`.
3. `backend/app/api/v1/predict.py` — Implements `POST /api/v1/predict` integrating bounded multipart reading, MIME/extension checks, OOD/quality validation gating, safe checkpoint loading, single-pass inference + Grad-CAM execution, HITL clinical warnings, and sanitized error responses.
4. `backend/docs/prediction-api.md` — Documents the `POST /api/v1/predict` request fields, ICDR grade mapping, HTTP error contract, and sample success/error JSON payloads.
5. `backend/tests/test_gradcam_service.py` — Unit and real-checkpoint tests covering heatmap sizing, `[0, 1]` normalization, overlay opacity extremes (`0.0` and `1.0`), target class override, `param.grad` isolation, and guaranteed hook cleanup on success and error.
6. `backend/tests/test_predict_api.py` — Integration tests via FastAPI `TestClient` covering real `efficientnet_b0` inference with/without Grad-CAM, `target_class` override, unsupported format (`400`), empty/corrupt files (`400`), oversized uploads (`413`), low-quality/OOD/small-dimension rejection (`422`), invalid parameters (`422`), unknown variant (`400`), and missing/corrupted checkpoints (`503`).
7. `backend/docs/PROMPT_06_IMPLEMENTATION_REPORT.md` — This implementation report.

### Files Modified
1. `backend/app/core/config.py` — Added `max_upload_size_mb: int = 20` and `default_gradcam_opacity: float = 0.45` to `Settings`.
2. `backend/app/services/model_service.py` — Added per-variant `self._model_locks` (`threading.Lock`), `get_or_load_model(variant, auto_load)`, `get_model_lock(variant)`, and `preprocess_for_inference(image, use_ben_graham)` while preserving `predict(...)` behavior.
3. `backend/app/main.py` — Imported `predict_router` and `GradCAMService`, attached `gradcam_service` to `application.state`, and mounted `predict_router` under `settings.api_v1_prefix` (`/api/v1`).

---

## C. Grad-CAM Implementation

- **Target Layer:** `cbam_refined_features (avgpool.input)` — captured via a forward hook on `model.avgpool` reading `inputs[0]`. Inside `HybridDRPredictor._forward_cbam_pooled`, this tensor is `feat_out = feat_ca * sa_weights` of shape `(B, C, 7, 7)` (`C = 1280` for `efficientnet_b0`, `1024` for `densenet121`, `2048` for `resnet50`).
- **Gradient Computation:** Uses `torch.autograd.grad(outputs=score, inputs=activation, retain_graph=False, create_graph=False)` instead of `.backward()`, ensuring shared `param.grad` buffers on cached models are never mutated.
- **Heatmap & Overlay Pipeline:**
  1. Global-average-pool channel gradients across `(H, W)` (`weights = grads.mean(dim=(2, 3), keepdim=True)`).
  2. Channel-weighted linear combination + ReLU + min-max normalization into `[0.0, 1.0]`.
  3. Bicubic resize (`cv2.INTER_CUBIC`) to match original uploaded `(width, height)`.
  4. Apply `cv2.COLORMAP_JET` (`heatmap_rgb`) and `cv2.addWeighted` blend (`overlay_rgb`) with `overlay_opacity` in `[0.0, 1.0]`.
  5. Encode both outputs as Base64 PNG Data URLs (`data:image/png;base64,...`).
- **Concurrency & Resource Safety:** Per-variant `threading.Lock` serializes hooked forward/grad passes so concurrent requests cannot mix captured activations; `try ... finally: hook_handle.remove()` guarantees hook cleanup even when exceptions occur.
- **Known Architectural Limitation:** Because `HybridDRPredictor` performs a multi-step CBAM spatial multiplication before `avgpool`, hooking `avgpool` input avoids PyTorch in-place `ReLU` backward hook conflicts inside backbone blocks across all three CNN architectures, at the spatial resolution of the final convolutional map (`7x7`) upsampled to original image resolution.

---

## D. Prediction API

- **Endpoint:** `POST /api/v1/predict` (`multipart/form-data`)
- **Parameters:** `file` (required), `model_variant`, `use_ben_graham` (`true`), `include_gradcam` (`true`), `overlay_opacity` (`0.45`), `target_class` (optional `0..4`).
- **Execution Workflow:**
  1. Validate `overlay_opacity` and `target_class` ranges (`422` on invalid input).
  2. Validate file extension and MIME type without trusting the filename on disk (`400` on unsupported type).
  3. Stream-read bounded chunks up to `max_upload_size_mb` (`413` if exceeded; `400` if empty).
  4. Validate requested `model_variant` (`400` on unsupported variant).
  5. Run `ImageValidationService.validate(raw_bytes)` (`400` on `"invalid"`, `422` on `"low_quality"` or `"ood"` — never reaches clinical inference).
  6. Decode EXIF-normalized RGB image and verify dimensions `>= 32x32` (`422` otherwise).
  7. Execute inference (and Grad-CAM in a single forward+autograd pass when `include_gradcam=True`, or `ModelService.predict` when `False`). Missing/corrupted checkpoints fail safely with `503`.
  8. Emit `PredictResponse` with 5-class probabilities (`grade`, `label`, `probability`, `percentage`), clinical review warnings (`confidence < 70%` or `grade >= 3`), runtime metadata, and processing duration (`ms`).

---

## E. Model Verification

- **Checkpoints Present:** Real checkpoints exist in `models/` for `efficientnet_b0`, `densenet121`, and `resnet50`.
- **Verified Runtime Execution (CPU):**
  - `GradCAMService` unit & real-checkpoint test (`test_real_checkpoint_gradcam_generation_if_available`) loaded `models/best_dr_model_efficientnet_b0.pth` on `cpu` and produced valid 5-class probabilities, `[1280, 7, 7]` CBAM activations, and `(240, 320)` heatmaps/overlays with zero leaked hooks.
  - `POST /api/v1/predict` integration tests verified real `efficientnet_b0` end-to-end HTTP inference both with Grad-CAM (`200 OK`, finite probabilities summing to `1.0` / `100%`, valid Base64 PNG Data URLs matching input `(280, 240)` dimensions) and without Grad-CAM (`gradcam: null`), plus `target_class=4` override.
  - Missing and corrupted checkpoint scenarios returned HTTP `503` (`model_not_ready` / `model_load_failed`) with no filesystem paths exposed.

---

## F. Validation and Error Handling

- **Invalid/Unsupported/Empty:** Returns `400` (`unsupported_format`, `empty_upload`, `unsupported_model_variant`, `invalid_image`).
- **Oversized Uploads:** Chunked bounded reader stops at limit and returns `413` (`payload_too_large`).
- **Low-Quality / OOD / Small Dimensions / Bad Params:** Returns `422` (`validation_low_quality`, `validation_ood`, `invalid_dimensions`, `invalid_parameters`) with full `ValidationSummary` metrics/thresholds attached; blocked from model inference.
- **Model Unavailable / Corrupt:** Returns `503` (`model_not_ready`, `model_load_failed`); never falls back to untrained weights.
- **Security Hygiene:** No stack traces, internal exception details, or server filesystem paths are returned to HTTP clients; temporary files are avoided (in-memory bounded decoding only), and `await file.close()` runs in `finally`.

---

## G. Testing Results

| Command | Result | Scope & Counts |
|---|---|---|
| `python -m compileall backend src` | Passed (exit `0`) | Syntax/bytecode compilation across `backend/` and `src/` |
| `python -m pytest backend/tests -v` | Passed (`25 passed, 0 failed, 0 skipped`, exit `0`) | `test_gradcam_service.py` (6), `test_health.py` (3), `test_image_validation.py` (4), `test_model_service.py` (5), `test_predict_api.py` (7) |
| `python -m unittest discover -s tests -v` | Passed (`11 tests OK`, exit `0`) | Existing `tests/test_framework.py` suite preserved |
| OpenAPI Route Inspection | Passed (exit `0`) | Confirmed registered paths: `['/api/v1/health', '/api/v1/predict', '/']` |

*(Note: After final Python tests passed, only Markdown documentation files `backend/docs/prediction-api.md` and `backend/docs/PROMPT_06_IMPLEMENTATION_REPORT.md` were updated/created.)*

---

## H. API Documentation

- Contract and sample JSON payloads documented in [prediction-api.md](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/backend/docs/prediction-api.md).

---

## I. Preservation Check

`git status -s` confirmed zero changes during Prompt 06 to:
- `frontend/` (Next.js frontend untouched)
- `src/` (`hybrid_model.py`, `preprocess.py`, `train.py` untouched)
- `models/*.pth` (all trained checkpoints untouched)
- `tests/test_framework.py` (untouched)
- `app.py` and `app_gradio.py` (untouched; pre-existing uncommitted `app/app.py` and `app/style.css` edits from earlier work were left preserved)

---

## J. Known Limitations

1. Inference was verified on `cpu` (`cuda=False` in the current environment); CUDA execution remains verified by design parity in `ModelService`/`GradCAMService` rather than live GPU execution here.
2. No Clinical RAG, Visual RAG, PDF report generation, JWT auth, or database persistence is wired into `/api/v1/predict` (strictly out of scope for Prompt 06).
3. Uploaded fundus scans in tests are synthetic retinal patterns constructed to pass OOD/quality heuristics (`test_gradcam_service.py`, `test_predict_api.py`) rather than real APTOS clinical photographs, so accuracy benchmarking against a clinical dataset was not run in this API phase.

---

## K. Next Recommended Phase

**Prompt 07 — Backend Clinical RAG & Visual Similar-Case Retrieval Service** (or connecting Next.js `/analyze` & `/analysis/[id]` to `GET /api/v1/health` and `POST /api/v1/predict` if frontend-backend integration precedes RAG upgrades).
