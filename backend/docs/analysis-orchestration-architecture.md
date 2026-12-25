# PredictRX Retina — Unified Analysis Orchestration Architecture

## 1. Overview

`POST /api/v1/analysis` provides a single coordinated API endpoint orchestrated by `AnalysisOrchestrator` (`backend/app/services/analysis_orchestrator.py`) that replaces multi-request frontend orchestration with one validated, in-process execution workflow.

It reuses existing backend services directly without making internal HTTP requests:
1. `ImageValidationService` (`backend/app/services/image_validation_service.py`)
2. `ModelService` (`backend/app/services/model_service.py`)
3. `GradCAMService` (`backend/app/services/gradcam_service.py`)
4. `VisualRAGService` / `VisualEmbeddingService` / `VisualIndexService`
5. `ClinicalRAGService` (`backend/app/services/clinical_rag_service.py`, optional)

All five standalone endpoints remain active and unchanged:
- `GET /api/v1/health`
- `POST /api/v1/predict`
- `POST /api/v1/clinical-rag/query`
- `POST /api/v1/visual-rag/search`
- `POST /api/v1/analysis`

---

## 2. Orchestration Execution Sequence

```text
Upload (multipart/form-data)
  │
  ├─► 1. Parameter & Upload Validation (top_k, icdr_grade, opacity, target_class, question, format, <= max_upload_size_mb)
  │
  ├─► 2. Shared Quality & OOD Gate (executed ONCE)
  │        ImageValidationService.validate(raw_bytes) -> 400 (invalid) / 422 (low_quality | ood | dims < 32x32)
  │
  ├─► 3. Shared Decode & Preprocessing (executed ONCE)
  │        _decode_rgb_image(raw_bytes) + query_sha256
  │        ModelService.preprocess_for_inference(pil_image, use_ben_graham)
  │
  ├─► 4. Core Prediction + Grad-CAM Explainability
  │        ├─ Missing / corrupted checkpoint -> HTTP 503 (never returns partial/fake prediction)
  │        ├─ include_gradcam=True  -> GradCAMService.generate(...) in single forward+autograd pass
  │        │     └─ GradCAMError -> mark explainability="failed" & fallback to ModelService.predict(...)
  │        └─ include_gradcam=False -> ModelService.predict(...), explainability="skipped"
  │
  ├─► 5. Visual RAG Reference Search
  │        Reuses preprocessed input_tensor when variant & use_ben_graham match VisualEmbeddingService
  │        └─ Index missing/incompatible/error -> preserve prediction, mark visual_retrieval="failed"
  │
  ├─► 6. Optional Clinical RAG Evidence Retrieval
  │        ├─ clinical_question omitted (None) -> clinical_evidence.status="skipped"
  │        └─ clinical_question provided       -> ClinicalRAGService.query(...) with verified citations
  │              └─ Index unavailable/error    -> preserve other modules, mark clinical_evidence="failed"
  │
  └─► 7. Aggregate UnifiedAnalysisResponse (status = "completed" | "partial")
```

---

## 3. Shared Optimization & Safety Guarantees

- **Single Decode, Validation, and Preprocessing:** Large fundus uploads (e.g. `4288x2848` IDRiD JPEGs) are validated and EXIF-decoded once, and Ben Graham normalization (`224x224`) executes once via `ModelService.preprocess_for_inference`. When `model_variant == visual_embedding_variant` and `use_ben_graham == visual_use_ben_graham`, `VisualRAGService.search(..., precomputed_tensor=input_tensor)` skips redundant 12 MP preprocessing without altering numerical outputs.
- **Single Checkpoint Cache & Thread Safety:** `ModelService` caches checkpoints once per variant (`_models`) protected by per-variant `threading.Lock`; `GradCAMService` uses `torch.autograd.grad` and removes hooks in `finally`.
- **Strict Clinical Grounding:** Omitting `clinical_question` always yields `clinical_evidence.status="skipped"` (`reason="No clinical question supplied."`) rather than fabricating symptoms or diagnoses from `predicted_grade`. Visual similarity results carry explicit `clinical_restrictions` and never override model grading.
- **No Sensitive Exposure:** Local filesystem paths, checkpoint file locations, stack traces, API keys, and raw embedding vectors are omitted from responses.

---

## 4. Partial-Failure Contract

| Module Condition | HTTP Status | Overall `status` | Module State |
|---|---|---|---|
| Invalid format / empty / corrupt upload | `400` | — | Error response (`AnalysisErrorDetail`) |
| Oversized upload (`> max_upload_size_mb`) | `413` | — | Error response |
| Low quality / OOD / bad params / short question | `422` | — | Error response |
| Trained checkpoint missing or corrupted | `503` | — | Never returns fake predictions |
| All requested modules succeed (`clinical_question` omitted -> `skipped`) | `200` | `"completed"` | Requested modules `"completed"` |
| Core prediction succeeds, Grad-CAM fails (`GradCAMError`) | `200` | `"partial"` | `prediction="completed"`, `explainability="failed"` (`gradcam=null`) |
| Core prediction succeeds, Visual RAG index unavailable/incompatible | `200` | `"partial"` | `prediction="completed"`, `visual_retrieval="failed"` |
| Core prediction succeeds, Clinical RAG requested & unavailable | `200` | `"partial"` | `prediction="completed"`, `clinical_evidence="failed"` |
