"""Reusable role-based and clinic-scoped authorization dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Optional, Union
import uuid

from fastapi import Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_active_user
from backend.app.db.session import get_db
from backend.app.models.enums import ClinicRole, MembershipStatus, StakeholderRole
from backend.app.models.user import User
from backend.app.repositories.user_repository import UserRepository


@dataclass(frozen=True)
class ClinicAccessContext:
    """Verified server-side membership context for a clinic-scoped request."""

    user: User
    clinic_id: uuid.UUID
    clinic_name: str
    clinic_slug: str
    membership_role: str
    membership_status: str


def require_super_admin(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Require trusted server-side Super Admin system_role."""
    if current_user.system_role != StakeholderRole.SUPER_ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "insufficient_permissions",
                "message": "Super Admin privileges are required for this operation.",
            },
        )
    return current_user


def require_system_roles(*allowed_roles: Union[str, StakeholderRole]) -> Callable[..., User]:
    """Require one of the server-assigned system_role values."""
    normalized = {role.value if isinstance(role, StakeholderRole) else role for role in allowed_roles}

    def _dependency(current_user: User = Depends(get_current_active_user)) -> User:
        if current_user.system_role not in normalized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "insufficient_permissions",
                    "message": "Your account role is not authorized for this resource.",
                },
            )
        return current_user

    return _dependency


def require_clinic_membership(
    allowed_roles: Optional[Iterable[Union[str, ClinicRole, StakeholderRole]]] = None,
    *,
    allow_super_admin: bool = False,
) -> Callable[..., ClinicAccessContext]:
    """
    Verify active membership (and optionally specific clinic roles) inside `clinic_id`.

    Cross-clinic access is rejected with HTTP 403 even if the caller holds a valid
    role in a different clinic.
    """
    role_filter = (
        {r.value if isinstance(r, (ClinicRole, StakeholderRole)) else r for r in allowed_roles}
        if allowed_roles is not None
        else None
    )

    def _dependency(
        clinic_id: uuid.UUID = Path(..., description="Target clinic UUID"),
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db),
    ) -> ClinicAccessContext:
        repo = UserRepository(db)
        membership = repo.get_active_membership(
            user_id=current_user.id,
            clinic_id=clinic_id,
        )

        if membership is None:
            if allow_super_admin and current_user.system_role == StakeholderRole.SUPER_ADMIN.value:
                clinic = repo.get_clinic_by_id(clinic_id)
                if clinic is None or not clinic.is_active:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail={"code": "clinic_not_found", "message": "Clinic not found."},
                    )
                return ClinicAccessContext(
                    user=current_user,
                    clinic_id=clinic.id,
                    clinic_name=clinic.name,
                    clinic_slug=clinic.slug,
                    membership_role=StakeholderRole.SUPER_ADMIN.value,
                    membership_status=MembershipStatus.ACTIVE.value,
                )

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "clinic_access_denied",
                    "message": "Active membership in the requested clinic is required.",
                },
            )

        if role_filter is not None and membership.role not in role_filter:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "clinic_role_forbidden",
                    "message": "Your clinic role does not permit this operation.",
                },
            )

        clinic = membership.clinic or repo.get_clinic_by_id(clinic_id)
        if clinic is None or not clinic.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "clinic_access_denied",
                    "message": "Requested clinic is inactive or unavailable.",
                },
            )

        return ClinicAccessContext(
            user=current_user,
            clinic_id=clinic.id,
            clinic_name=clinic.name,
            clinic_slug=clinic.slug,
            membership_role=membership.role,
            membership_status=membership.membership_status,
        )

    return _dependency
