import type { IcdrGrade, ModelVariant } from "@/types/retinal";

export type BackendModuleStatus = "completed" | "skipped" | "failed";

export type ValidationCategory = "valid" | "low_quality" | "ood" | "invalid";

export interface ValidationSummary {
  is_valid: boolean;
  category: ValidationCategory;
  reason: string;
  passed_checks: string[];
  failed_checks: string[];
  metrics: Record<string, unknown>;
  thresholds: Record<string, unknown>;
}

export interface ImageDimensions {
  width: number;
  height: number;
}

export interface ProbabilityItem {
  grade: IcdrGrade;
  label: string;
  probability: number;
  percentage: number;
}

export interface ModelMetadataPayload {
  variant: string;
  architecture: string;
  device: string;
  use_ben_graham: boolean;
}

export interface GradCAMPayload {
  target_class: number;
  target_class_label: string;
  target_layer: string;
  activation_shape: number[];
  heatmap_dimensions: ImageDimensions;
  overlay_opacity: number;
  heatmap_data_url: string;
  overlay_data_url: string;
}

export interface PredictionModuleOutput {
  status: "completed";
  analysis_id: string;
  predicted_grade: IcdrGrade;
  predicted_label: string;
  confidence: number;
  confidence_percentage: number;
  probabilities: ProbabilityItem[];
  model: ModelMetadataPayload;
  warnings: string[];
  duration_ms: number;
}

export interface ExplainabilityModuleOutput {
  status: BackendModuleStatus;
  reason: string | null;
  error: string | null;
  gradcam: GradCAMPayload | null;
  duration_ms: number;
}

export interface VisualReferenceMatchItem {
  retrieval_rank: number;
  case_id: string;
  dataset_name: string;
  similarity_score: number;
  distance: number;
  icdr_grade: IcdrGrade | null;
  icdr_label: string | null;
  image_reference: string | null;
  metadata: Record<string, unknown>;
}

export interface VisualRetrievalModuleOutput {
  status: BackendModuleStatus;
  reason: string | null;
  error: string | null;
  query_id: string | null;
  query_embedding_model: string | null;
  query_embedding_version: string | null;
  embedding_dimension: number | null;
  model_fingerprint: string | null;
  distance_metric: string | null;
  index_version: string | null;
  total_reference_cases_searched: number | null;
  requested_top_k: number | null;
  returned_count: number;
  no_relevant_match: boolean | null;
  similar_cases: VisualReferenceMatchItem[];
  warnings: string[];
  clinical_restrictions: string[];
  duration_ms: number;
}

export interface VerifiedCitationItem {
  citation_id: string;
  chunk_id: string;
  document_id: string;
  document_title: string;
  organization: string | null;
  publication_year: number | null;
  page_number: number | null;
  section: string;
  source_url: string | null;
  supporting_excerpt: string;
}

export interface RetrievedChunkItem {
  chunk_id: string;
  document_id: string;
  document_title: string;
  page_number: number | null;
  section: string;
  content: string;
  rank: number;
  rrf_score: number;
  semantic_score: number;
  bm25_score: number;
  semantic_rank: number | null;
  bm25_rank: number | null;
}

export interface RetrievalMetadata {
  embedding_model: string;
  vector_backend: string;
  generation_mode: string;
  total_indexed_chunks: number;
  total_indexed_documents: number;
  conflict_detected: boolean;
}

export type ClinicalAnswerStatus =
  | "grounded"
  | "retrieval_only"
  | "insufficient_evidence";

export interface ClinicalEvidenceModuleOutput {
  status: BackendModuleStatus;
  reason: string | null;
  error: string | null;
  query_id: string | null;
  question: string | null;
  answer_status: ClinicalAnswerStatus | null;
  evidence_sufficient: boolean | null;
  abstention_reason: string | null;
  answer: string | null;
  citations: VerifiedCitationItem[];
  retrieved_chunks: RetrievedChunkItem[];
  retrieval_metadata: RetrievalMetadata | null;
  limitations: string[];
  duration_ms: number;
}

export interface UnifiedAnalysisResponse {
  request_id: string;
  status: "completed" | "partial";
  validation: ValidationSummary;
  image_dimensions: ImageDimensions;
  analysis: {
    prediction: PredictionModuleOutput;
    explainability: ExplainabilityModuleOutput;
    visual_retrieval: VisualRetrievalModuleOutput;
    clinical_evidence: ClinicalEvidenceModuleOutput;
  };
  metadata: {
    validation_duration_ms: number;
    shared_preprocessing_reused: boolean;
    model_variant_requested: string;
    use_ben_graham: boolean;
    top_k_requested: number;
    icdr_grade_filter: number | null;
  };
  limitations: string[];
  clinical_disclaimer: string;
  processing_duration_ms: number;
  scan_id?: string | null;
  scan_ref?: string | null;
  persisted_analysis_id?: string | null;
  analysis_ref?: string | null;
  patient_id?: string | null;
  patient_ref?: string | null;
  clinic_id?: string | null;
  ai_screening_consent_version?: string | null;
  clinical_storage_consent_version?: string | null;
}

export interface ClinicalRagQueryRequest {
  question: string;
  top_k?: number;
  include_sources?: boolean;
}

export interface ClinicalRagQueryResponse {
  query_id: string;
  question: string;
  answer: string;
  answer_status: ClinicalAnswerStatus;
  evidence_sufficient: boolean;
  abstention_reason: string | null;
  retrieved_chunks: RetrievedChunkItem[];
  citations: VerifiedCitationItem[];
  retrieval_metadata: RetrievalMetadata;
  limitations: string[];
  processing_duration_ms: number;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app_name: string;
  version: string;
  environment: string;
  timestamp: string;
  model: {
    ready: boolean;
    status: string;
    active_variant: string;
    available_variants: Record<string, boolean>;
    checkpoint_path: string;
    checkpoint_exists: boolean;
    error: string | null;
  };
  device: {
    configured: string;
    resolved: string;
    cuda_available: boolean;
    device_name: string;
  };
  database?: {
    configured: boolean;
    connected: boolean;
    status: string;
  } | null;
  storage?: {
    backend: string;
    ready: boolean;
    durable: boolean;
    status: string;
  } | null;
}

export interface BackendStructuredErrorBody {
  detail?:
    | string
    | {
        code?: string;
        message?: string;
        validation?: ValidationSummary | null;
      }
    | Array<{ msg?: string; loc?: Array<string | number> }>;
}

export interface UnifiedAnalysisSubmitParams {
  file: File;
  modelVariant?: ModelVariant;
  clinicalQuestion?: string;
  topK?: number;
  icdrGrade?: IcdrGrade | null;
  useBenGraham?: boolean;
  includeGradcam?: boolean;
  overlayOpacity?: number;
  patientId?: string;
  clinicId?: string;
  eyeSide?: string;
  persistScan?: boolean;
  idempotencyKey?: string;
  csrfToken?: string | null;
}

export type StakeholderRole =
  | "super_admin"
  | "clinic_admin"
  | "ophthalmologist"
  | "technician"
  | "researcher"
  | "patient";

export interface ClinicMembershipSummary {
  membership_id: string;
  clinic_id: string;
  clinic_name: string;
  clinic_slug: string;
  role: string;
  membership_status: string;
}

export interface AuthenticatedUser {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  is_active: boolean;
  is_verified: boolean;
  system_role: StakeholderRole | null;
  roles: string[];
  clinic_memberships: ClinicMembershipSummary[];
  created_at: string;
  last_login_at: string | null;
}

export interface AuthSessionResponse {
  authenticated: boolean;
  user: AuthenticatedUser;
  csrf_token: string;
  access_expires_at: string;
  message?: string | null;
}

export interface CurrentUserMeResponse {
  authenticated: boolean;
  user: AuthenticatedUser;
  csrf_token: string;
}

export interface CsrfTokenResponse {
  csrf_token: string;
}

export interface LogoutResponse {
  authenticated: boolean;
  message: string;
}

export interface RegisterPatientRequest {
  full_name: string;
  email: string;
  password: string;
  password_confirmation: string;
  phone?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
  remember_me?: boolean;
}

export type PatientSex = "female" | "male" | "other" | "prefer_not_to_say";
export type AssociationStatus = "active" | "inactive" | "revoked" | "transferred";
export type HistoryEntrySource = "patient_reported" | "clinician_verified";
export type DiabetesType =
  | "none"
  | "type_1"
  | "type_2"
  | "gestational"
  | "other"
  | "unknown";
export type ConsentType =
  | "ai_screening"
  | "clinical_data_storage"
  | "clinic_sharing"
  | "research_deidentified";
export type ConsentStatus = "granted" | "withdrawn";

export interface PatientClinicAssociationSummary {
  association_id: string;
  clinic_id: string;
  clinic_name: string;
  clinic_slug: string;
  association_status: AssociationStatus | string;
  enrolled_at: string;
  ended_at: string | null;
}

export interface PatientProfileResponse {
  id: string;
  user_id: string;
  patient_ref: string;
  display_name: string;
  date_of_birth: string | null;
  sex: PatientSex | null;
  contact_phone: string | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  clinic_associations: PatientClinicAssociationSummary[];
}

export interface PatientProfileCreatePayload {
  display_name?: string;
  date_of_birth?: string | null;
  sex?: PatientSex | null;
  contact_phone?: string | null;
  emergency_contact_name?: string | null;
  emergency_contact_phone?: string | null;
}

export type PatientProfileUpdatePayload = PatientProfileCreatePayload;

export interface MedicalHistoryPayload {
  diabetes_type?: DiabetesType | null;
  diabetes_duration_years?: number | null;
  existing_diagnoses?: string[];
  medical_conditions?: string[];
  family_history?: string[];
  current_medications?: string[];
  allergies?: string[];
  clinical_notes?: string | null;
}

export interface MedicalHistoryResponse {
  id: string;
  patient_id: string;
  clinic_id: string | null;
  entry_source: HistoryEntrySource;
  diabetes_type: DiabetesType | null;
  diabetes_duration_years: number | null;
  existing_diagnoses: string[];
  medical_conditions: string[];
  family_history: string[];
  current_medications: string[];
  allergies: string[];
  clinical_notes: string | null;
  recorded_by_user_id: string | null;
  verified_by_user_id: string | null;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConsentGrantPayload {
  consent_type: ConsentType;
  purpose: string;
  document_version: string;
  clinic_id?: string | null;
}

export interface ConsentWithdrawPayload {
  withdrawal_reason?: string | null;
}

export interface ConsentRecordResponse {
  id: string;
  patient_id: string;
  clinic_id: string | null;
  consent_type: ConsentType;
  purpose: string;
  document_version: string;
  status: ConsentStatus;
  granted_at: string;
  withdrawn_at: string | null;
  withdrawal_reason: string | null;
  recorded_by_user_id: string | null;
  withdrawn_by_user_id: string | null;
  created_at: string;
}

export interface ConsentTypeEffectiveStatus {
  consent_type: ConsentType;
  is_granted_active: boolean;
  latest_status: ConsentStatus | null;
  latest_document_version: string | null;
  latest_consent_id: string | null;
  updated_at: string | null;
}

export interface PatientConsentHistoryResponse {
  patient_id: string;
  effective_statuses: ConsentTypeEffectiveStatus[];
  history: ConsentRecordResponse[];
}

export interface ClinicPatientDirectoryItem {
  patient_id: string;
  patient_ref: string;
  display_name: string;
  association_status: string;
  enrolled_at: string;
  date_of_birth: string | null;
  sex: PatientSex | null;
  ai_screening_consent_granted: boolean;
  clinical_data_storage_consent_granted: boolean;
}

export interface ClinicPatientDirectoryResponse {
  clinic_id: string;
  clinic_name: string;
  caller_role: string;
  patients: ClinicPatientDirectoryItem[];
}

export interface ClinicPatientDetailResponse {
  clinic_id: string;
  clinic_name: string;
  caller_role: string;
  profile: PatientProfileResponse;
  consents: PatientConsentHistoryResponse;
  medical_history_access_granted: boolean;
  medical_histories: MedicalHistoryResponse[];
}

export interface ClinicPatientAssociationCreatePayload {
  patient_ref?: string | null;
  patient_id?: string | null;
  notes?: string | null;
}

export interface ScanTimelineEventItem {
  event_id: string;
  scan_id: string;
  scan_ref: string;
  analysis_id: string | null;
  event_type: string;
  status: string;
  detail: string | null;
  occurred_at: string;
}

export interface ScanSummaryItem {
  scan_id: string;
  scan_ref: string;
  patient_id: string;
  patient_ref: string;
  patient_display_name: string;
  clinic_id: string | null;
  clinic_name: string | null;
  eye_side: string | null;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  image_width: number | null;
  image_height: number | null;
  processing_status: string;
  retention_status: string;
  uploaded_at: string;
  ai_screening_consent_version: string | null;
  clinical_storage_consent_version: string | null;
  latest_analysis_id: string | null;
  latest_analysis_ref: string | null;
  latest_analysis_status: string | null;
  predicted_grade: IcdrGrade | null;
  predicted_label: string | null;
  confidence_percentage: number | null;
  image_url: string;
}

export interface ScanHistoryResponse {
  patient_id: string;
  patient_ref: string;
  patient_display_name: string;
  total: number;
  limit: number;
  offset: number;
  items: ScanSummaryItem[];
  timeline: ScanTimelineEventItem[];
}

export interface PersistedArtifactSummary {
  artifact_id: string;
  artifact_type: string;
  mime_type: string | null;
  file_size_bytes: number | null;
  checksum_sha256: string | null;
  content_url: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface PersistedAnalysisDetailResponse {
  analysis_id: string;
  analysis_ref: string;
  request_id: string;
  scan: ScanSummaryItem;
  model_variant: string;
  model_version: string;
  predicted_grade: IcdrGrade | null;
  predicted_label: string | null;
  confidence: number | null;
  confidence_percentage: number | null;
  probabilities: ProbabilityItem[];
  analysis_status: string;
  validation: ValidationSummary;
  explainability_status: string;
  visual_rag_status: string;
  clinical_rag_status: string;
  warnings: string[];
  limitations: string[];
  clinical_disclaimer: string;
  processing_duration_ms: number | null;
  error_code: string | null;
  error_message: string | null;
  artifacts: PersistedArtifactSummary[];
  events: ScanTimelineEventItem[];
  created_at: string;
  completed_at: string | null;
}
