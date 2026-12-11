# Product Requirements Document (PRD) — RetinaRAG Clinical Workstation

## 1. Product Vision & Mission

**Product Name:** RetinaRAG Clinical Workstation (RetinaRisk AI)  
**Target Domain:** HealthSphere AI → PredictRx Clinical Triage & Pharmacovigilance  
**Mission:** Empower primary care clinics, rural health workers, and ophthalmologists with fast, explainable, and privacy-preserving Diabetic Retinopathy (DR) screening that bridges the specialist gap and links retinal pathology directly to systemic cardiovascular, renal, and medication safeguards.

---

## 2. Target Users & Personas

| Persona | Setting | Core Need |
| :--- | :--- | :--- |
| **Primary Care Clinician / Nurse** | Rural / Community Clinic | Rapid point-of-care screening to separate Non-Referable DR (Grades 0–1) from Referable/Urgent VTDR (Grades 2–4) with clear next steps. |
| **Ophthalmologist / Retina Grader** | Hospital / Specialty Clinic | Transparent visual case comparisons (`APTOS-REF-*`), 5-stage posterior probabilities, and printable Zero-PHI PDF referral certificates for sign-off. |
| **Endocrinologist / Diabetologist** | Chronic Diabetes Care | Actionable PredictRx alerts (e.g., avoiding rapid HbA1c drops `>1.5–2.0%` in Moderate-to-Severe NPDR, reviewing pioglitazone in DME risk, ordering uACR). |

---

## 3. Core Functional Requirements

### FR-1: Retinal Fundus Input & Pre-Inference OOD Gate
- Accept PNG/JPG/JPEG uploads or live camera captures.
- Automatically validate image contrast (`std >= 12.0`), illumination exposure (`fg_ratio >= 0.15`), RGB color channels (`channel_diff >= 8.0`), warm retinal hue dominance (`r_mean >= b_mean * 1.05`), and sharpness (`Laplacian variance >= 4.0`).
- Block non-retinal, monochrome, or severely blurred uploads before running neural inference.

### FR-2: Multi-Backbone Hybrid CNN-CBAM Severity Grading
- Support interactive selection among three trained checkpoints:
  - `best_dr_model_efficientnet_b0.pth`
  - `best_dr_model_densenet121.pth`
  - `best_dr_model_resnet50.pth`
- Support optional toggle for Ben Graham Retinal Illumination Normalization.
- Output 5-stage ICDR classification (Grades 0–4), softmax probability distribution, and triage referral window.

### FR-3: Dual Vector Database RAG & Interactive Clinician Q&A
- Retrieve Top-3 nearest historical retinal reference cases using L2-normalized 256-D feature embeddings via FAISS / NumPy cosine search.
- Retrieve Top-K (2–5) authoritative guideline chunks from the 12-document corpus (`ICDR`, `ETDRS`, `AAO`, `ADA`, `PredictRx`).
- Synthesize inline-cited explanations (`[ICDR-G*]`, `[PREDICTRX-MED-*]`, `[PREDICTRX-CV-01]`, `[PREDICTRX-RENAL-01]`) offline by default, with optional Google Gemini 2.5 Flash synthesis when a user supplies an API key.
- Provide a dedicated **Vector DB Explorer & Knowledge Graph** tab for standalone clinical Q&A without requiring an image upload.

### FR-4: PredictRx Systemic Risk Stratification & Knowledge Graph
- Accept optional systemic metadata: Patient Name/ID, Age, Sex, Eye Laterality (`OD`/`OS`/`OU`), `HbA1c (%)`, `Diabetes Duration (yrs)`, `Systolic BP (mmHg)`, and clinical medication notes.
- Compute a transparent risk score (`0–99`) and risk tier (`Low Baseline Risk` → `Critical Complication Risk`).
- Render a dependency-free SVG Knowledge Graph linking `Predictive ML Node -> Retinal Biomarkers & Systemic/CV Risk -> Triage Pathway & Clinical Safeguard -> Clinical Outcome`.

### FR-5: Documented Safeguards & Zero-PHI PDF Reporting
- Trigger mandatory **HITL Escalation** whenever `confidence < 70.0%`, `grade >= 3` (VTDR), or fallback weights are active.
- Generate an in-memory ReportLab PDF report containing patient context, severity badge, side-by-side fundus scan & RAG similarity chart, citations, safeguards, and ophthalmologist sign-off block without disk/database persistence.

---

## 4. Non-Functional Requirements

| Category | Requirement |
| :--- | :--- |
| **Data Sovereignty & Privacy** | 100% Zero-PHI in-memory execution; zero patient image or PII persistence to disk or external databases. |
| **Clinical Performance** | Hold-out Quadratic Weighted Kappa (QWK) `>= 0.85` across supported backbones (currently `0.8766` peak on EfficientNet-B0). |
| **Reliability & Resiliency** | Graceful fallback from FAISS to NumPy cosine indexing and from Gemini API to deterministic grounded RAG synthesis. |
| **Testability** | Automated `unittest` suite covering model shapes, preprocessing, RAG retrieval, safeguards, and PDF compilation. |
