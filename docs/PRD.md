# Product Requirements Document (PRD) — PredictRX Retina

## 1. Product Vision & Mission

**Product Name:** PredictRX Retina (RetinaRAG Clinical Platform)  
**Target Domain:** HealthSphere AI → PredictRx Clinical Triage & Pharmacovigilance  
**Live Deployment:** https://xai.shariarahamed.com/ (Frontend) ↔ https://shariar-ahamed-retinarag-api.hf.space (API)  
**Mission:** Empower primary care clinics, rural health workers, patients, and ophthalmologists with fast, explainable, and consent-governed Diabetic Retinopathy (DR) screening that couples Dual-Attention CNN grading with visual explainability, case-based FAISS matching, and guideline-grounded RAG.

---

## 2. Target Stakeholders & RBAC Roles

| Role | Setting | Core Capabilities |
| :--- | :--- | :--- |
| **Patient** (`patient`) | Self-Service Onboarding | Register account, complete 1:1 Patient Profile (`PT-*`), record self-reported medical history, grant/withdraw granular consents, run consented screenings, view scan history & PDF reports. |
| **Technician / Ophthalmologist / Clinic Admin** | Hospital / Screening Camp | Clinic-scoped patient directory, verified medical history entry, referable/VTDR screening workflows, Grad-CAM++ & Visual RAG audit, clinician-signoff PDF reports. |
| **Researcher / Super Admin** | Evaluation / Governance | System monitoring, benchmark evaluation, and clinic provisioning. |

---

## 3. Core Functional Requirements

### FR-1: Authentication, Consent Governance & Audit Logging
- HttpOnly JWT access (`15 min`) + rotating refresh token families (`7 days`) + double-submit CSRF protection backed by **PostgreSQL 16**.
- Automatic single-flight silent refresh + CSRF synchronization on expired tokens (`frontend/src/lib/api/client.ts`).
- Granular versioned consent checks (`ai_screening`, `clinical_storage`) enforced prior to persistent clinical screening.

### FR-2: Pre-Inference Fundus OOD & Quality Gate
- Accept PNG, JPG, JPEG, BMP, TIFF, or WEBP scans up to `20 MB`.
- Reject monochrome, low-contrast, dark/underexposed, severely blurred, or non-retinal images before model execution.

### FR-3: Multi-Backbone Hybrid CNN-CBAM Severity Grading & Grad-CAM++
- Support three trained checkpoints (`efficientnet_b0`, `densenet121`, `resnet50`) with Ben Graham illumination normalization (`224x224`).
- Generate 5-stage ICDR probabilities (Grades `0..4`), triage urgency flags, and **Grad-CAM++** heatmaps/overlays targeting `cbam_refined_features`.

### FR-4: Dual Vector Database Retrieval-Augmented Generation (RAG)
- **Visual Vector DB (`FAISS IndexFlatIP`):** Search **408 indexed IDRiD reference cases** using `1280-D` CBAM pooled embeddings (with optional ICDR grade filtering).
- **Clinical Guideline RAG:** Hybrid `BAAI/bge-small-en-v1.5` + `BM25` search across indexed WHO, ICO, IDF, and PMC documents with inline citations and optional `Gemini 2.5 Flash` grounded synthesis.

### FR-5: Documented Safeguards & ReportLab PDF Reporting
- Trigger mandatory **HITL Escalation** whenever `confidence < 70.0%` or `grade >= 3` (Severe/Proliferative DR).
- Generate crisp clinical ReportLab PDF reports via `POST /api/v1/reports/pdf` and `GET /api/v1/analysis/{id}/report.pdf`.

---

## 4. Non-Functional Requirements

| Category | Requirement |
| :--- | :--- |
| **Clinical Performance** | Hold-out Quadratic Weighted Kappa (QWK) `>= 0.85` across supported backbones (`0.8766` peak on EfficientNet-B0). |
| **Browser Reliability** | Same-origin `/api/v1/*` Vercel rewrites bypassing Hugging Face edge `OPTIONS` CORS preflight restrictions. |
| **Test Coverage** | Automated `pytest` backend suite, `unittest` ML suite (`11` tests), and `vitest` + `axe-core` frontend suite (`45` tests). |
