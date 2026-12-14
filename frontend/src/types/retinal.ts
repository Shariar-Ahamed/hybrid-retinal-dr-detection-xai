export type IcdrGrade = 0 | 1 | 2 | 3 | 4;

export type SeverityTone = "success" | "info" | "warning" | "orange" | "danger";

export type QualityCheckState =
  | "idle"
  | "checking"
  | "valid"
  | "low_quality"
  | "ood"
  | "invalid";

export type ReviewStatus = "Pending Review" | "Confirmed" | "Amended";

export type EyeSide = "Left Eye (OS)" | "Right Eye (OD)" | "Bilateral (OU)";

export type ModelVariant = "efficientnet_b0" | "densenet121" | "resnet50";

export interface IcdrStageInfo {
  grade: IcdrGrade;
  code: string;
  name: string;
  shortName: string;
  triageLevel: string;
  triagePriority: string;
  referralWindow: string;
  referableDr: boolean;
  vtdr: boolean;
  tone: SeverityTone;
  biomarkers: string[];
  clinicalAction: string;
  safeguardNote: string;
}

export interface RagDemoQuery {
  id: string;
  label: string;
  question: string;
  docId: string;
  source: string;
  title: string;
  excerpt: string;
  relevanceLabel: string;
}

export interface SimilarCaseDemo {
  id: string;
  grade: IcdrGrade;
  gradeName: string;
  similarityLabel: string;
  lesionSummary: string;
  outcomeSummary: string;
  verifiedLabel: string;
}

export interface PatientRecord {
  id: string;
  name: string;
  age: number;
  gender: "Male" | "Female" | "Other";
  scanCount: number;
  lastAnalysisDate: string;
  lastGrade: IcdrGrade;
  reviewStatus: ReviewStatus;
  clinicalNotes: string;
}

export interface RagReferenceItem {
  docId: string;
  title: string;
  source: string;
  category: string;
  excerpt: string;
  relevanceScore: number;
}

export interface AnalysisRecord {
  id: string;
  patientId: string;
  patientName: string;
  age: number;
  gender: "Male" | "Female" | "Other";
  eyeSide: EyeSide;
  analyzedAt: string;
  modelVariant: ModelVariant;
  imageUrl: string;
  imageName: string;
  predictedGrade: IcdrGrade;
  confidence: number;
  probabilities: number[];
  reviewStatus: ReviewStatus;
  qualityStatus: Exclude<QualityCheckState, "idle" | "checking">;
  clinicalNotes: string;
  ragAnswer: string;
  ragReferences: RagReferenceItem[];
  similarCases: SimilarCaseDemo[];
  isUserCreatedDemo?: boolean;
}

export interface ReportRecord {
  id: string;
  analysisId: string;
  patientId: string;
  patientName: string;
  eyeSide: EyeSide;
  generatedAt: string;
  grade: IcdrGrade;
  confidence: number;
  reviewStatus: ReviewStatus;
  reviewerName: string;
}

export interface KnowledgeArticle {
  docId: string;
  title: string;
  source: string;
  category:
    | "Diagnosis & Grading"
    | "Referable DR Triage"
    | "Vision-Threatening DR"
    | "Medication Safeguard"
    | "Systemic & CV Risk"
    | "AI Governance";
  gradeTags: IcdrGrade[];
  content: string;
  verifiedSource: boolean;
}

export interface SampleFundusOption {
  id: string;
  label: string;
  description: string;
  imageUrl: string;
  suggestedGrade: IcdrGrade;
}

export interface NotificationItem {
  id: string;
  title: string;
  time: string;
  tone: "warning" | "primary" | "success";
}
