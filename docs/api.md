# API Quick Reference — PredictRX Retina

For complete request/response contracts, see [`API_SPEC.md`](./API_SPEC.md) or browse the live OpenAPI (Swagger) UI at **https://shariar-ahamed-retinarag-api.hf.space/docs**.

---

## 1. Live Production REST Endpoints (`/api/v1`)

| Method & Path | Auth / CSRF | Purpose |
| :--- | :---: | :--- |
| `GET /api/v1/health` | Public | Model checkpoints, PostgreSQL, device & storage readiness |
| `GET /api/v1/auth/csrf` | Public | Issue `predictrx_csrf_token` double-submit cookie & token |
| `POST /api/v1/auth/register` | Public | Self-register a `patient` account + set HttpOnly cookies |
| `POST /api/v1/auth/login` | Public | Email/password login + set session cookies |
| `POST /api/v1/auth/refresh` | CSRF + Refresh Cookie | Rotate refresh session & issue fresh access + CSRF tokens |
| `GET /api/v1/auth/me` | Access Cookie | Return current user profile, roles & clinic memberships |
| `GET / POST / PATCH /api/v1/patients/me/profile` | Access Cookie (+CSRF) | Patient onboarding demographic & emergency contact profile |
| `GET / POST /api/v1/patients/me/consents` | Access Cookie (+CSRF) | Grant/view `ai_screening`, `clinical_storage`, etc. consents |
| `POST /api/v1/analysis` | Access Cookie + CSRF (persisted) | OOD gate + CNN-CBAM + Grad-CAM++ + Visual FAISS + Clinical RAG |
| `GET /api/v1/patients/me/scans` | Access Cookie | Paginated scan & analysis history from PostgreSQL |
| `POST /api/v1/clinical-rag/query` | Public | BGE + BM25 (+ optional Gemini 2.5 Flash) WHO/ICO/IDF Q&A |
| `POST /api/v1/visual-rag/search` | Public | 408-case IDRiD FAISS nearest-neighbor retinal case retrieval |
| `POST /api/v1/reports/pdf` | Public | Generate ReportLab clinical triage PDF from session result |
| `GET /api/v1/analysis/{analysis_id}/report.pdf` | Access Cookie | Generate ReportLab clinical triage PDF for persisted analysis |

---

## 2. Optional Gemini Synthesis Configuration (`backend/app/services/clinical_rag_service.py`)

When `GEMINI_API_KEY` is configured as a backend environment secret:
- **Endpoint:** `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent` (via `x-goog-api-key` header)
- **Fallback:** Automatically uses deterministic retrieval-only synthesis over retrieved WHO/ICO/IDF/PMC chunks if `GEMINI_API_KEY` is unset or an upstream request fails/times out.

---

## 3. Core ML & Standalone Interfaces (`src/`, `app/`)

- `HybridDRPredictor(backbone="efficientnet_b0" | "densenet121" | "resnet50")` in [`src/models/hybrid_model.py`](../src/models/hybrid_model.py)
- Standalone Streamlit RAG & Knowledge Graph helpers in [`app/rag_engine.py`](../app/rag_engine.py), [`app/knowledge_graph.py`](../app/knowledge_graph.py), and [`app/report_generator.py`](../app/report_generator.py).
