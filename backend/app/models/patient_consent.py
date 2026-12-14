"""Versioned PatientConsent SQLAlchemy model tracking grant and withdrawal history."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, utcnow
from backend.app.models.enums import (
    CONSENT_STATUS_VALUES,
    CONSENT_TYPE_VALUES,
    ConsentStatus,
)

if TYPE_CHECKING:
    from backend.app.models.clinic import Clinic
    from backend.app.models.patient_profile import PatientProfile


class PatientConsent(Base):
    """Immutable-history consent event tracking independent consent scopes and withdrawals."""

    __tablename__ = "patient_consents"
    __table_args__ = (
        CheckConstraint(
            f"consent_type IN ({', '.join(repr(c) for c in CONSENT_TYPE_VALUES)})",
            name="valid_consent_type",
        ),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in CONSENT_STATUS_VALUES)})",
            name="valid_consent_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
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
    consent_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(500), nullable=False)
    document_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ConsentStatus.GRANTED.value,
        server_default=ConsentStatus.GRANTED.value,
        index=True,
    )
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    withdrawn_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawal_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    recorded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    withdrawn_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    patient: Mapped["PatientProfile"] = relationship(back_populates="consents")
    clinic: Mapped[Optional["Clinic"]] = relationship("Clinic")
