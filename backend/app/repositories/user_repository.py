"""User and clinic membership query repository."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.models.clinic import Clinic
from backend.app.models.clinic_membership import ClinicMembership
from backend.app.models.enums import MembershipStatus
from backend.app.models.user import User


class UserRepository:
    """Data access helpers for users, clinics, and memberships."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        stmt = (
            select(User)
            .options(joinedload(User.memberships).joinedload(ClinicMembership.clinic))
            .where(User.id == user_id)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_by_email(self, normalized_email: str) -> Optional[User]:
        stmt = (
            select(User)
            .options(joinedload(User.memberships).joinedload(ClinicMembership.clinic))
            .where(User.email == normalized_email)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def create_user(
        self,
        *,
        full_name: str,
        email: str,
        password_hash: str,
        system_role: Optional[str],
        phone: Optional[str] = None,
        is_active: bool = True,
        is_verified: bool = False,
    ) -> User:
        user = User(
            full_name=full_name,
            email=email,
            password_hash=password_hash,
            system_role=system_role,
            phone=phone,
            is_active=is_active,
            is_verified=is_verified,
        )
        self.session.add(user)
        self.session.flush()
        return user

    def update_last_login(self, user: User, timestamp: datetime) -> None:
        user.last_login_at = timestamp
        self.session.add(user)

    def get_clinic_by_id(self, clinic_id: uuid.UUID) -> Optional[Clinic]:
        stmt = select(Clinic).where(Clinic.id == clinic_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_active_membership(
        self,
        *,
        user_id: uuid.UUID,
        clinic_id: uuid.UUID,
    ) -> Optional[ClinicMembership]:
        stmt = (
            select(ClinicMembership)
            .join(Clinic, Clinic.id == ClinicMembership.clinic_id)
            .where(
                ClinicMembership.user_id == user_id,
                ClinicMembership.clinic_id == clinic_id,
                ClinicMembership.membership_status == MembershipStatus.ACTIVE.value,
                Clinic.is_active.is_(True),
            )
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def list_active_memberships(self, user_id: uuid.UUID) -> List[ClinicMembership]:
        stmt = (
            select(ClinicMembership)
            .options(joinedload(ClinicMembership.clinic))
            .join(Clinic, Clinic.id == ClinicMembership.clinic_id)
            .where(
                ClinicMembership.user_id == user_id,
                ClinicMembership.membership_status == MembershipStatus.ACTIVE.value,
                Clinic.is_active.is_(True),
            )
        )
        return list(self.session.execute(stmt).scalars().all())
