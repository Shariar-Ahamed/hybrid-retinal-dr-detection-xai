"""Pydantic v2 schemas for persisted RetinalScan, AIAnalysis, Artifacts, and Timeline."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, Field


class ScanTimelineEventItem(BaseModel):
    """Operational processing milestone for a retinal scan."""

    event_id: uuid.UUID
    scan_id: uuid.UUID
    scan_ref: str
    analysis_id: Optional[uuid.UUID] = None
    event_type: str
    status: str
    detail: Optional[str] = None
    occurred_at: datetime


class ScanSummaryItem(BaseModel):
    """Persisted scan summary row returned in patient history endpoints (never exposes storage keys)."""

    scan_id: uuid.UUID
    scan_ref: str
    patient_id: uuid.UUID
    patient_ref: str
    patient_display_name: str
    clinic_id: Optional[uuid.UUID] = None
    clinic_name: Optional[str] = None
    eye_side: Optional[str] = None
    original_filename: str
    mime_type: str
    file_size_bytes: int
    image_width: Optional[int] = None
    image_height: Optional[int] = None
    processing_status: str
    retention_status: str
    uploaded_at: datetime
    ai_screening_consent_version: Optional[str] = None
    clinical_storage_consent_version: Optional[str] = None
    latest_analysis_id: Optional[uuid.UUID] = None
    latest_analysis_ref: Optional[str] = None
    latest_analysis_status: Optional[str] = None
    predicted_grade: Optional[int] = None
    predicted_label: Optional[str] = None
    confidence_percentage: Optional[float] = None
    image_url: str


class ScanHistoryResponse(BaseModel):
    """Paginated scan history & operational timeline for a single authorized patient."""

    patient_id: uuid.UUID
    patient_ref: str
    patient_display_name: str
    total: int
    limit: int
    offset: int
    items: List[ScanSummaryItem]
    timeline: List[ScanTimelineEventItem]


class PersistedArtifactSummary(BaseModel):
    """Sanitized artifact descriptor referencing authorized download routes rather than storage keys."""

    artifact_id: uuid.UUID
    artifact_type: str
    mime_type: Optional[str] = None
    file_size_bytes: Optional[int] = None
    checksum_sha256: Optional[str] = None
    content_url: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class PersistedAnalysisDetailResponse(BaseModel):
    """Full persisted AI screening record paired with authorized scan & artifact endpoints."""

    analysis_id: uuid.UUID
    analysis_ref: str
    request_id: str
    scan: ScanSummaryItem
    model_variant: str
    model_version: str
    predicted_grade: Optional[int] = None
    predicted_label: Optional[str] = None
    confidence: Optional[float] = None
    confidence_percentage: Optional[float] = None
    probabilities: List[Dict[str, Any]] = Field(default_factory=list)
    analysis_status: str
    validation: Dict[str, Any]
    explainability_status: str
    visual_rag_status: str
    clinical_rag_status: str
    warnings: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    clinical_disclaimer: str = (
        "AI-assisted diabetic retinopathy screening record only. Does not constitute a "
        "clinician-confirmed diagnosis and requires qualified ophthalmologist review."
    )
    processing_duration_ms: Optional[float] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    artifacts: List[PersistedArtifactSummary] = Field(default_factory=list)
    events: List[ScanTimelineEventItem] = Field(default_factory=list)
    created_at: datetime
    completed_at: Optional[datetime] = None
