import type { KnowledgeArticle } from "@/types/retinal";

/**
 * Curated guideline corpus aligned with the existing repository's
 * `CLINICAL_GUIDELINE_CORPUS` (`app/rag_engine.py`).
 */
export const KNOWLEDGE_ARTICLES: KnowledgeArticle[] = [
  {
    docId: "ICDR-G0",
    title: "ICDR Grade 0 — No Apparent Diabetic Retinopathy",
    source: "International Clinical Diabetic Retinopathy (ICDR) Scale",
    category: "Diagnosis & Grading",
    gradeTags: [0],
    verifiedSource: true,
    content:
      "ICDR Grade 0 indicates no visible microvascular abnormalities on dilated fundus photography. Retinal arterioles, venules, optic disc margins, and the macular foveal avascular zone appear intact without microaneurysms, intraretinal hemorrhages, or lipid exudates. Standard recommendation is annual or biennial retinal screening alongside routine HbA1c (<7.0%) and blood pressure control.",
  },
  {
    docId: "ICDR-G1",
    title: "ICDR Grade 1 — Mild Non-Proliferative Diabetic Retinopathy (NPDR)",
    source: "ICDR & AAO Preferred Practice Pattern",
    category: "Diagnosis & Grading",
    gradeTags: [1],
    verifiedSource: true,
    content:
      "ICDR Grade 1 (Mild NPDR) is characterized solely by the presence of at least one retinal microaneurysm without intraretinal hemorrhages, hard exudates, cotton-wool spots, or venous beading. Repeat retinal examination is recommended within 6 to 12 months alongside glycemic and blood pressure optimization.",
  },
  {
    docId: "ICDR-G2",
    title: "ICDR Grade 2 — Moderate NPDR (Referable DR Threshold)",
    source: "ICDR & ETDRS Clinical Triage Protocol",
    category: "Referable DR Triage",
    gradeTags: [2],
    verifiedSource: true,
    content:
      "ICDR Grade 2 represents the clinical threshold for Referable Diabetic Retinopathy (rDR). Findings exceed microaneurysms alone and include dot-and-blot intraretinal hemorrhages, hard exudates, and/or cotton-wool spots without meeting the 4-2-1 criteria for Severe NPDR. Priority ophthalmology referral within 3 to 6 months including Optical Coherence Tomography (OCT) to evaluate Diabetic Macular Edema is indicated.",
  },
  {
    docId: "ICDR-G3",
    title: "ICDR Grade 3 — Severe NPDR (4-2-1 Rule & Vision-Threatening DR)",
    source: "Early Treatment Diabetic Retinopathy Study (ETDRS) & AAO PPP",
    category: "Vision-Threatening DR",
    gradeTags: [3],
    verifiedSource: true,
    content:
      "ICDR Grade 3 is a Vision-Threatening DR stage defined by the ETDRS 4-2-1 rule: >20 intraretinal hemorrhages in each of all 4 quadrants, definite venous beading in 2+ quadrants, or prominent IRMA in 1+ quadrant, with no proliferative neovascularization. Urgent retina specialist referral within 2 to 4 weeks is mandatory.",
  },
  {
    docId: "ICDR-G4",
    title: "ICDR Grade 4 — Proliferative Diabetic Retinopathy (Emergency VTDR)",
    source: "DRCR.net & AAO Vitreoretinal Care Guidelines",
    category: "Vision-Threatening DR",
    gradeTags: [4],
    verifiedSource: true,
    content:
      "ICDR Grade 4 (PDR) is a sight-threatening stage marked by ischemia-driven neovascularization of the disc (NVD) or elsewhere (NVE), preretinal hemorrhage, vitreous hemorrhage, or tractional fibrovascular membranes. Immediate referral (<1 week) to a vitreoretinal specialist for PRP laser, Anti-VEGF therapy, or vitrectomy assessment is required.",
  },
  {
    docId: "PREDICTRX-MED-01",
    title: "Medication Safeguard — Early Worsening with Rapid HbA1c Reduction",
    source: "ADA Standards of Care in Diabetes",
    category: "Medication Safeguard",
    gradeTags: [1, 2, 3, 4],
    verifiedSource: true,
    content:
      "Rapid, aggressive lowering of HbA1c (>1.5–2.0% drop within 3 months), particularly when initiating intensive insulin or high-potency GLP-1 receptor agonists in patients with pre-existing Moderate-to-Severe NPDR, can trigger transient early worsening of diabetic retinopathy. Verify retinal status before rapid intensification and pace reduction gradually.",
  },
  {
    docId: "PREDICTRX-MED-02",
    title: "Medication Safeguard — Thiazolidinediones & Macular Edema Risk",
    source: "PredictRx Pharmacovigilance & Ophthalmology Drug Safety KB",
    category: "Medication Safeguard",
    gradeTags: [2, 3, 4],
    verifiedSource: true,
    content:
      "Thiazolidinediones (pioglitazone, rosiglitazone) can induce systemic fluid retention and vascular permeability, increasing Diabetic Macular Edema risk in patients with Referable DR (Grade >= 2). Review therapy with endocrinology if macular hard exudates or visual blurring are present.",
  },
  {
    docId: "PREDICTRX-MED-03",
    title: "Medication Safeguard — Fenofibrate & RAS Blockade Protection",
    source: "ACCORD-Eye & FIELD Clinical Trial Evidence",
    category: "Medication Safeguard",
    gradeTags: [1, 2, 3],
    verifiedSource: true,
    content:
      "FIELD and ACCORD-Eye trials demonstrated that fenofibrate reduces progression of existing Non-Proliferative Diabetic Retinopathy and need for laser therapy, while ACE inhibitors or ARBs provide dual renoprotective and retinoprotective vascular benefits in hypertensive NPDR.",
  },
  {
    docId: "PREDICTRX-MED-04",
    title: "Medication Safeguard — Antithrombotic Caution in Active PDR",
    source: "ETDRS Aspirin Report & Vitreoretinal Hemorrhage Protocol",
    category: "Medication Safeguard",
    gradeTags: [3, 4],
    verifiedSource: true,
    content:
      "While low-dose aspirin for cardiovascular prevention is not contraindicated in NPDR, patients with active Proliferative DR (Grade 4) or recent vitreous hemorrhage receiving high-intensity dual antiplatelet therapy or anticoagulants require coordinated cardiology-ophthalmology review prior to surgery or injection.",
  },
  {
    docId: "PREDICTRX-CV-01",
    title: "Systemic Link — Retinal Microvasculature & Cardiovascular Risk",
    source: "AHA/ACC Microvascular Biomarker Consensus",
    category: "Systemic & CV Risk",
    gradeTags: [2, 3, 4],
    verifiedSource: true,
    content:
      "Patients with Referable DR (Moderate-to-Severe NPDR or PDR) show elevated incidence of ischemic stroke, heart failure, and coronary heart disease. Detection of Grade >= 2 DR warrants systemic cardiovascular auditing (ECG, lipid panel, blood pressure target <130/80 mmHg).",
  },
  {
    docId: "PREDICTRX-RENAL-01",
    title: "Systemic Link — Diabetic Retinopathy & Nephropathy Concordance",
    source: "KDIGO & ADA Microvascular Complication Guidelines",
    category: "Systemic & CV Risk",
    gradeTags: [2, 3, 4],
    verifiedSource: true,
    content:
      "Retinal and glomerular capillaries share basement membrane thickening and endothelial injury pathways. Screen urine Albumin-to-Creatinine Ratio (uACR) and eGFR for patients flagged with Referable DR (Grade >= 2).",
  },
  {
    docId: "PREDICTRX-SAFE-01",
    title: "AI Governance — Human-in-the-Loop & Data Sovereignty Safeguards",
    source: "PredictRX Responsible AI Protocol",
    category: "AI Governance",
    gradeTags: [0, 1, 2, 3, 4],
    verifiedSource: true,
    content:
      "Automated diabetic retinopathy screening enforces four safeguards: pre-inference OOD and blur rejection, mandatory HITL escalation when confidence <70% or VTDR (Grade >= 3) is predicted, citation-backed clinical synthesis, and zero-PHI handling prior to specialist verification.",
  },
];

/**
 * Local frontend-only keyword matcher for Knowledge Base / RAG Q&A demonstration.
 */
export function runDemoRagSearch(question: string): {
  matched: KnowledgeArticle[];
  summary: string;
} {
  const terms = question
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((t) => t.length >= 3);

  if (terms.length === 0) {
    return { matched: [], summary: "Enter a clinical keyword or question to search the local demonstration corpus." };
  }

  const scored = KNOWLEDGE_ARTICLES.map((doc) => {
    const haystack = `${doc.docId} ${doc.title} ${doc.category} ${doc.content}`.toLowerCase();
    const hits = terms.reduce(
      (acc, term) => (haystack.includes(term) ? acc + 1 : acc),
      0
    );
    return { doc, hits };
  })
    .filter((item) => item.hits > 0)
    .sort((a, b) => b.hits - a.hits);

  if (scored.length === 0) {
    return {
      matched: [],
      summary:
        "No matching curated guideline found in the local demonstration corpus. In production, the upgraded hybrid RAG service will return an explicit out-of-scope refusal.",
    };
  }

  const top = scored.slice(0, 3).map((s) => s.doc);
  const summary = `Demo Keyword Match [${top.map((d) => d.docId).join(", ")}]: ${top[0].content}`;
  return { matched: top, summary };
}
