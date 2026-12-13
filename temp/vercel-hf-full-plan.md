# RetinaRAG — Full Implementation Plan (Vercel Next.js Frontend + Hugging Face FastAPI Docker Backend)

> **Parent Concept:** [`vercel-deploy.md`](./vercel-deploy.md) · **API Contract Reference:** [`../docs/API_SPEC.md`](../docs/API_SPEC.md)  
> **Target Repository:** `Shariar-Ahamed/hybrid-retinal-dr-detection-xai`

---

## 1. Architecture Overview (Decoupled Production Split)

Heavy ML libraries (`PyTorch`, `Torchvision`, `OpenCV`, `FAISS`) plus the 3 trained `.pth` model checkpoints (`~147 MB`) exceed Vercel's serverless function size (`250 MB`) and timeout (`10s`) limits. Therefore, the system cleanly separates compute from presentation:

1. **ML Inference & RAG Backend → Hugging Face Spaces (`Docker SDK`, Free `CPU Basic`: 16 GB RAM, 2 vCPU)**
   - Hosts `api_server.py` (FastAPI + Uvicorn on Port `7860`)
   - Reuses existing project modules directly:
     - `src/models/hybrid_model.py` (`HybridDRPredictor`)
     - `src/preprocess.py` (`apply_ben_graham_preprocessing`, `crop_fundus_borders`)
     - `app/rag_engine.py` (`RetinalVisualVectorDB`, `ClinicalGuidelineRAGEngine`, `render_rag_visual_evidence_card`)
     - `app/knowledge_graph.py` (`DR_KNOWLEDGE_BASE`, `compute_systemic_risk_profile`, `evaluate_clinical_safeguards`, `render_knowledge_graph_svg`)
     - `app/report_generator.py` (`generate_pdf_report`)
     - `models/best_dr_model_*.pth` (`efficientnet_b0`, `densenet121`, `resnet50`)
2. **Custom Clinical UI → Vercel (`Next.js App Router + React + TypeScript + Tailwind CSS`)**
   - Lives in `frontend/` (`Root Directory = frontend` on Vercel).
   - Communicates via JSON / `multipart/form-data` REST calls (`NEXT_PUBLIC_API_BASE_URL`).
   - Preserves `app/app.py` (Streamlit Cloud) untouched as an independent live backup.

