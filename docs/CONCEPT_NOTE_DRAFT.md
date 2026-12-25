# Concept Note — PredictRX Retina: Explainable AI & Clinical RAG Triage for Diabetic Retinopathy

## 1. Background & Clinical Problem
Diabetic Retinopathy (DR) is a leading cause of preventable blindness among working-age adults with diabetes. Microvascular retinal damage—microaneurysms, hemorrhages, hard exudates, and neovascularization—often progresses without symptoms until irreversible vision loss occurs.

Community clinics and primary diabetes centers face two persistent bottlenecks:
1. **Severe Specialist Deficit:** Delayed screening leaves **Referable DR (ICDR Grade ≥ 2)** and **Vision-Threatening DR (ICDR Grade ≥ 3)** undetected until emergency thresholds pass.
2. **Black-Box AI Distrust:** Standalone classifiers output class labels without showing localized lesions, comparable verified patient cases, authoritative guideline citations, or patient-consent governance.

---

## 2. Core Innovation: Hybrid CNN-CBAM + Grad-CAM++ + Dual RAG + RBAC Platform
**PredictRX Retina** delivers an end-to-end production screening workflow at **https://xai.shariarahamed.com/**:

1. **Consent-Governed Clinical Onboarding:** Role-based authentication (`PostgreSQL 16` + HttpOnly JWT + CSRF) with explicit versioned patient consents (`AI Retinal Screening`, `Clinical Record Storage`).
2. **Pre-Inference OOD & Quality Gate:** Rejects non-retinal photos, monochrome frames, or severely blurred uploads before running neural inference.
3. **Dual-Attention Grading & Grad-CAM++:** Couples **EfficientNet-B0**, **DenseNet121**, and **ResNet50** with sequential **CBAM** attention and **Ben Graham `224x224` normalization** (reaching **0.8766 QWK** and **80.87% val accuracy** on APTOS 2019), paired with **Grad-CAM++** overlays on `cbam_refined_features`.
4. **Dual Retrieval Pillars:**
   - **408-Case Visual FAISS DB (`1280-D`):** Retrieves the closest verified IDRiD retinal reference cases via cosine similarity.
   - **Clinical Guideline RAG (`BGE + BM25`):** Grounds triage and referral advice directly in **WHO**, **ICO**, **IDF**, and **PMC** ophthalmology documents (with optional Gemini 2.5 Flash synthesis).
5. **HITL Safeguards & Clinical PDF Export:** Automatically flags low-confidence (`<70%`) and VTDR (`Grade >= 3`) scans for specialist review and generates structured **ReportLab** consultation PDFs.
