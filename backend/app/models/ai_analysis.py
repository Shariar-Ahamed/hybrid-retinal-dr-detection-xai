"""AIAnalysis SQLAlchemy model persisting immutable screening prediction & validation records."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, JSONBCompat, utcnow

if TYPE_CHECKING:
    from backend.app.models.analysis_artifact import AnalysisArtifact
    from backend.app.models.retinal_scan import RetinalScan


class AIAnalysis(Base):
    """Persisted execution outcome of the unified HybridDRPredictor analysis orchestrator."""

    __tablename__ = "ai_analyses"
    __table_args__ = (
        CheckConstraint(
            "analysis_status IN ('completed', 'partial', 'failed', 'rejected')",
            name="valid_ai_analysis_status",
        ),
        CheckConstraint(
            "predicted_grade IS NULL OR (predicted_grade >= 0 AND predicted_grade <= 4)",
            name="valid_predicted_grade_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_ref: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    retinal_scan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("retinal_scans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    model_variant: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    predicted_grade: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    predicted_label: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    class_probabilities: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSONBCompat, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    analysis_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    validation_is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    validation_category: Mapped[str] = mapped_column(String(32), nullable=False)
    validation_summary: Mapped[Dict[str, Any]] = mapped_column(JSONBCompat, nullable=False, default=dict)
    explainability_status: Mapped[str] = mapped_column(String(32), nullable=False)
    visual_rag_status: Mapped[str] = mapped_column(String(32), nullable=False)
    clinical_rag_status: Mapped[str] = mapped_column(String(32), nullable=False)
    warnings: Mapped[List[str]] = mapped_column(JSONBCompat, nullable=False, default=list)
    limitations: Mapped[List[str]] = mapped_column(JSONBCompat, nullable=False, default=list)
    processing_duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    scan: Mapped["RetinalScan"] = relationship(back_populates="analyses")
    artifacts: Mapped[List["AnalysisArtifact"]] = relationship(
        back_populates="analysis",
        cascade="save-update, merge",
        passive_deletes=True,
    )
