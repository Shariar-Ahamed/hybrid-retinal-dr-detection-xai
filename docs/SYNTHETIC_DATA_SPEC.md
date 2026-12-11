# Synthetic Data & Reference Prototype Specification

## 1. Ground-Truth Dataset vs. Prototype / Synthetic Data Boundaries

To maintain complete scientific transparency during competition audits, this document cleanly separates **real clinical datasets**, **deterministic reference prototypes**, and **synthetic unit-test inputs** used in RetinaRAG.

| Data Artifact | Source Type | Purpose | Persistence |
| :--- | :--- | :--- | :--- |
| **APTOS 2019 Fundus Images** | Real Clinical Dataset (`Kaggle`) | End-to-end training, validation (`366` images), and testing of `EfficientNet-B0`, `DenseNet121`, and `ResNet50`. | Local / Colab only (`data/aptos2019/` gitignored) |
| **`REFERENCE_RETINAL_CASES`** (`app/rag_engine.py`) | Curated Clinical Metadata + Deterministic Anchor Vectors | 10 clinical case descriptors (`APTOS-REF-001`..`409`) paired with deterministic prototype embeddings (`seed=42`). | In-memory (`RetinalVisualVectorDB`) |
| **Unit Test Inputs** (`tests/test_framework.py`) | Synthetic Tensors & Dummy Images | Fast CI verification of CNN-CBAM tensor shapes, OOD preprocessing, RAG retrieval, and PDF bytes. | Ephemeral in-memory |

---

## 2. Visual Vector DB Prototype Specification (`RetinalVisualVectorDB`)

Currently, [`app/rag_engine.py`](../app/rag_engine.py) seeds a reproducible `256-D` prototype space so that the application runs out-of-the-box without bundling raw Kaggle patient image archives in Git:

- **Prototype Count:** `10` verified reference profiles (2 per ICDR grade `0..4`: `APTOS-REF-001`, `002`, `104`, `109`, `208`, `215`, `305`, `312`, `401`, `409`).
- **Deterministic Vector Generation (`seed=42`):**
  - 5 unit-normalized grade centroids `grade_centroids ∈ R^(5 x 256)` sampled from `N(0, 1)` and L2-normalized.
  - Each prototype vector `v_i = normalize(grade_centroids[g_i] + 0.08 * eps_i)` where `eps_i ~ N(0, 1)`.
- **Query Blending:**
  - `query_vec = normalize(0.82 * posterior_anchor + 0.18 * emb_256d)`
  - Display similarity calibrated via `clip(50.0 + 48.0 * max(raw_sim, 0.0), 72.0, 98.8)`.

> **Important Audit Note:** Prototype embeddings are structural placeholders anchored to verified clinical metadata (`lesion_summary`, `clinical_outcome`). Extracting real backbone-specific `256-D` embeddings from the 366-image APTOS validation split into an indexed `.npz` / `.faiss` file is tracked in [`FUTURE_FEATURES.md`](./FUTURE_FEATURES.md) and [`TASKS.md`](./TASKS.md).

---

## 3. Synthetic Inputs in Automated Tests (`tests/test_framework.py`)

| Test Case | Synthetic Payload Specification |
| :--- | :--- |
| `test_cbam_attention_modules` | `torch.randn(2, 64, 14, 14)` feature map tensor verifying Channel (`[2, 64, 1, 1]`) & Spatial (`[2, 1, 14, 14]`) shapes. |
| `test_all_hybrid_backbones_forward_and_embedding` | `torch.randn(2, 3, 224, 224)` RGB input batch testing `densenet121`, `resnet50`, `efficientnet_b0` logits (`[2, 5]`) & unit L2 `emb` (`[2, 256]`). |
| `test_crop_and_ben_graham_preprocessing` | `300x300x3` `uint8` synthetic fundus image: `50px` black border (`0`) framing a `200x200` warm retinal patch (`R=180, G=95, B=45`). |
| `test_visual_vector_db_case_retrieval` | Synthetic `256-D` normal embedding + mock softmax `probs=[0.04, 0.10, 0.72, 0.11, 0.03]` for Grade `2`. |
| `test_rag_visual_evidence_card_and_pdf_report` | Dummy `224x224` PIL image (`RGB=(170, 80, 40)`) validating PNG chart rendering & valid `%PDF-` binary output. |
