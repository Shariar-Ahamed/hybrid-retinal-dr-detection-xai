# PredictRX Retina — FastAPI Backend Foundation

Modular Python/FastAPI backend foundation for **PredictRX Retina** (`Hybrid Retinal DR Detection with Explainable AI`).  
This package reuses the existing `HybridDRPredictor` CNN-CBAM architecture (`src/models/hybrid_model.py`), Ben Graham preprocessing (`src/preprocess.py`), and trained APTOS 2019 checkpoints (`models/`).

---

## 1. Backend Architecture

```text
backend/
├── app/
│   ├── main.py                              # FastAPI initialization, CORS, lifespan, routers
│   ├── api/v1/
│   │   └── health.py                        # GET /api/v1/health readiness & device probe
│   ├── core/
│   │   └── config.py                        # Environment-driven Pydantic Settings
│   ├── schemas/
│   │   └── health.py                        # HealthResponse, ModelHealthStatus, DeviceHealthStatus
│   └── services/
│       ├── model_service.py                 # Safe HybridDRPredictor loader, cache, CPU/CUDA inference
│       └── image_validation_service.py      # Image decode, quality checks, and retinal OOD gate
├── tests/
│   ├── test_health.py                       # FastAPI & /api/v1/health tests
│   ├── test_model_service.py                # Checkpoint safety, caching, and CPU inference tests
│   └── test_image_validation.py             # Valid, invalid, corrupted, low-quality, and OOD tests
├── .env.example                             # Safe environment variable template
├── requirements.txt                         # Isolated backend-only dependencies
└── README.md
```

### Architecture Note
The FastAPI app lives under `backend/app/` while the existing Streamlit app (`app/`), Gradio entrypoints (`app.py`, `app_gradio.py`), and ML modules (`src/`, `models/`) stay at the repository root untouched. Running commands from the **repository root** allows clean imports of both `backend.app.*` and `src.*` without duplicating model or preprocessing code.

---

## 2. Installation (Backend Only)

From the repository root:

```bash
pip install -r backend/requirements.txt
```

`backend/requirements.txt` separates FastAPI/Pydantic backend dependencies from Streamlit/Gradio/Jupyter packages in the root `requirements.txt`.

---

## 3. Environment Configuration

Copy `backend/.env.example` to `backend/.env` (or `.env` at the repository root) and customize as needed:

```bash
cp backend/.env.example backend/.env
```

Supported environment variables (`backend/app/core/config.py`):

| Variable | Default | Description |
| :--- | :--- | :--- |
| `APP_NAME` | `PredictRX Retina API` | Service display name |
| `APP_VERSION` | `0.1.0` | API semantic version |
| `API_V1_PREFIX` | `/api/v1` | Versioned API route prefix |
| `ENVIRONMENT` | `development` | `development`, `staging`, `production`, or `test` |
| `MODEL_DIR` | `models` | Directory containing `best_dr_model_<variant>.pth` |
| `DEFAULT_MODEL_VARIANT` | `efficientnet_b0` | `efficientnet_b0`, `densenet121`, or `resnet50` |
| `DEVICE` | `auto` | `auto`, `cpu`, or `cuda` |
| `AUTO_LOAD_MODEL_ON_STARTUP` | `true` | Attempt loading default checkpoint on app startup |
| `CORS_ORIGINS` | `http://localhost:8501,http://127.0.0.1:8501` | Allowed CORS origins (comma-separated or JSON list) |

---

## 4. Running the FastAPI Server

Run from the **repository root** (`d:\Desktop\retina\hybrid-retinal-dr-detection-xai`):

```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive OpenAPI documentation is available at:
- Swagger UI: `http://localhost:8000/docs`
- Root info: `http://localhost:8000/`

---

## 5. Health Endpoint

`GET /api/v1/health`

Returns HTTP `200` even when checkpoints are unavailable so probes never crash startup:
- `status`: `"ok"` when the active model checkpoint is loaded and ready; `"degraded"` otherwise.
- `model.ready`: `true` only after strict `load_state_dict` succeeds.
- `model.status`: `"ready"`, `"uninitialized"`, `"missing_checkpoint"`, `"load_error"`, or `"device_error"`.
- `device`: Configured vs. resolved PyTorch device (`cpu` or `cuda`) and CUDA availability.

---

## 6. Model Checkpoints & Safety Guarantee

Supported variants inside `MODEL_DIR` (`models/`):
- `best_dr_model_efficientnet_b0.pth`
- `best_dr_model_densenet121.pth`
- `best_dr_model_resnet50.pth`

`ModelService` (`backend/app/services/model_service.py`) instantiates `HybridDRPredictor(..., pretrained=False)` and loads weights with `torch.load(..., weights_only=True)` + `strict=True`.  
If a checkpoint is missing or corrupted:
- It **never** falls back to ImageNet-pretrained or randomly initialized classification heads.
- `model.ready` remains `false`, and `predict()` raises `ModelNotReadyError` or `ModelLoadError`.

---

## 7. CPU / CUDA Behavior

- `DEVICE=auto`: Automatically selects `cuda` when `torch.cuda.is_available()` is `True`, otherwise `cpu`.
- `DEVICE=cpu`: Forces CPU execution.
- `DEVICE=cuda`: Requests CUDA explicitly; if unavailable on the host, records `device_error` in `ModelService` instead of silently failing open.
- Inference always runs with `model.eval()` inside `torch.inference_mode()`.

---

## 8. Running Backend & Existing Tests

From the **repository root**:

```bash
# Run backend tests (pytest)
pytest backend/tests -v

# Or with Python unittest
python -m unittest discover -s backend/tests -v

# Run original repository unit tests (must continue passing)
python -m unittest discover -s tests -v
```

---

## 9. Known Limitations (Phase 1 Scope)

- Prediction, Grad-CAM, upgraded Clinical RAG, Visual RAG, authentication, and database persistence are intentionally out of scope for this foundation step and will be implemented in subsequent phases.
- OOD/quality validation thresholds (`MIN_CONTRAST_STD=12.0`, `MIN_FOREGROUND_RATIO=0.15`, `MIN_RGB_CHANNEL_DIFF=8.0`, `MIN_RED_BLUE_RATIO=1.05`, `MIN_LAPLACIAN_VAR=4.0`) are preserved verbatim from `app/app.py` (while `src/preprocess.py` itself only contained border cropping, Ben Graham, CLAHE, and APTOS metadata generation).
