# Competition & Technical Compliance Audit — RetinaRAG

**Audit Scope:** Full codebase inspection of `E:\Git All Repo\hybrid-retinal-dr-detection-xai` against **AI Builders Congress (`HealthSphere AI` → `PredictRx`)** standards and production engineering best practices.

---

## 1. Competition Judging Compliance Matrix

| Criterion | Compliance Status | Verified Evidence in Codebase |
| :--- | :---: | :--- |
| **Hybrid CNN + CBAM Attention** | ✅ **Compliant** | `HybridDRPredictor` in `src/models/hybrid_model.py` implements `ChannelAttention`, `SpatialAttention (7x7)`, and 3 trained `.pth` checkpoints (`models/`). |
| **5-Stage ICDR Grading & QWK > 0.85** | ✅ **Compliant** | Hold-out APTOS 2019 validation QWK verified in `README.md` / `app/app.py`: `0.8766` (EfficientNet-B0), `0.8727` (DenseNet121), `0.8588` (ResNet50). |
| **Dual Vector DB RAG (No Heuristic Heatmaps)** | ✅ **Compliant** | `app/rag_engine.py` implements `RetinalVisualVectorDB` (`256-D` cosine/FAISS) + `ClinicalGuidelineRAGEngine` (`12` ICDR/ADA/PredictRx docs) + interactive Q&A. |
| **Systemic Knowledge Graph** | ✅ **Compliant** | `app/knowledge_graph.py` integrates `HbA1c`, `Duration`, and `Systolic BP` into a `0–99` score and dynamic SVG graph. |
| **Responsible AI Safeguards** | ✅ **Compliant** | `validate_retinal_fundus` OOD/blur gate, `evaluate_clinical_safeguards` HITL escalation (`<70%` or `Grade >= 3`), inline citations, and Zero-PHI ReportLab PDF (`app/report_generator.py`). |
| **Automated Verification** | ✅ **Compliant** | 11/11 unit tests in `tests/test_framework.py`. |

---

## 2. Technical Audit Findings & Remediation Notes

The following concrete codebase observations are surfaced for cleanup and resubmission hardening:

### Finding A — Visual Vector DB Embeddings Are Centroid Prototypes
- **Observation:** In `app/rag_engine.py` (`RetinalVisualVectorDB.__init__`), the 10 `APTOS-REF-*` vectors are generated deterministically from seeded centroids (`rng.randn`, `seed=42`) and queried via `0.82 * posterior_anchor + 0.18 * emb_256d`.
- **Recommendation:** Disclose transparently (done in [`SYNTHETIC_DATA_SPEC.md`](./SYNTHETIC_DATA_SPEC.md)) and upgrade by indexing real CNN-extracted `256-D` vectors from verified APTOS 2019 validation images.

### Finding B — `rag_mode` Dropdown Does Not Alter Retrieval Behavior
- **Observation:** Both `app/app.py` and `app.py` expose a `RAG Retrieval Mode` selectbox (`Dual Vector DB RAG`, `Clinical Guideline & Medication Safeguard RAG`, `Visual Case-Based Vector Retrieval`), but `query_similar_cases` and `generate_clinical_explanation` always run identically.
- **Recommendation:** Wire `rag_mode` conditionals to dynamically tailor retrieved outputs and UI panels.

### Finding C — Cross-Platform Entrypoint & Dependency Sync
- **Observation:**
  - `README.md` in `E:\Git All Repo\hybrid-retinal-dr-detection-xai` still carries Hugging Face Gradio YAML metadata (`sdk: gradio`, `app_file: app.py`), whereas active live hosting shifted to Streamlit Community Cloud (`https://hybrid-retinal-dr-detection-xai.streamlit.app/`, `Main file path: app/app.py`).
  - `requirements.txt` lists `streamlit`, `faiss-cpu`, `torch`, `reportlab`, etc., but does not list `gradio` for root `app.py` / `app_gradio.py`.
  - Root directory contains auxiliary artifacts (`app_gradio.py`, `build_report.py`, `temp/`).
- **Recommendation:** Align `README.md` top banner/structure with the active Streamlit deployment (`app/app.py`) and archive or remove unused legacy artifacts.

### Finding D — Per-User Concurrency in Gradio (`app.py`)
- **Observation:** Root `app.py` stores `SESSION_STATS` in a module-global dict rather than `gr.State` (whereas `app/app.py` uses isolated per-browser `st.session_state`).
- **Recommendation:** Prefer `app/app.py` on Streamlit Cloud for isolated multi-user judging sessions, or migrate `SESSION_STATS` to `gr.State`.
