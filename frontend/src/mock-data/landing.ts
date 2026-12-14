import type { RagDemoQuery, SimilarCaseDemo } from "@/types/retinal";

export const NAV_LINKS = [
  { label: "Overview", href: "#overview" },
  { label: "Capabilities", href: "#capabilities" },
  { label: "How It Works", href: "#workflow" },
  { label: "ICDR Scale", href: "#icdr-scale" },
  { label: "Explainability", href: "#gradcam" },
  { label: "Clinical RAG", href: "#clinical-rag" },
  { label: "Safety", href: "#safety" },
] as const;

export const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Fundus Upload & OOD Quality Gate",
    description:
      "Uploaded scans pass automated checks for grayscale contrast, foreground exposure, RGB retinal spectrum, and Laplacian focus sharpness before inference.",
    tag: "Pre-Inference Safeguard",
  },
  {
    step: "02",
    title: "Ben Graham Normalization & CNN-CBAM",
    description:
      "Black camera margins are cropped and local illumination is normalized before EfficientNet-B0, DenseNet121, or ResNet50 with CBAM extracts 256-D features.",
    tag: "5-Stage ICDR Model",
  },
  {
    step: "03",
    title: "Grad-CAM & Evidence Retrieval",
    description:
      "Visual region attribution pairs with citation-grounded Clinical Guideline RAG and 256-D visual case matching to contextualize severity findings.",
    tag: "Explainable AI + RAG",
  },
  {
    step: "04",
    title: "Human-in-the-Loop Triage & Review",
    description:
      "Low-confidence (<70%) or Vision-Threatening DR (Grade ≥ 3) cases trigger mandatory specialist escalation and structured clinical reporting.",
    tag: "Clinician Sign-Off",
  },
] as const;

export const RAG_DEMO_QUERIES: RagDemoQuery[] = [
  {
    id: "med-dme",
    label: "Macular Edema & Medications",
    question:
      "What medication safeguards apply when thiazolidinediones are prescribed alongside Referable DR?",
    docId: "PREDICTRX-MED-02",
    source: "PredictRx Pharmacovigilance & Ophthalmology Drug Safety KB",
    title: "Thiazolidinediones (Pioglitazone) & Macular Edema Risk",
    excerpt:
      "Thiazolidinediones can induce fluid retention and vascular permeability, increasing Diabetic Macular Edema risk in Referable DR (Grade >= 2). Review therapy with endocrinology if macular exudates or blurring are present.",
    relevanceLabel: "Demo Reference • Guideline Excerpt",
  },
  {
    id: "rapid-hba1c",
    label: "Rapid HbA1c Lowering",
    question:
      "Why is dilated retinal verification advised prior to rapid HbA1c intensification?",
    docId: "PREDICTRX-MED-01",
    source: "ADA Standards of Care in Diabetes (Retinopathy & Pharmacotherapy)",
    title: "Early Worsening of DR with Rapid HbA1c Reduction",
    excerpt:
      "Rapid lowering of HbA1c (>1.5–2.0% drop within 3 months) in patients with pre-existing Moderate-to-Severe NPDR can trigger transient early worsening. Pace glycemic reduction gradually with closer ophthalmic monitoring.",
    relevanceLabel: "Demo Reference • Guideline Excerpt",
  },
  {
    id: "severe-421",
    label: "Severe NPDR 4-2-1 Protocol",
    question:
      "What clinical criteria define ICDR Grade 3 Severe NPDR and its referral window?",
    docId: "ICDR-G3",
    source: "Early Treatment Diabetic Retinopathy Study (ETDRS) & AAO PPP",
    title: "ICDR Grade 3 — Severe NPDR (4-2-1 Rule & Vision-Threatening DR)",
    excerpt:
      "Defined by >20 intraretinal hemorrhages in all 4 quadrants, venous beading in >=2 quadrants, or prominent IRMA in >=1 quadrant. Urgent retina specialist referral within 2–4 weeks is indicated.",
    relevanceLabel: "Demo Reference • Guideline Excerpt",
  },
];

export const SIMILAR_CASE_DEMOS: SimilarCaseDemo[] = [
  {
    id: "DEMO-CASE-208",
    grade: 2,
    gradeName: "Moderate NPDR",
    similarityLabel: "Demo Similarity Preview",
    lesionSummary:
      "Dot-blot intraretinal hemorrhages with localized parafoveal hard exudate cluster.",
    outcomeSummary: "Demonstrates 3–6 month priority ophthalmology + OCT pathway.",
    verifiedLabel: "Mock Reference Card",
  },
  {
    id: "DEMO-CASE-305",
    grade: 3,
    gradeName: "Severe NPDR",
    similarityLabel: "Demo Similarity Preview",
    lesionSummary:
      "Multi-quadrant intraretinal hemorrhages and venous caliber irregularities (4-2-1 rule).",
    outcomeSummary: "Demonstrates 2–4 week urgent retina specialist escalation.",
    verifiedLabel: "Mock Reference Card",
  },
  {
    id: "DEMO-CASE-104",
    grade: 1,
    gradeName: "Mild NPDR",
    similarityLabel: "Demo Similarity Preview",
    lesionSummary:
      "Isolated temporal microaneurysms without hard exudates or macular edema.",
    outcomeSummary: "Demonstrates 6–12 month preventive follow-up monitoring.",
    verifiedLabel: "Mock Reference Card",
  },
];
