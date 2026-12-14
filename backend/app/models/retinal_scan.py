"""RetinalScan SQLAlchemy model representing securely stored fundus uploads."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, utcnow
from backend.app.models.enums import (
    SCAN_PROCESSING_STATUS_VALUES,
    SCAN_RETENTION_STATUS_VALUES,
    ScanProcessingStatus,
    ScanRetentionStatus,
)

if TYPE_CHECKING:
    from backend.app.models.ai_analysis import AIAnalysis
    from backend.app.models.analysis_event import AnalysisEvent
    from backend.app.models.clinic import Clinic
    from backend.app.models.patient_profile import PatientProfile


class RetinalScan(Base):
    """Uploaded fundus image metadata linked to patient, clinic, consent version, and storage key."""

    __tablename__ = "retinal_scans"
    __table_args__ = (
        CheckConstraint(
            f"processing_status IN ({', '.join(repr(s) for s in SCAN_PROCESSING_STATUS_VALUES)})",
            name="valid_scan_processing_status",
        ),
        CheckConstraint(
            f"retention_status IN ({', '.join(repr(s) for s in SCAN_RETENTION_STATUS_VALUES)})",
            name="valid_scan_retention_status",
        ),
        Index(
            "uq_retinal_scans_patient_idempotency",
            "patient_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
            sqlite_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scan_ref: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patient_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    clinic_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    uploaded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="local_private")
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    file_checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    image_width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    image_height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    eye_side: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    processing_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ScanProcessingStatus.UPLOADED.value,
        server_default=ScanProcessingStatus.UPLOADED.value,
        index=True,
    )
    retention_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ScanRetentionStatus.ACTIVE.value,
        server_default=ScanRetentionStatus.ACTIVE.value,
    )
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    ai_screening_consent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patient_consents.id", ondelete="RESTRICT"),
        nullable=True,
    )
    clinical_storage_consent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patient_consents.id", ondelete="RESTRICT"),
        nullable=True,
    )
    ai_screening_consent_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    clinical_storage_consent_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    patient: Mapped["PatientProfile"] = relationship("PatientProfile")
    clinic: Mapped[Optional["Clinic"]] = relationship("Clinic")
    analyses: Mapped[List["AIAnalysis"]] = relationship(
        back_populates="scan",
        cascade="save-update, merge",
        passive_deletes=True,
    )
    events: Mapped[List["AnalysisEvent"]] = relationship(
        back_populates="scan",
        cascade="save-update, merge",
        passive_deletes=True,
    )
