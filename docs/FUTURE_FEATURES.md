# Future Features & Roadmap — PredictRX Retina

## Implemented Production Upgrades (Completed in v2)
- [x] **Real 408-Case CNN Visual Vector DB Index:** Replaced prototype vectors with `408` real IDRiD Disease Grading `1280-D` CBAM pooled embeddings stored in `backend/data/visual_index/visual.index`.
- [x] **Next.js 16 + TypeScript Clinical UI (Vercel):** Launched full decoupled App Router clinical workstation at **https://xai.shariarahamed.com/** (`18` routes) with `axe-core` accessibility verification and same-origin `/api/v1/*` rewrites.
- [x] **Grad-CAM++ Visual Attribution:** Added real target-layer (`cbam_refined_features`) Grad-CAM++ overlays integrated with Visual RAG & Clinical RAG.
- [x] **PostgreSQL 16 + Alembic + RBAC + Consent Governance:** Provisioned 14 production tables on Railway PostgreSQL 16 (`0001`–`0003`) enforcing patient onboarding, consent versions, persisted scans (`SCN-*`), and audit logs.
- [x] **ReportLab PDF Export:** Wired both session (`/api/v1/reports/pdf`) and persisted (`/api/v1/analysis/{id}/report.pdf`) PDF downloads.

---

## Upcoming Priorities
1. **Live RAG Integration on `/knowledge-base`:** Connect the `/knowledge-base` standalone Q&A form directly to `POST /api/v1/clinical-rag/query` instead of local keyword demo matching.
2. **External Dataset & Calibration Hardening:** Evaluate domain generalization on Messidor-2 and apply temperature scaling so the `70%` HITL escalation threshold is statistically calibrated across cohorts.
3. **Persistent Volume Mount for Scan Blobs:** Attach a persistent `/data` mount on dedicated container hosting when graduating beyond Hugging Face Free ephemeral disk (`/tmp/predictrx/private`).
4. **Longitudinal Risk Trend Charts:** Visualize multi-visit HbA1c, blood pressure, and DR grade progression inside `/history` and `/dashboard`.
