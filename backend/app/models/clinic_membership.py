"""ClinicMembership association model linking users to clinics with clinic-scoped roles."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, utcnow
from backend.app.models.enums import (
    CLINIC_ROLE_VALUES,
    MEMBERSHIP_STATUS_VALUES,
    MembershipStatus,
)

if TYPE_CHECKING:
    from backend.app.models.clinic import Clinic
    from backend.app.models.user import User


class ClinicMembership(Base):
    """Grants a specific clinic-scoped role to a user inside a specific clinic."""

    __tablename__ = "clinic_memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "clinic_id", name="uq_clinic_memberships_user_clinic"),
        CheckConstraint(
            f"role IN ({', '.join(repr(r) for r in CLINIC_ROLE_VALUES)})",
            name="valid_clinic_role",
        ),
        CheckConstraint(
            f"membership_status IN ({', '.join(repr(s) for s in MEMBERSHIP_STATUS_VALUES)})",
            name="valid_membership_status",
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
        nullable=False,
        index=True,
    )
    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    membership_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=MembershipStatus.ACTIVE.value,
        server_default=MembershipStatus.ACTIVE.value,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    user: Mapped["User"] = relationship(back_populates="memberships")
    clinic: Mapped["Clinic"] = relationship(back_populates="memberships")

    def __repr__(self) -> str:
        return (
            f"<ClinicMembership user_id={self.user_id} clinic_id={self.clinic_id} "
            f"role={self.role!r} status={self.membership_status!r}>"
        )
