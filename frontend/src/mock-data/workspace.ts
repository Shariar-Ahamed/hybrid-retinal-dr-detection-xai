import type {
  AnalysisRecord,
  EyeSide,
  IcdrGrade,
  ModelVariant,
  NotificationItem,
  PatientRecord,
  ReportRecord,
  SampleFundusOption,
} from "@/types/retinal";

export const SAMPLE_FUNDUS_OPTIONS: SampleFundusOption[] = [
  {
    id: "sample-mild",
    label: "Demo Sample A — Subtle Microaneurysms",
    description: "Illustrative retinal fundus sample (Mild demonstration profile)",
    imageUrl: "/samples/sample-mild.svg",
    suggestedGrade: 1,
  },
  {
    id: "sample-moderate",
    label: "Demo Sample B — Parafoveal Exudates",
    description: "Illustrative retinal fundus sample (Moderate demonstration profile)",
    imageUrl: "/samples/sample-moderate.svg",
    suggestedGrade: 2,
  },
  {
    id: "sample-severe",
    label: "Demo Sample C — Multi-Quadrant Lesions",
    description: "Illustrative retinal fundus sample (Severe demonstration profile)",
    imageUrl: "/samples/sample-severe.svg",
    suggestedGrade: 3,
  },
];

export const MOCK_PATIENTS: PatientRecord[] = [
  {
    id: "PT-1042",
    name: "Md. Rafiqul Islam",
    age: 58,
    gender: "Male",
    scanCount: 4,
    lastAnalysisDate: "2026-12-10",
    lastGrade: 2,
    reviewStatus: "Pending Review",
    clinicalNotes: "Type 2 DM (11 yrs), HbA1c 8.4%, mild visual blurring",
  },
  {
    id: "PT-1089",
    name: "Nusrat Jahan",
    age: 51,
    gender: "Female",
    scanCount: 3,
    lastAnalysisDate: "2026-12-09",
    lastGrade: 3,
    reviewStatus: "Pending Review",
    clinicalNotes: "Hypertension + Type 2 DM, rapid HbA1c intensification planned",
  },
  {
    id: "PT-1104",
    name: "Kamrul Hasan",
    age: 46,
    gender: "Male",
    scanCount: 2,
    lastAnalysisDate: "2026-12-08",
    lastGrade: 0,
    reviewStatus: "Confirmed",
    clinicalNotes: "Annual screening, controlled glycemia (HbA1c 6.6%)",
  },
  {
    id: "PT-1127",
    name: "Farhana Akter",
    age: 63,
    gender: "Female",
    scanCount: 5,
    lastAnalysisDate: "2026-12-07",
    lastGrade: 4,
    reviewStatus: "Confirmed",
    clinicalNotes: "Long-standing diabetes, prior laser evaluation",
  },
  {
    id: "PT-1153",
    name: "Tariq Mahmud",
    age: 54,
    gender: "Male",
    scanCount: 2,
    lastAnalysisDate: "2026-12-05",
    lastGrade: 1,
    reviewStatus: "Amended",
    clinicalNotes: "Borderline BP 138/86 mmHg, routine follow-up",
  },
];

export const MOCK_ANALYSES: AnalysisRecord[] = [
  {
    id: "ANL-2041",
    patientId: "PT-1042",
    patientName: "Md. Rafiqul Islam",
    age: 58,
    gender: "Male",
    eyeSide: "Right Eye (OD)",
    analyzedAt: "2026-12-10 14:22",
    modelVariant: "efficientnet_b0",
    imageUrl: "/samples/sample-moderate.svg",
    imageName: "sample-moderate.svg",
    predictedGrade: 2,
    confidence: 81.4,
    probabilities: [3.2, 9.8, 81.4, 4.5, 1.1],
    reviewStatus: "Pending Review",
    qualityStatus: "valid",
    clinicalNotes: "Type 2 DM (11 yrs), HbA1c 8.4%, mild visual blurring",
    ragAnswer:
      "Demonstration Clinical RAG summary: Moderate NPDR represents the threshold for Referable DR [ICDR-G2]. Priority ophthalmology referral within 3–6 months including OCT to exclude macular edema is recommended, alongside thiazolidinedione medication review [PREDICTRX-MED-02].",
    ragReferences: [
      {
        docId: "ICDR-G2",
        title: "ICDR Grade 2 — Moderate NPDR (Referable DR)",
        source: "ICDR & ETDRS Clinical Triage Protocol",
        category: "Referable DR Triage",
        excerpt:
          "Priority referral to an ophthalmologist within 3 to 6 months including OCT to rule out Diabetic Macular Edema (DME) is indicated.",
        relevanceScore: 0.94,
      },
      {
        docId: "PREDICTRX-MED-02",
        title: "Thiazolidinediones & Macular Edema Risk",
        source: "PredictRx Pharmacovigilance KB",
        category: "Medication Safeguard",
        excerpt:
          "Thiazolidinediones can increase Diabetic Macular Edema risk in Referable DR (Grade >= 2). Review therapy with endocrinology.",
        relevanceScore: 0.87,
      },
    ],
    similarCases: [
      {
        id: "DEMO-CASE-208",
        grade: 2,
        gradeName: "Moderate NPDR",
        similarityLabel: "Demo Match: 91%",
        lesionSummary: "Multiple dot-blot hemorrhages + parafoveal hard exudates.",
        outcomeSummary: "Demonstrates 3-month priority ophthalmology + OCT pathway.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-215",
        grade: 2,
        gradeName: "Moderate NPDR",
        similarityLabel: "Demo Match: 86%",
        lesionSummary: "Intraretinal hemorrhages in 2 quadrants + 1 cotton-wool spot.",
        outcomeSummary: "Demonstrates referable DR confirmation & renal uACR check.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-104",
        grade: 1,
        gradeName: "Mild NPDR",
        similarityLabel: "Demo Match: 74%",
        lesionSummary: "Isolated temporal microaneurysms without exudates.",
        outcomeSummary: "Demonstrates 6–12 month repeat fundus monitoring.",
        verifiedLabel: "Mock Reference Card",
      },
    ],
  },
  {
    id: "ANL-2039",
    patientId: "PT-1089",
    patientName: "Nusrat Jahan",
    age: 51,
    gender: "Female",
    eyeSide: "Left Eye (OS)",
    analyzedAt: "2026-12-09 16:40",
    modelVariant: "densenet121",
    imageUrl: "/samples/sample-severe.svg",
    imageName: "sample-severe.svg",
    predictedGrade: 3,
    confidence: 68.2,
    probabilities: [1.5, 4.1, 18.2, 68.2, 8.0],
    reviewStatus: "Pending Review",
    qualityStatus: "valid",
    clinicalNotes: "Hypertension + Type 2 DM, rapid HbA1c intensification planned",
    ragAnswer:
      "Demonstration Clinical RAG summary: Severe NPDR meets Vision-Threatening DR criteria [ICDR-G3] requiring urgent retina specialist referral within 2–4 weeks. Because confidence is <70% and rapid HbA1c lowering is noted, mandatory HITL verification and gradual glycemic pacing apply [PREDICTRX-MED-01].",
    ragReferences: [
      {
        docId: "ICDR-G3",
        title: "ICDR Grade 3 — Severe NPDR (4-2-1 Rule & VTDR)",
        source: "ETDRS & AAO PPP",
        category: "Vision-Threatening DR",
        excerpt:
          "Urgent retina specialist referral within 2 to 4 weeks is mandatory due to >50% 1-year risk of progression to PDR.",
        relevanceScore: 0.96,
      },
      {
        docId: "PREDICTRX-MED-01",
        title: "Early Worsening with Rapid HbA1c Reduction",
        source: "ADA Standards of Care in Diabetes",
        category: "Medication Safeguard",
        excerpt:
          "Perform dilated retinal verification prior to rapid glycemic intensification and pace HbA1c reduction gradually.",
        relevanceScore: 0.89,
      },
    ],
    similarCases: [
      {
        id: "DEMO-CASE-305",
        grade: 3,
        gradeName: "Severe NPDR",
        similarityLabel: "Demo Match: 89%",
        lesionSummary: "4-quadrant diffuse hemorrhages + venous beading.",
        outcomeSummary: "Demonstrates urgent 2-week retina referral.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-312",
        grade: 3,
        gradeName: "Severe NPDR",
        similarityLabel: "Demo Match: 83%",
        lesionSummary: "Prominent IRMA in nasal/temporal quadrants.",
        outcomeSummary: "Demonstrates urgent specialist evaluation.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-208",
        grade: 2,
        gradeName: "Moderate NPDR",
        similarityLabel: "Demo Match: 72%",
        lesionSummary: "Dot-blot hemorrhages + hard exudate cluster.",
        outcomeSummary: "Demonstrates referable DR boundary case.",
        verifiedLabel: "Mock Reference Card",
      },
    ],
  },
  {
    id: "ANL-2035",
    patientId: "PT-1104",
    patientName: "Kamrul Hasan",
    age: 46,
    gender: "Male",
    eyeSide: "Right Eye (OD)",
    analyzedAt: "2026-12-08 11:05",
    modelVariant: "efficientnet_b0",
    imageUrl: "/samples/sample-mild.svg",
    imageName: "sample-mild.svg",
    predictedGrade: 0,
    confidence: 92.6,
    probabilities: [92.6, 5.4, 1.4, 0.4, 0.2],
    reviewStatus: "Confirmed",
    qualityStatus: "valid",
    clinicalNotes: "Annual screening, controlled glycemia (HbA1c 6.6%)",
    ragAnswer:
      "Demonstration Clinical RAG summary: ICDR Grade 0 indicates no apparent microvascular lesions [ICDR-G0]. Continue routine 12–24 month fundus screening and standard metabolic targets.",
    ragReferences: [
      {
        docId: "ICDR-G0",
        title: "ICDR Grade 0 — No Apparent Diabetic Retinopathy",
        source: "International Clinical Diabetic Retinopathy Scale",
        category: "Diagnosis & Grading",
        excerpt:
          "Standard recommendation is annual or biennial retinal screening alongside routine HbA1c (<7.0%) and BP control.",
        relevanceScore: 0.93,
      },
    ],
    similarCases: [
      {
        id: "DEMO-CASE-001",
        grade: 0,
        gradeName: "No DR",
        similarityLabel: "Demo Match: 95%",
        lesionSummary: "Healthy macula, uniform vessel caliber, zero microaneurysms.",
        outcomeSummary: "Demonstrates 12-month routine follow-up clearance.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-002",
        grade: 0,
        gradeName: "No DR",
        similarityLabel: "Demo Match: 91%",
        lesionSummary: "Normal optic cup-to-disc ratio and intact vascular arcades.",
        outcomeSummary: "Demonstrates routine annual screening.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-104",
        grade: 1,
        gradeName: "Mild NPDR",
        similarityLabel: "Demo Match: 70%",
        lesionSummary: "Isolated temporal microaneurysms.",
        outcomeSummary: "Demonstrates early preventive boundary case.",
        verifiedLabel: "Mock Reference Card",
      },
    ],
  },
  {
    id: "ANL-2031",
    patientId: "PT-1127",
    patientName: "Farhana Akter",
    age: 63,
    gender: "Female",
    eyeSide: "Left Eye (OS)",
    analyzedAt: "2026-12-07 09:50",
    modelVariant: "resnet50",
    imageUrl: "/samples/sample-severe.svg",
    imageName: "sample-severe.svg",
    predictedGrade: 4,
    confidence: 86.1,
    probabilities: [0.6, 1.3, 3.8, 8.2, 86.1],
    reviewStatus: "Confirmed",
    qualityStatus: "valid",
    clinicalNotes: "Long-standing diabetes, prior laser evaluation",
    ragAnswer:
      "Demonstration Clinical RAG summary: Proliferative DR (Grade 4) is an emergency VTDR stage [ICDR-G4] requiring immediate vitreoretinal evaluation (<1 week) and coordinated antithrombotic caution if applicable [PREDICTRX-MED-04].",
    ragReferences: [
      {
        docId: "ICDR-G4",
        title: "ICDR Grade 4 — Proliferative DR (Emergency VTDR)",
        source: "DRCR.net & AAO Vitreoretinal Guidelines",
        category: "Vision-Threatening DR",
        excerpt:
          "Immediate referral (<1 week) to a vitreoretinal specialist for PRP laser, Anti-VEGF, or vitrectomy assessment is required.",
        relevanceScore: 0.97,
      },
    ],
    similarCases: [
      {
        id: "DEMO-CASE-401",
        grade: 4,
        gradeName: "Proliferative DR",
        similarityLabel: "Demo Match: 90%",
        lesionSummary: "Neovascularization of the disc (NVD) + preretinal hemorrhage.",
        outcomeSummary: "Demonstrates immediate anti-VEGF + PRP initiation.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-409",
        grade: 4,
        gradeName: "Proliferative DR",
        similarityLabel: "Demo Match: 85%",
        lesionSummary: "Peripheral NVE tufts + early fibrovascular traction.",
        outcomeSummary: "Demonstrates emergency vitreoretinal referral.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-305",
        grade: 3,
        gradeName: "Severe NPDR",
        similarityLabel: "Demo Match: 76%",
        lesionSummary: "4-quadrant diffuse hemorrhages + venous beading.",
        outcomeSummary: "Demonstrates urgent 2-week retina referral.",
        verifiedLabel: "Mock Reference Card",
      },
    ],
  },
  {
    id: "ANL-2026",
    patientId: "PT-1153",
    patientName: "Tariq Mahmud",
    age: 54,
    gender: "Male",
    eyeSide: "Right Eye (OD)",
    analyzedAt: "2026-12-05 15:18",
    modelVariant: "efficientnet_b0",
    imageUrl: "/samples/sample-mild.svg",
    imageName: "sample-mild.svg",
    predictedGrade: 1,
    confidence: 77.5,
    probabilities: [14.2, 77.5, 6.3, 1.5, 0.5],
    reviewStatus: "Amended",
    qualityStatus: "valid",
    clinicalNotes: "Borderline BP 138/86 mmHg, routine follow-up",
    ragAnswer:
      "Demonstration Clinical RAG summary: Mild NPDR [ICDR-G1] is characterized by isolated microaneurysms with 6–12 month repeat retinal imaging and metabolic/BP optimization.",
    ragReferences: [
      {
        docId: "ICDR-G1",
        title: "ICDR Grade 1 — Mild NPDR",
        source: "ICDR & AAO Preferred Practice Pattern",
        category: "Diagnosis & Grading",
        excerpt:
          "Repeat retinal examination is recommended within 6 to 12 months alongside glycemic and blood pressure optimization.",
        relevanceScore: 0.91,
      },
    ],
    similarCases: [
      {
        id: "DEMO-CASE-104",
        grade: 1,
        gradeName: "Mild NPDR",
        similarityLabel: "Demo Match: 88%",
        lesionSummary: "2 isolated temporal microaneurysms.",
        outcomeSummary: "Demonstrates 6–12 month repeat fundus exam.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-109",
        grade: 1,
        gradeName: "Mild NPDR",
        similarityLabel: "Demo Match: 82%",
        lesionSummary: "Scattered punctate microaneurysms in superior arcade.",
        outcomeSummary: "Demonstrates blood pressure & lipid monitoring.",
        verifiedLabel: "Mock Reference Card",
      },
      {
        id: "DEMO-CASE-001",
        grade: 0,
        gradeName: "No DR",
        similarityLabel: "Demo Match: 71%",
        lesionSummary: "Healthy macula and uniform vessel caliber.",
        outcomeSummary: "Demonstrates routine baseline comparison.",
        verifiedLabel: "Mock Reference Card",
      },
    ],
  },
];

export const MOCK_REPORTS: ReportRecord[] = MOCK_ANALYSES.map((a, idx) => ({
  id: `RPT-${3100 + idx}`,
  analysisId: a.id,
  patientId: a.patientId,
  patientName: a.patientName,
  eyeSide: a.eyeSide,
  generatedAt: a.analyzedAt,
  grade: a.predictedGrade,
  confidence: a.confidence,
  reviewStatus: a.reviewStatus,
  reviewerName:
    a.reviewStatus === "Pending Review"
      ? "Awaiting Ophthalmologist"
      : "Dr. S. Rahman (Demo Reviewer)",
}));

export const MOCK_NOTIFICATIONS: NotificationItem[] = [
  {
    id: "n-1",
    title: "ANL-2039 flagged for urgent VTDR review (Demo)",
    time: "12m ago",
    tone: "warning",
  },
  {
    id: "n-2",
    title: "Frontend running in offline demonstration mode",
    time: "1h ago",
    tone: "primary",
  },
  {
    id: "n-3",
    title: "Report RPT-3102 marked Confirmed (Demo)",
    time: "1d ago",
    tone: "success",
  },
];

/**
 * Generates a deterministic yet varied demonstration AnalysisRecord from user input
 * so `/analyze` never returns one hardcoded result for every upload.
 */
export function buildDemoAnalysisRecord(params: {
  id: string;
  patientId: string;
  patientName: string;
  age: number;
  gender: "Male" | "Female" | "Other";
  eyeSide: EyeSide;
  modelVariant: ModelVariant;
  imageUrl: string;
  imageName: string;
  clinicalNotes: string;
  suggestedGrade?: IcdrGrade;
}): AnalysisRecord {
  const seedStr = `${params.imageName}|${params.modelVariant}|${params.patientId}|${params.clinicalNotes}`;
  let hash = 0;
  for (let i = 0; i < seedStr.length; i += 1) {
    hash = (hash * 31 + seedStr.charCodeAt(i)) % 100000;
  }

  const grade: IcdrGrade =
    params.suggestedGrade ?? ((hash % 5) as IcdrGrade);

  // Build varied softmax-like distribution summing to 100%
  const rawWeights = [8, 10, 10, 8, 6];
  rawWeights[grade] = 52 + (hash % 24);
  const sum = rawWeights.reduce((acc, v) => acc + v, 0);
  const probabilities = rawWeights.map((w) =>
    Number(((w / sum) * 100).toFixed(1))
  );
  const diff = Number(
    (100 - probabilities.reduce((acc, v) => acc + v, 0)).toFixed(1)
  );
  probabilities[grade] = Number((probabilities[grade] + diff).toFixed(1));
  const confidence = probabilities[grade];

  const template =
    MOCK_ANALYSES.find((item) => item.predictedGrade === grade) ??
    MOCK_ANALYSES[0];

  const now = new Date();
  const formattedTime = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(
    now.getDate()
  ).padStart(2, "0")} ${String(now.getHours()).padStart(2, "0")}:${String(
    now.getMinutes()
  ).padStart(2, "0")}`;

  return {
    id: params.id,
    patientId: params.patientId,
    patientName: params.patientName,
    age: params.age,
    gender: params.gender,
    eyeSide: params.eyeSide,
    analyzedAt: formattedTime,
    modelVariant: params.modelVariant,
    imageUrl: params.imageUrl,
    imageName: params.imageName,
    predictedGrade: grade,
    confidence,
    probabilities,
    reviewStatus: "Pending Review",
    qualityStatus: "valid",
    clinicalNotes: params.clinicalNotes || "No additional clinical notes provided.",
    ragAnswer: template.ragAnswer,
    ragReferences: template.ragReferences,
    similarCases: template.similarCases,
    isUserCreatedDemo: true,
  };
}
