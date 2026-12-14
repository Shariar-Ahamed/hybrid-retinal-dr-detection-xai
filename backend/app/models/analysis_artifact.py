"""AnalysisArtifact SQLAlchemy model referencing Grad-CAM images and RAG metadata."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, Optional
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, JSONBCompat, utcnow
from backend.app.models.enums import ARTIFACT_TYPE_VALUES

if TYPE_CHECKING:
    from backend.app.models.ai_analysis import AIAnalysis


class AnalysisArtifact(Base):
    """Stores storage keys for Grad-CAM PNGs and structured metadata for Visual/Clinical RAG."""

    __tablename__ = "analysis_artifacts"
    __table_args__ = (
        CheckConstraint(
            f"artifact_type IN ({', '.join(repr(t) for t in ARTIFACT_TYPE_VALUES)})",
            name="valid_artifact_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ai_analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_analyses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    artifact_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    storage_provider: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    storage_key: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(
        "metadata",
        JSONBCompat,
        nullable=False,
        default=dict,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    analysis: Mapped["AIAnalysis"] = relationship(back_populates="artifacts")
