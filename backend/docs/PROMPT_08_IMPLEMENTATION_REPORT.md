# Prompt 08 — Final Implementation Report: Real Visual RAG & Retinal Image Similarity Search

## A. Existing Architecture Audit

Before Prompt 08:
- **Model & Embeddings (`src/models/hybrid_model.py`, `backend/app/services/model_service.py`):** `HybridDRPredictor` provides three trained checkpoints (`efficientnet_b0`, `densenet121`, `resnet50`), Ben Graham 224×224 preprocessing (`src/preprocess.py`), `ModelService.preprocess_for_inference`, thread locks, and strict checkpoint verification without ImageNet fallback.
- **Legacy Visual Vector Prototype (`app/rag_engine.py`):** `RetinalVisualVectorDB` held 10 hardcoded mock case dictionaries paired with **randomly generated centroids** (`rng.randn(5, 256)`) blended `0.82 * posterior_anchor + 0.18 * emb`, with no real retinal images indexed.
- **Validation & APIs:** `ImageValidationService` (`backend/app/services/image_validation_service.py`), `POST /api/v1/predict`, `GET /api/v1/health`, and `POST /api/v1/clinical-rag/query` were operational.
- **Missing Visual RAG Components:** No real retinal reference dataset, no `VisualEmbeddingService`, no persistent `VisualIndexService`, no `VisualRAGService`, and no `/api/v1/visual-rag/search` API.

---

## B. Dataset Audit

- **Local Baseline:** `data/` held only `.gitkeep` (0 retinal images); `frontend/public/samples/` held 3 UI placeholder `.svg` illustrations (`sample-mild.svg`, `sample-moderate.svg`, `sample-severe.svg`); Kaggle APTOS 2019 (`kaggle.json` / competition download) was not available in the environment.
- **Downloaded & Indexed Real Clinical Dataset:**
  - **Dataset:** IDRiD Disease Grading (*Indian Diabetic Retinopathy Image Dataset*, Porwal et al., 2018) via Hugging Face open-access mirror `amin-nejad/idrid-disease-grading`.
  - **License:** `CC BY 4.0` (Creative Commons Attribution 4.0 International).
  - **Total Extracted:** `516` high-resolution color retinal fundus JPEGs (`4288 x 2848` pixels), `train`: `413` (`0`: 134, `1`: 20, `2`: 136, `3`: 74, `4`: 49), `test`: `103` (`0`: 34, `1`: 5, `2`: 32, `3`: 19, `4`: 13).
  - **Duplicate Audit:** `510` unique SHA-256 hashes out of `516` images (`5` exact intra-train duplicates + `1` cross-split test duplicate matching a train image).
  - **Patient Identifiers:** Omitted / unavailable in IDRiD disease grading; anonymized IDs (`idrid_{split}_{idx:04d}`) used alongside leak-safe train/test split separation and SHA-256 deduplication.

---

## C. Embedding Architecture

Implemented in `backend/app/services/visual_embedding_service.py` (`VisualEmbeddingService`):
- **Architectural Choice (`cbam_pooled` 1280-D vs `penultimate_256d` 256-D):**
  Empirical comparison across all `516` real IDRiD images (`408` leak-safe train gallery vs `102` unseen test queries, `models/best_dr_model_efficientnet_b0.pth`):
  - `256-D` penultimate (`extract_embedding`): `Top1-SameGrade=0.392 | Recall@5=0.755 | P@5=0.402 | MRR@5=0.539 | Top1-Sim mean=0.814`
  - `1280-D` CBAM spatial-pooled (`_forward_cbam_pooled`, L2-normalized): `Top1-SameGrade=0.441 | Recall@5=0.833 | P@5=0.463 | MRR@5=0.596 | Top1-Sim mean=0.610`
  - **Decision:** Selected `cbam_pooled` (`1280-D`) as default because omitting the 256-D classification bottleneck retains fine morphological diversity and boosts `Recall@5` by `+7.8%`.
- **Preprocessing & Fingerprinting:** Reuses `ModelService.preprocess_for_inference(image, use_ben_graham=True)` (`224x224` Ben Graham + ImageNet normalization) and `ModelService.get_or_load_model(...)`. Computes deterministic `VisualEmbeddingFingerprint` (`variant`, `layer`, `version=1.0.0`, `dim=1280`, `res=224`, `prep=ben_graham_224`, `norm=l2`, `checkpoint_sha256[:16]`) -> `fingerprint_hash=abda77ccd743537fdbd5dbed`. Rejects NaN/Inf/zero-norm vectors and missing checkpoints cleanly.

---

## D. Indexing Pipeline

Implemented in `backend/app/services/visual_index_service.py` (`VisualIndexService`) and executed via `backend/scripts/build_visual_index.py`:
- Streams image validation (`ImageValidationService`), SHA-256 + `case_id` deduplication, and bounded batch embedding extraction (`batch_size=16`) to keep memory bounded on 12 MP fundus photos.
- **Built Real IDRiD Index (`backend/data/visual_index/`):**
  - `visual.index`: Binary `faiss.IndexFlatIP` (`408` vectors, `1280-D`, `2040.0 KB`)
  - `records.json`: Separate ordered `ReferenceCaseRecord` metadata (`246.9 KB`, omitting binary vectors and filesystem paths)
  - `index_manifest.json` & `dataset_manifest.json`: Provenance, version (`v1.0.0-abda77cc-408`), metric, license, and grade counts.
  - Build result: `total=408, added=408, dup_skipped=5, invalid_skipped=0, build_duration=237.209s`.
- Supports index reload with strict fingerprint verification (`IncompatibleVisualIndexError` on mismatch), incremental updates (`incremental=True`), and empty-directory handling (`VisualIndexNotReadyError`).

---

## E. Similarity Retrieval

Implemented in `backend/app/services/visual_rag_service.py` (`VisualRAGService`):
- Uses exact cosine similarity (`FAISS IndexFlatIP` over L2-normalized vectors) and cosine distance (`1.0 - cosine_similarity`).
- Thread-safe search via `threading.Lock`, expanded scan pool when `icdr_grade` filtering or SHA-256 exclusion is active, duplicate/self-match exclusion, and low-similarity threshold warning (`no_relevant_match`).
- Enforces mandatory clinical restrictions: retrieved cases are reference examples only (`visual-ref://idrid_disease_grading/IDRiD-TRAIN-xxxx`), never diagnostic confirmations or substitutes for ophthalmologist review.

---

## F. Visual RAG API

- **Endpoint:** `POST /api/v1/visual-rag/search` (`backend/app/api/v1/visual_rag.py`, `backend/app/schemas/visual_rag.py`, wired in `backend/app/main.py`).
- **Inputs (`multipart/form-data`):** `file` (image upload), `top_k` (`1..20`, default `5`), optional `icdr_grade` (`0..4`).
- **Response (`200 OK`):** `query_id`, `status`, `query_embedding_model`, `query_embedding_version`, `embedding_dimension`, `model_fingerprint`, `distance_metric`, `index_version`, `total_reference_cases_searched`, `requested_top_k`, `returned_count`, `no_relevant_match`, `validation`, `results`, `warnings`, `clinical_restrictions`, `processing_duration_ms`.
- **Error Responses:** `400` (`unsupported_format`, `empty_upload`, `invalid_image`), `413` (`payload_too_large`), `422` (`invalid_parameters`, `unsupported_filter`, `invalid_dimensions`, `validation_low_quality`, `validation_ood`), `503` (`visual_model_unavailable`, `visual_index_unavailable`, `visual_index_incompatible`), sanitized `500`.

---

## G. Evaluation

Executed `python backend/tests/evaluate_visual_rag.py` on the persisted IDRiD `train` FAISS index (`408` reference images, `1280-D`) using `102` unseen IDRiD `test` images (after excluding `1` cross-split SHA-256 duplicate):
- **Duplicate references returned across queries:** `0`
- **Top-1 Same-Grade Match:** `45/102` (`0.441`)
- **Recall@5 (Same-Grade):** `85/102` (`0.833`)
- **Mean Precision@5:** `0.463`
- **MRR@5:** `0.596`
- **Top-1 Cosine Similarity:** `min=0.460 | p25=0.577 | median=0.607 | mean=0.610 | max=0.801`
- **Per-Grade Recall@5 / Top-1 Breakdown:**
  - Grade 0 (`n=34`): `Top-1=0.529`, `Recall@5=0.882`
  - Grade 1 (`n=5`): `Top-1=0.000`, `Recall@5=0.000` (minority class: 20 train cases; tiny microaneurysms look visually close to Grade 0 at `224x224`)
  - Grade 2 (`n=32`): `Top-1=0.406`, `Recall@5=0.844`
  - Grade 3 (`n=18`): `Top-1=0.611`, `Recall@5=0.944`
  - Grade 4 (`n=13`): `Top-1=0.231`, `Recall@5=0.846`

---

## H. Testing

| Command | Result | Scope |
|---|---|---|
| `python -m compileall backend src` | Passed (`exit 0`) | All `backend/` and `src/` Python modules |
| `python -m pytest backend/tests -v` | Passed (`47 passed, 0 failed, 0 skipped`) | Visual Embedding (3), Visual Index (2), Visual RAG Service & API incl. real IDRiD test (4), plus Clinical RAG (13), Grad-CAM (6), Health (3), Image Validation (4), Model Service (5), Predict API (7) |
| `python -m unittest discover -s tests -v` | Passed (`11 tests OK`) | Existing legacy `tests/test_framework.py` |
| OpenAPI Path Check | Passed (`exit 0`) | Registered: `['/api/v1/health', '/api/v1/predict', '/api/v1/clinical-rag/query', '/api/v1/visual-rag/search', '/']` |

*(Note: After final code tests passed, only documentation files `backend/docs/visual-rag-architecture.md` and `backend/docs/PROMPT_08_IMPLEMENTATION_REPORT.md` were written.)*

---

## I. Performance

- **Index Build Time (408 IDRiD `4288x2848` images, CPU batch=16):** `237.209s`
- **Persisted Artifacts Size:** `visual.index` = `2040.0 KB`, `records.json` = `246.9 KB`
- **End-to-End Query Latency (`4288x2848` decode + Ben Graham `224x224` + `1280-D` embed + FAISS search on CPU, 102 queries):** `mean = 642.0 ms`, `median = 611.8 ms`, `p95 = 775.6 ms`

---

## J. Preservation Check

`git status -s` verified zero modifications to `frontend/`, `src/`, `models/*.pth`, `app/rag_engine.py`, `app/knowledge_graph.py`, `app.py`, `app_gradio.py`, `tests/test_framework.py`, and existing `/api/v1/health`, `/api/v1/predict`, and `/api/v1/clinical-rag/query` routes.

---

## K. Known Limitations

1. IDRiD contains `516` images without published per-patient IDs; train/test split separation plus exact SHA-256 cross-split deduplication prevents exact duplicate leakage, but multiple images from the same patient across splits cannot be ruled out solely from dataset metadata.
2. Mild NPDR (`Grade 1`) represents only 20/408 indexed gallery images and scored `0/5` Recall@5 against `102` unseen test scans due to focal microaneurysm subtlety at `224x224` resolution.
3. APTOS 2019, EyePACS, DDR, and Messidor-2 raw datasets are not downloaded locally; `POST /api/v1/visual-rag/search` returns logical reference IDs (`visual-ref://...`) rather than static image file URLs since no image-serving route was added in this phase.
4. Verified on CPU (`cuda=False` in the current environment); CUDA execution relies on `ModelService` device parity.

---

## L. Next Recommended Phase

**Prompt 09 — End-to-End Frontend-to-Backend API Integration**, connecting the Next.js `/analyze`, `/analysis/[id]`, and `/knowledge-base` pages to `GET /api/v1/health`, `POST /api/v1/predict`, `POST /api/v1/clinical-rag/query`, and `POST /api/v1/visual-rag/search`.
