import type { IcdrStageInfo } from "@/types/retinal";

/**
 * Five-stage ICDR diabetic retinopathy scale grounded in the existing
 * PredictRX Knowledge Base (`app/knowledge_graph.py`).
 */
export const ICDR_STAGES: IcdrStageInfo[] = [
  {
    grade: 0,
    code: "ICDR Grade 0",
    name: "No Apparent DR",
    shortName: "No DR",
    triageLevel: "Routine Screening",
    triagePriority: "Low Priority",
    referralWindow: "12–24 months routine follow-up",
    referableDr: false,
    vtdr: false,
    tone: "success",
    biomarkers: [
      "Intact retinal arterioles, venules, and optic disc margins",
      "No visible microaneurysms, hemorrhages, or lipid exudates",
    ],
    clinicalAction:
      "Continue annual dilated or fundus photography screening with routine glycemic and blood pressure targets.",
    safeguardNote:
      "Pre-inference OOD quality gate verifies sharp focus and warm retinal color spectrum before grading.",
  },
  {
    grade: 1,
    code: "ICDR Grade 1",
    name: "Mild NPDR",
    shortName: "Mild NPDR",
    triageLevel: "Preventive Monitoring",
    triagePriority: "Low-Moderate Priority",
    referralWindow: "6–12 months ophthalmology follow-up",
    referableDr: false,
    vtdr: false,
    tone: "info",
    biomarkers: [
      "Isolated retinal microaneurysms (early capillary outpouchings)",
      "No widespread intraretinal hemorrhages or hard exudates",
    ],
    clinicalAction:
      "Schedule repeat fundus imaging within 6–12 months and optimize HbA1c, blood pressure, and lipid control.",
    safeguardNote:
      "Avoid overly aggressive HbA1c drops (>1.5–2.0% in 3 months) without retinal status review.",
  },
  {
    grade: 2,
    code: "ICDR Grade 2",
    name: "Moderate NPDR",
    shortName: "Moderate NPDR",
    triageLevel: "Referable DR — Priority Screening",
    triagePriority: "Moderate-High Priority",
    referralWindow: "Within 3–6 months (Ophthalmologist + OCT)",
    referableDr: true,
    vtdr: false,
    tone: "warning",
    biomarkers: [
      "Dot-and-blot intraretinal hemorrhages beyond microaneurysms alone",
      "Hard exudates (lipoprotein deposits) and/or cotton-wool spots",
    ],
    clinicalAction:
      "Refer to an ophthalmologist within 3–6 months for dilated exam and OCT to evaluate for Diabetic Macular Edema.",
    safeguardNote:
      "Review thiazolidinedione (e.g., pioglitazone) use for fluid/macular edema risk and screen renal uACR/eGFR.",
  },
  {
    grade: 3,
    code: "ICDR Grade 3",
    name: "Severe NPDR",
    shortName: "Severe NPDR",
    triageLevel: "Vision-Threatening DR — Urgent",
    triagePriority: "High Priority (Urgent)",
    referralWindow: "Within 2–4 weeks (Urgent Retina Specialist)",
    referableDr: true,
    vtdr: true,
    tone: "orange",
    biomarkers: [
      "ETDRS 4-2-1 criteria: >20 hemorrhages in 4 quadrants, venous beading in 2+, or IRMA in 1+",
      "No proliferative neovascularization yet, but high 1-year progression risk",
    ],
    clinicalAction:
      "Trigger mandatory Human-in-the-Loop specialist escalation for dilated exam, OCT, and early intervention planning.",
    safeguardNote:
      "Automated VTDR escalation flag alerts clinician for urgent retina specialist review within 2–4 weeks.",
  },
  {
    grade: 4,
    code: "ICDR Grade 4",
    name: "Proliferative DR (PDR)",
    shortName: "Proliferative DR",
    triageLevel: "Emergency Vision-Threatening DR",
    triagePriority: "Critical Priority (Immediate)",
    referralWindow: "Immediate / < 1 week (Vitreoretinal Care)",
    referableDr: true,
    vtdr: true,
    tone: "danger",
    biomarkers: [
      "Neovascularization of the Disc (NVD) or Elsewhere (NVE)",
      "Preretinal or vitreous hemorrhage and fibrovascular proliferation",
    ],
    clinicalAction:
      "Immediate vitreoretinal specialist referral for Anti-VEGF therapy, panretinal photocoagulation (PRP), or surgical assessment.",
    safeguardNote:
      "Critical HITL escalation; coordinate cardiology-ophthalmology review if high-intensity anticoagulants are active.",
  },
];
