# PredictRX Retina — Visual RAG & Retinal Similarity Architecture

## 1. Overview

The **Visual RAG** subsystem replaces the legacy prototype (`app/rag_engine.py`'s `RetinalVisualVectorDB`, which populated 10 mock cases using `rng.randn(5, 256)` synthetic centroids) with real retinal fundus image embedding extraction, persistent FAISS indexing, duplicate detection, and metadata-verified similarity retrieval inside `backend/app/`:

- `backend/app/services/visual_embedding_service.py` (`VisualEmbeddingService`)
- `backend/app/services/visual_index_service.py` (`VisualIndexService`, `ReferenceCaseRecord`)
- `backend/app/services/visual_rag_service.py` (`VisualRAGService`, `SimilarReferenceMatch`)
- `backend/app/schemas/visual_rag.py`
- `backend/app/api/v1/visual_rag.py` (`POST /api/v1/visual-rag/search`)
- `backend/scripts/build_visual_index.py` (offline/standalone index builder)

---

## 2. Dataset Audit & Licensing

### Available Local Repository Baseline (Pre-Prompt 08)
- `data/`: contained only `.gitkeep` (0 retinal images).
- `frontend/public/samples/`: contained 3 decorative SVG illustrations (`sample-mild.svg`, `sample-moderate.svg`, `sample-severe.svg`) unsuitable for visual embedding retrieval.
- Kaggle APTOS 2019 (`kaggle.json` / competition download): not present in this environment.

### Selected Open-Access Clinical Dataset
- **Dataset Name:** IDRiD Disease Grading (*Indian Diabetic Retinopathy Image Dataset*, Porwal et al., 2018)
- **Source:** Hugging Face Open-Access Mirror (`amin-nejad/idrid-disease-grading`) of the IEEE Dataport IDRiD benchmark (`https://huggingface.co/datasets/amin-nejad/idrid-disease-grading`)
- **License:** **`CC BY 4.0`** (Creative Commons Attribution 4.0 International)
- **Available Image Count:** `516` high-resolution color retinal fundus JPEGs (`4288 x 2848` px), split into `413 train` and `103 test` (`510` unique SHA-256 hashes; `5` intra-train duplicates + `1` cross-split duplicate).
- **Label Format:** Ground-truth 5-stage ICDR integer grades `0..4` (`a_noDR`, `b_mildDR`, `c_moderateDR`, `d_severeDR`, `e_proDR`), matching `src.preprocess.DR_CLASS_NAMES`.
- **Patient Identifiers:** Omitted / not exposed (anonymized IDs `idrid_{split}_{idx:04d}` only).
- **Split Policy (Zero Data Leakage):** Only deduplicated `train` split images (`408` unique SHA-256 cases) are indexed into the reference gallery (`backend/data/visual_index/`). Held-out `test` split images (`102` unique non-overlapping cases after excluding the cross-split duplicate) serve as unseen queries for retrieval evaluation.

---

## 3. Embedding Model Decision & Fingerprint

### Architectural Evaluation (`256-D` vs `1280-D`)
Empirical comparison was executed on all 516 real IDRiD images (trained `HybridDRPredictor`, `efficientnet_b0`, `models/best_dr_model_efficientnet_b0.pth`, Ben Graham 224x224 preprocessing, leak-safe `408` gallery vs `102` test queries):

- **`256-D` Penultimate Classifier Bottleneck (`extract_embedding`)**:
  `Top1-SameGrade = 0.392 | Recall@5 = 0.755 | P@5 = 0.402 | MRR@5 = 0.539 | Top1-Sim mean = 0.814`
- **`1280-D` CBAM Spatial-Pooled Feature (`_forward_cbam_pooled`, L2-normalized)**:
  `Top1-SameGrade = 0.441 | Recall@5 = 0.833 | P@5 = 0.463 | MRR@5 = 0.596 | Top1-Sim mean = 0.610`

**Decision:** Selected **`1280-D` CBAM-pooled (`cbam_pooled`)** from `HybridDRPredictor` (`efficientnet_b0`) as the default Visual RAG representation because compressing features through the 256-D ReLU+BatchNorm classifier bottleneck discards lesion-appearance variation and inflates unrelated cosine similarity (`0.814`), whereas the `1280-D` post-CBAM tensor preserves richer retinal morphology and improves `Recall@5` by `+7.8%` (`0.833` vs `0.755`).

### Preprocessing & Compatibility Fingerprint
Query and reference images enforce identical:
- Model variant (`efficientnet_b0`) & trained checkpoint SHA-256 prefix
- Extraction layer (`cbam_pooled`, `1280-D`) & version (`1.0.0`)
- Preprocessing (`apply_ben_graham_preprocessing`, `224x224` + ImageNet normalization via `ModelService.preprocess_for_inference`)
- Normalization (`L2`, finite + non-zero norm checks)

Combined into `fingerprint_hash`; incompatible indexes trigger `IncompatibleVisualIndexError` (`503`).

---

## 4. Index Architecture & Persistence

Persisted under `backend/data/visual_index/` cleanly separated from binary vectors and metadata:
- `visual.index`: Binary **`faiss.IndexFlatIP`** (exact cosine similarity via normalized inner product; cosine distance = `1 - similarity_score`).
- `records.json`: Ordered `ReferenceCaseRecord` list mapped 1:1 by `vector_id` (`0..N-1`), intentionally omitting large embedding vectors, patient PII, and server filesystem paths.
- `index_manifest.json`: Index format version, distance metric, `model_fingerprint_hash`, embedding dimension, deduplication counts, and build timing.
- `dataset_manifest.json`: Dataset attribution, license (`CC BY 4.0`), split policy, and grade distribution.

Supports SHA-256 & `case_id` duplicate detection, `ImageValidationService` gating during ingestion, incremental additions (`incremental=True`), and full rebuilds.

---

## 5. Visual Search API Contract

### Endpoint
`POST /api/v1/visual-rag/search` (`multipart/form-data`)

### Form Parameters
| Field | Type | Required | Default | Description |
|---|---|---|---|---|
| `file` | `UploadFile` | Yes | — | Retinal fundus image (`.png`, `.jpg`, `.jpeg`, `.bmp`, `.tif`, `.tiff`, `.webp`), size-bounded (`max_upload_size_mb`). |
| `top_k` | `integer` | No | `5` | Number of nearest reference matches (`1..20`). |
| `icdr_grade` | `integer` | No | `null` | Optional dataset grade filter (`0..4`). |

### Status Codes
- `200 OK`: Validation passed, embedding generated, and top-K similar reference cases retrieved (with `clinical_restrictions` and `no_relevant_match` indicator).
- `400 Bad Request`: `unsupported_format`, `empty_upload`, or `invalid_image`.
- `413 Payload Too Large`: `payload_too_large` (exceeds `max_upload_size_mb`).
- `422 Unprocessable Content`: `invalid_parameters`, `unsupported_filter`, `invalid_dimensions`, `validation_low_quality`, or `validation_ood`.
- `503 Service Unavailable`: `visual_model_unavailable`, `visual_index_unavailable`, or `visual_index_incompatible`.
- `500 Internal Server Error`: Sanitized `visual_rag_error`.

---

## 6. Clinical Restrictions & Retrieval Limitations

- **Reference Similarity Only:** Nearest-neighbor cosine similarity shows morphological alignment in the trained CBAM feature space; it is **not** diagnostic confirmation and does **not** prove clinical prognosis or override CNN grading.
- **No Raw Image Redistribution Paths:** Metadata omits local paths and returns opaque logical case identifiers (`visual-ref://idrid_disease_grading/IDRiD-TRAIN-xxxx`).
- **Evaluation Scope:** Evaluation uses IDRiD (`408` train gallery vs `102` unseen test queries). Because per-patient IDs are not published in IDRiD disease grading, leak prevention relies on official train/test split separation plus exact SHA-256 cross-split deduplication.
