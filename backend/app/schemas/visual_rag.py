"""Pydantic schemas for Visual RAG retinal similarity search endpoints."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.predict import ValidationSummary


class VisualReferenceMatchItem(BaseModel):
    """Single visually similar retinal reference case."""

    retrieval_rank: int = Field(..., ge=1)
    case_id: str
    dataset_name: str
    similarity_score: float = Field(..., ge=-1.0, le=1.0)
    distance: float = Field(..., ge=0.0, le=2.0)
    icdr_grade: Optional[int] = Field(default=None, ge=0, le=4)
    icdr_label: Optional[str] = None
    image_reference: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class VisualSearchResponse(BaseModel):
    """Structured response for POST /api/v1/visual-rag/search."""

    query_id: str
    status: Literal["completed"] = "completed"
    query_embedding_model: str
    query_embedding_version: str
    embedding_dimension: int
    model_fingerprint: str
    distance_metric: str
    index_version: str
    total_reference_cases_searched: int
    requested_top_k: int
    returned_count: int
    no_relevant_match: bool
    validation: ValidationSummary
    results: List[VisualReferenceMatchItem] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    clinical_restrictions: List[str] = Field(default_factory=list)
    processing_duration_ms: float = Field(..., ge=0.0)


class VisualSearchErrorDetail(BaseModel):
    """Sanitized error body for Visual RAG endpoints."""

    code: str
    message: str
    validation: Optional[ValidationSummary] = None
