---
title: RetinaRAG FastAPI Inference Engine
emoji: 🔬
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: FastAPI + Hybrid CNN-CBAM + Dual Vector DB RAG Backend for RetinaRAG
---

# RetinaRAG FastAPI Backend Space

This Hugging Face **Docker** Space runs `api_server.py` (FastAPI + PyTorch Hybrid CNN-CBAM + Dual Vector DB RAG + ReportLab PDF Generator) on **Port 7860**.

### Endpoints
- `GET /health` — Server status, vector backend, and benchmarks
- `POST /api/screen` — Fundus OOD gate, 5-stage ICDR classification, Dual RAG & Knowledge Graph
- `POST /api/qa` — Standalone Clinical Guideline RAG Q&A
- `POST /api/report-pdf` — Zero-PHI in-memory ReportLab PDF report download
- Interactive Swagger UI: `/docs`
