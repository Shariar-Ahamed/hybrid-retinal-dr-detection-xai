# Dataset, Visual Vector Index & Synthetic Test Data Specification

This document transparently distinguishes **real clinical datasets**, **real pre-extracted production vector indexes**, and **synthetic unit-test inputs** used in **PredictRX Retina**.

---

## 1. Data Artifact Boundaries

| Data Artifact | Source Type | Purpose | Persistence |
| :--- | :--- | :--- | :--- |
| **APTOS 2019 Fundus Images** | Real Clinical Dataset (`Kaggle`) | Training, validation (`366` images), and testing of `EfficientNet-B0`, `DenseNet121`, and `ResNet50` CBAM checkpoints. | Local / Colab only (`data/aptos2019/` gitignored) |
| **Production Visual Index (`backend/data/visual_index/`)** | **Real IDRiD Dataset (`408` images, CC BY 4.0)** | Pre-extracted `1280-D` CBAM pooled embeddings indexed in FAISS `IndexFlatIP` (`visual.index`) for live Top-K case matching. | Git LFS / repo index JSON & FAISS |
| **Production Clinical Corpus (`backend/data/clinical_index/`)** | **Real Guidelines (`WHO`, `ICO`, `IDF`, `PMC`)** | `BAAI/bge-small-en-v1.5` embeddings + `BM25` indexed chunks for Clinical Guideline RAG. | Repo index files (`*.npy`, `*.json`) |
| **Standalone Streamlit Prototypes (`app/rag_engine.py`)** | Curated Metadata + Seeded Centroids (`seed=42`) | Compact offline fallback (`10` `APTOS-REF-*` prototypes + `12` guideline entries) for standalone `app/app.py`. | In-memory (`RetinalVisualVectorDB`) |
| **Automated Test Inputs (`tests/`, `backend/tests/`)** | Synthetic Tensors, Dummy Images & Mock HTTPPayloads | Fast CI checks of CNN-CBAM shapes, OOD gates, RBAC, DB migrations, and Vitest/axe-core UI specs. | Ephemeral / SQLite temp DB |

---

## 2. Production Visual Index (`backend/data/visual_index/`)
- **Source Cohort:** **IDRiD Disease Grading** (`408` indexed training scans, Grades `0..4`).
- **Embedding Space:** L2-normalized `1280-D` CNN-CBAM penultimate pooled representations stored in `visual.index` (`FAISS IndexFlatIP`).
- **Optional Grade Filtering:** Supports searching across all grades or filtering to a clinician-selected ICDR grade (`0..4`).

---

## 3. Standalone Streamlit Prototypes (`app/rag_engine.py`)
For the standalone single-file Streamlit Cloud app (`https://hybrid-retinal-dr-detection-xai.streamlit.app/`), `RetinalVisualVectorDB` continues to provide `10` deterministic prototype vectors (`APTOS-REF-*`, `seed=42`) so the Streamlit workstation boots instantly with minimal RAM.
