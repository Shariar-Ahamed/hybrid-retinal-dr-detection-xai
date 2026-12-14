"""Pydantic response and error schemas for unified POST /api/v1/analysis."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.clinical_rag import (
    RetrievalMetadata,
    RetrievedChunkItem,
    VerifiedCitationItem,
)
from backend.app.schemas.predict import (
    GradCAMPayload,
    ImageDimensions,
    ModelMetadataPayload,
    ProbabilityItem,
    ValidationSummary,
)
from backend.app.schemas.visual_rag import VisualReferenceMatchItem

ModuleStatus = Literal["completed", "skipped", "failed"]


class PredictionModuleOutput(BaseModel):
    """Unified prediction section preserving existing prediction schema semantics."""

    status: Literal["completed"] = "completed"
    analysis_id: str
    predicted_grade: int = Field(..., ge=0, le=4)
    predicted_label: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_percentage: float = Field(..., ge=0.0, le=100.0)
    probabilities: List[ProbabilityItem]
    model: ModelMetadataPayload
    warnings: List[str] = Field(default_factory=list)
    duration_ms: float = Field(..., ge=0.0)


class ExplainabilityModuleOutput(BaseModel):
    """Grad-CAM explainability section with explicit partial-failure/skip state."""

    status: ModuleStatus
    reason: Optional[str] = None
    error: Optional[str] = None
    gradcam: Optional[GradCAMPayload] = None
    duration_ms: float = Field(default=0.0, ge=0.0)


class VisualRetrievalModuleOutput(BaseModel):
    """Visual RAG similar reference-case retrieval section."""

    status: ModuleStatus
    reason: Optional[str] = None
    error: Optional[str] = None
    query_id: Optional[str] = None
    query_embedding_model: Optional[str] = None
    query_embedding_version: Optional[str] = None
    embedding_dimension: Optional[int] = None
    model_fingerprint: Optional[str] = None
    distance_metric: Optional[str] = None
    index_version: Optional[str] = None
    total_reference_cases_searched: Optional[int] = None
    requested_top_k: Optional[int] = None
    returned_count: int = 0
    no_relevant_match: Optional[bool] = None
    similar_cases: List[VisualReferenceMatchItem] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    clinical_restrictions: List[str] = Field(default_factory=list)
    duration_ms: float = Field(default=0.0, ge=0.0)


class ClinicalEvidenceModuleOutput(BaseModel):
    """Clinical RAG evidence-grounded section (runs only when question is supplied)."""

    status: ModuleStatus
    reason: Optional[str] = None
    error: Optional[str] = None
    query_id: Optional[str] = None
    question: Optional[str] = None
    answer_status: Optional[Literal["grounded", "retrieval_only", "insufficient_evidence"]] = None
    evidence_sufficient: Optional[bool] = None
    abstention_reason: Optional[str] = None
    answer: Optional[str] = None
    citations: List[VerifiedCitationItem] = Field(default_factory=list)
    retrieved_chunks: List[RetrievedChunkItem] = Field(default_factory=list)
    retrieval_metadata: Optional[RetrievalMetadata] = None
    limitations: List[str] = Field(default_factory=list)
    duration_ms: float = Field(default=0.0, ge=0.0)


class UnifiedAnalysisPayload(BaseModel):
    """Container grouping all orchestrated AI & RAG modules."""

    prediction: PredictionModuleOutput
    explainability: ExplainabilityModuleOutput
    visual_retrieval: VisualRetrievalModuleOutput
    clinical_evidence: ClinicalEvidenceModuleOutput


class AnalysisMetadata(BaseModel):
    """Execution and optimization telemetry for the orchestrated request."""

    validation_duration_ms: float = Field(..., ge=0.0)
    shared_preprocessing_reused: bool
    model_variant_requested: str
    use_ben_graham: bool
    top_k_requested: int
    icdr_grade_filter: Optional[int] = None


class UnifiedAnalysisResponse(BaseModel):
    """Complete orchestrated response returned by POST /api/v1/analysis."""

    request_id: str
    status: Literal["completed", "partial"]
    validation: ValidationSummary
    image_dimensions: ImageDimensions
    analysis: UnifiedAnalysisPayload
    metadata: AnalysisMetadata
    limitations: List[str] = Field(default_factory=list)
    clinical_disclaimer: str = Field(
        default=(
            "Decision-support output only. AI predictions, Grad-CAM maps, visually similar "
            "reference cases, and retrieved guidelines do not constitute a standalone clinical "
            "diagnosis and require qualified ophthalmologist review."
        )
    )
    processing_duration_ms: float = Field(..., ge=0.0)

    # Optional persistent screening metadata populated when persisted to database & private storage
    scan_id: Optional[str] = None
    scan_ref: Optional[str] = None
    persisted_analysis_id: Optional[str] = None
    analysis_ref: Optional[str] = None
    patient_id: Optional[str] = None
    patient_ref: Optional[str] = None
    clinic_id: Optional[str] = None
    ai_screening_consent_version: Optional[str] = None
    clinical_storage_consent_version: Optional[str] = None


class AnalysisErrorDetail(BaseModel):
    """Sanitized error body returned when validation or core prediction fails."""

    code: str
    message: str
    validation: Optional[ValidationSummary] = None
