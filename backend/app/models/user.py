"""User SQLAlchemy model for identity and global role assignment."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, utcnow
from backend.app.models.enums import SYSTEM_ROLE_VALUES

if TYPE_CHECKING:
    from backend.app.models.audit_log import AuditLog
    from backend.app.models.clinic_membership import ClinicMembership
    from backend.app.models.refresh_token import RefreshToken


class User(Base):
    """Registered platform user with Argon2id password hash and optional global role."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            f"system_role IS NULL OR system_role IN ({', '.join(repr(r) for r in SYSTEM_ROLE_VALUES)})",
            name="valid_system_role",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    system_role: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    memberships: Mapped[List["ClinicMembership"]] = relationship(
        back_populates="user",
        cascade="save-update, merge",
        passive_deletes=True,
    )
    refresh_tokens: Mapped[List["RefreshToken"]] = relationship(
        back_populates="user",
        cascade="save-update, merge, delete",
        passive_deletes=True,
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        back_populates="user",
        cascade="save-update, merge",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r} system_role={self.system_role!r}>"
