"""Explicit patient-to-clinic association model preserving historical relationships."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, utcnow
from backend.app.models.enums import ASSOCIATION_STATUS_VALUES, AssociationStatus

if TYPE_CHECKING:
    from backend.app.models.clinic import Clinic
    from backend.app.models.patient_profile import PatientProfile


class PatientClinicAssociation(Base):
    """Links a patient to zero or more clinics while enforcing single active association per clinic."""

    __tablename__ = "patient_clinic_associations"
    __table_args__ = (
        CheckConstraint(
            f"association_status IN ({', '.join(repr(s) for s in ASSOCIATION_STATUS_VALUES)})",
            name="valid_association_status",
        ),
        Index(
            "uq_patient_clinic_active",
            "patient_id",
            "clinic_id",
            unique=True,
            postgresql_where=text("association_status = 'active'"),
            sqlite_where=text("association_status = 'active'"),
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
    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    association_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=AssociationStatus.ACTIVE.value,
        server_default=AssociationStatus.ACTIVE.value,
        index=True,
    )
    enrolled_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    patient: Mapped["PatientProfile"] = relationship(back_populates="clinic_associations")
    clinic: Mapped["Clinic"] = relationship("Clinic")
