"""AnalysisEvent SQLAlchemy model tracking scan/inference pipeline milestones."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, utcnow
from backend.app.models.enums import ANALYSIS_EVENT_TYPE_VALUES

if TYPE_CHECKING:
    from backend.app.models.retinal_scan import RetinalScan


class AnalysisEvent(Base):
    """Operational processing timeline event distinct from security AuditLog."""

    __tablename__ = "analysis_events"
    __table_args__ = (
        CheckConstraint(
            f"event_type IN ({', '.join(repr(e) for e in ANALYSIS_EVENT_TYPE_VALUES)})",
            name="valid_analysis_event_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    retinal_scan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("retinal_scans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    ai_analysis_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_analyses.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    detail: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    scan: Mapped["RetinalScan"] = relationship(back_populates="events")
