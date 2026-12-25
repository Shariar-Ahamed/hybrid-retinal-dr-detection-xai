# Competition & Technical Compliance Audit — PredictRX Retina

**Audit Scope:** Full codebase verification across `frontend/`, `backend/`, `src/`, `app/`, and live cloud deployments (`https://xai.shariarahamed.com/` + `https://shariar-ahamed-retinarag-api.hf.space` + Railway PostgreSQL 16).

---

## 1. Competition Judging Compliance Matrix

| Criterion | Status | Verified Evidence in Repository |
| :--- | :---: | :--- |
| **Hybrid CNN + CBAM Attention** | ✅ **Compliant** | `HybridDRPredictor` in `src/models/hybrid_model.py` (`ChannelAttention`, `SpatialAttention (7x7)`) with 3 `.pth` checkpoints in `models/`. |
| **5-Stage ICDR Grading & QWK > 0.85** | ✅ **Compliant** | Hold-out APTOS 2019 validation QWK verified: `0.8766` (EfficientNet-B0), `0.8727` (DenseNet121), `0.8588` (ResNet50). |
| **Grad-CAM++ & Real 408-Case Visual FAISS** | ✅ **Compliant** | `gradcam_service.py` computes `cbam_refined_features` attribution; `visual_index_service.py` queries 408 real IDRiD `1280-D` embeddings (`backend/data/visual_index/visual.index`). |
| **Clinical Guideline RAG (WHO/ICO/IDF/PMC)** | ✅ **Compliant** | `clinical_rag_service.py` uses `BAAI/bge-small-en-v1.5` + `BM25` hybrid retrieval with optional Gemini 2.5 Flash synthesis and strict citation enforcement. |
| **Consent Governance, RBAC & PostgreSQL 16** | ✅ **Compliant** | 14 tables managed by Alembic (`0001`–`0003`), enforcing versioned Patient Consents (`ai_screening`, `clinical_storage`), clinic memberships, and audit trails. |
| **Responsible AI Safeguards & PDF Reports** | ✅ **Compliant** | Pre-inference OOD/blur gate, mandatory HITL escalation (`<70%` or `Grade >= 3`), and ReportLab clinical PDF export (`backend/app/api/v1/reports.py`). |
| **Automated Test Suites** | ✅ **Compliant** | `15 passed` in readiness `pytest`, `11/11` in `tests/test_framework.py`, `45/45` Vitest + `axe-core` + `18/18` Next.js build routes. |

---

## 2. Disclosed Implementation Notes (Complete Transparency)

1. **Knowledge Base Page vs Unified Analysis RAG:**
   - `/analyze` (`POST /api/v1/analysis`) and `/api/v1/clinical-rag/query` run the real backend **BGE + BM25** Clinical Guideline RAG engine.
   - `/knowledge-base` currently displays a clearly labeled `"Local Keyword RAG Demo"` over curated guideline entries (`KNOWLEDGE_ARTICLES`) and is tracked in [`TASKS.md`](./TASKS.md) to wire to `/api/v1/clinical-rag/query`.
2. **Ephemeral vs Persistent Disk Storage on Free HF Tier:**
   - On Hugging Face Free Gradio Spaces (without a mounted `/data` persistent volume), private scan files are stored ephemerally in `/tmp/predictrx/private` while metadata, probabilities, and user records persist durably in **Railway PostgreSQL 16**.
3. **Standalone Streamlit Prototype (`app/app.py`):**
   - Maintained alongside the primary Next.js + FastAPI platform for standalone single-process demos and interactive SVG Knowledge Graph inspection (`app/knowledge_graph.py`).
