"""Pydantic request and response schemas for the Clinical RAG API."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ClinicalRagQueryRequest(BaseModel):
    """Request body for POST /api/v1/clinical-rag/query."""

    question: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="Clinical question about diabetic retinopathy staging, screening, or management.",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=15,
        description="Maximum number of evidence chunks and citations to return.",
    )
    include_sources: bool = Field(
        default=True,
        description="Whether to include retrieved chunk passages in the response.",
    )

    @field_validator("question")
    @classmethod
    def _strip_and_validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Clinical question must contain at least 3 non-whitespace characters.")
        return cleaned


class VerifiedCitationItem(BaseModel):
    """Traceable citation validated against the ingested clinical corpus."""

    citation_id: str
    chunk_id: str
    document_id: str
    document_title: str
    organization: Optional[str] = None
    publication_year: Optional[int] = None
    page_number: Optional[int] = None
    section: str
    source_url: Optional[str] = None
    supporting_excerpt: str


class RetrievedChunkItem(BaseModel):
    """Retrieved clinical passage with dense, lexical, and fused RRF scores."""

    chunk_id: str
    document_id: str
    document_title: str
    page_number: Optional[int] = None
    section: str
    content: str
    rank: int = Field(..., ge=1)
    rrf_score: float
    semantic_score: float
    bm25_score: float
    semantic_rank: Optional[int] = None
    bm25_rank: Optional[int] = None


class RetrievalMetadata(BaseModel):
    """Runtime metadata about the hybrid retriever and synthesis mode."""

    embedding_model: str
    vector_backend: str
    generation_mode: str
    total_indexed_chunks: int
    total_indexed_documents: int
    conflict_detected: bool


class ClinicalRagQueryResponse(BaseModel):
    """Structured response for POST /api/v1/clinical-rag/query."""

    query_id: str
    question: str
    answer: str
    answer_status: Literal["grounded", "retrieval_only", "insufficient_evidence"]
    evidence_sufficient: bool
    abstention_reason: Optional[str] = None
    retrieved_chunks: List[RetrievedChunkItem] = Field(default_factory=list)
    citations: List[VerifiedCitationItem] = Field(default_factory=list)
    retrieval_metadata: RetrievalMetadata
    limitations: List[str] = Field(default_factory=list)
    processing_duration_ms: float = Field(..., ge=0.0)


class ClinicalRagErrorDetail(BaseModel):
    """Sanitized error payload for Clinical RAG endpoints."""

    code: str
    message: str
