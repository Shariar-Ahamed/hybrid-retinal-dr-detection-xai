"""Structured medical history separating patient-reported vs clinician-verified entries."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, JSONBCompat, utcnow
from backend.app.models.enums import DIABETES_TYPE_VALUES, HISTORY_SOURCE_VALUES

if TYPE_CHECKING:
    from backend.app.models.clinic import Clinic
    from backend.app.models.patient_profile import PatientProfile


class PatientMedicalHistory(Base):
    """Attributed clinical/self-reported medical history record."""

    __tablename__ = "patient_medical_histories"
    __table_args__ = (
        CheckConstraint(
            f"entry_source IN ({', '.join(repr(s) for s in HISTORY_SOURCE_VALUES)})",
            name="valid_history_entry_source",
        ),
        CheckConstraint(
            f"diabetes_type IS NULL OR diabetes_type IN ({', '.join(repr(t) for t in DIABETES_TYPE_VALUES)})",
            name="valid_diabetes_type",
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
    entry_source: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    diabetes_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    diabetes_duration_years: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    existing_diagnoses: Mapped[List[str]] = mapped_column(JSONBCompat, nullable=False, default=list)
    medical_conditions: Mapped[List[str]] = mapped_column(JSONBCompat, nullable=False, default=list)
    family_history: Mapped[List[str]] = mapped_column(JSONBCompat, nullable=False, default=list)
    current_medications: Mapped[List[str]] = mapped_column(JSONBCompat, nullable=False, default=list)
    allergies: Mapped[List[str]] = mapped_column(JSONBCompat, nullable=False, default=list)
    clinical_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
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

    patient: Mapped["PatientProfile"] = relationship(back_populates="medical_histories")
    clinic: Mapped[Optional["Clinic"]] = relationship("Clinic")
