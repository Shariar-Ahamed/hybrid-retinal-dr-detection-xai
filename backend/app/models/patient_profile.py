"""PatientProfile SQLAlchemy model maintaining 1:1 link to User with minimal PII."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional
import uuid

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, utcnow
from backend.app.models.enums import PATIENT_SEX_VALUES

if TYPE_CHECKING:
    from backend.app.models.patient_clinic_association import PatientClinicAssociation
    from backend.app.models.patient_consent import PatientConsent
    from backend.app.models.patient_medical_history import PatientMedicalHistory
    from backend.app.models.user import User


class PatientProfile(Base):
    """Core patient demographic profile separated from authentication credentials."""

    __tablename__ = "patient_profiles"
    __table_args__ = (
        CheckConstraint(
            f"sex IS NULL OR sex IN ({', '.join(repr(s) for s in PATIENT_SEX_VALUES)})",
            name="valid_patient_sex",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        unique=True,
        index=True,
        nullable=False,
    )
    patient_ref: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        index=True,
        nullable=False,
    )
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    sex: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    emergency_contact_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    emergency_contact_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    user: Mapped["User"] = relationship("User")
    clinic_associations: Mapped[List["PatientClinicAssociation"]] = relationship(
        back_populates="patient",
        cascade="save-update, merge",
        passive_deletes=True,
    )
    medical_histories: Mapped[List["PatientMedicalHistory"]] = relationship(
        back_populates="patient",
        cascade="save-update, merge",
        passive_deletes=True,
    )
    consents: Mapped[List["PatientConsent"]] = relationship(
        back_populates="patient",
        cascade="save-update, merge",
        passive_deletes=True,
    )
