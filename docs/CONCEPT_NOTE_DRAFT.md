# Concept Note — RetinaRAG: Explainable AI & PredictRx Clinical Triage for Diabetic Retinopathy

## 1. Background & Clinical Problem
Diabetic Retinopathy (DR) affects over 100 million people globally and remains a leading cause of preventable blindness in working-age adults. Its microvascular pathology—pericyte loss, microaneurysms, hard exudates, intraretinal hemorrhages, and pathological neovascularization—progresses silently until visual loss becomes acute and often irreversible.

Rural clinics and primary diabetes centers face two compounding gaps:
1. **Severe Specialist Deficit:** Long referral queues delay timely detection of **Referable DR (ICDR Grade ≥ 2)** and **Vision-Threatening DR (ICDR Grade ≥ 3)**, missing critical 2–4 week treatment windows for Anti-VEGF or panretinal photocoagulation (PRP).
2. **Opaque AI & Disconnected Pharmacology:** Standard CNN classifiers return bare class labels or coarse heatmaps that clinicians hesitate to trust, without tying retinal findings to systemic glycemic, renal, or cardiovascular risks.

---

## 2. Core Innovation: Hybrid CNN-CBAM + Dual Vector DB RAG
**RetinaRAG** transforms automated retinal screening from a "black-box labeler" into an evidence-backed clinical triage partner:

1. **Pre-Inference Clinical Gate:** Deterministic computer-vision checks screen out monochrome, severely blurred, dark, or non-fundus images before GPU execution.
2. **Dual-Attention Vision Modeling:** Couples lightweight/clinical CNNs (**EfficientNet-B0**, **DenseNet121**, **ResNet50**) with sequential **CBAM** (Channel + 7×7 Spatial Attention) and **Ben Graham illumination normalization**, reaching **0.8766 QWK** and **80.87% accuracy** on APTOS 2019 hold-out validation.
3. **Dual Vector Database RAG (Zero-Hallucination XAI):**
   - **Visual Case Vector DB:** Projects each scan into a **256-D L2-normalized embedding** and retrieves the Top-3 closest verified reference prototypes (`APTOS-REF-*`) showing clinical lesions and outcomes.
   - **Clinical Guideline Vector DB:** Indexes 12 medical protocols (`ICDR`, `ETDRS`, `AAO`, `ADA`, `PredictRx`) and grounds every recommendation with inline citations (`[ICDR-G*]`, `[PREDICTRX-MED-*]`), running offline deterministically or optionally via Gemini 2.5 Flash.
4. **PredictRx Systemic Risk & Knowledge Graph:** Combines retinal grade with patient `HbA1c`, `Diabetes Duration`, and `Systolic BP` to compute a **0–99 systemic risk index**, alerting physicians to rapid-HbA1c "early worsening", pioglitazone macular edema risk, and renal `uACR`/`eGFR` screening needs.

---

## 3. Responsible AI & Deployment Readiness
- **Mandatory HITL Escalation:** Flags predictions `<70%` confidence or `Grade >= 3` VTDR for urgent ophthalmologist verification.
- **Zero-PHI Data Sovereignty:** Processes images and compiles printable ReportLab PDF triage reports exclusively in RAM with zero external patient persistence.
- **Multi-Environment Scalability:** Lightweight EfficientNet-B0 (~4.0M params, ~18.5 MB) supports Streamlit Community Cloud, offline clinic kiosks, and future decoupled Vercel + FastAPI microservices.
