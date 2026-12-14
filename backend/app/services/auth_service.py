"""Authentication service handling Patient registration, login, refresh rotation, and audit logs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging
from typing import List, Optional, Tuple
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.core.security import (
    create_access_token,
    dummy_verify_password,
    generate_opaque_token,
    hash_password,
    hash_refresh_token,
    normalize_email,
    password_needs_rehash,
    verify_password,
)
from backend.app.models.enums import MembershipStatus, StakeholderRole
from backend.app.models.user import User
from backend.app.repositories.auth_repository import AuthRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.auth import AuthenticatedUserResponse, ClinicMembershipSummary

logger = logging.getLogger(__name__)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class AuthServiceError(Exception):
    """Base error mapped cleanly into FastAPI HTTP responses."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class EmailAlreadyRegisteredError(AuthServiceError):
    def __init__(self) -> None:
        super().__init__(
            status_code=409,
            code="email_already_registered",
            message="An account with this email address already exists.",
        )


class InvalidCredentialsError(AuthServiceError):
    def __init__(self) -> None:
        super().__init__(
            status_code=401,
            code="invalid_credentials",
            message="Invalid email or password.",
        )


class AccountDisabledError(AuthServiceError):
    def __init__(self) -> None:
        super().__init__(
            status_code=403,
            code="account_disabled",
            message="This account is currently disabled. Contact an administrator.",
        )


class InvalidRefreshSessionError(AuthServiceError):
    def __init__(self, message: str = "Session expired or invalid. Please sign in again.") -> None:
        super().__init__(
            status_code=401,
            code="invalid_refresh_session",
            message=message,
        )


@dataclass
class IssuedSessionTokens:
    user: User
    user_response: AuthenticatedUserResponse
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    csrf_token: str
    remember_me: bool


def compute_effective_roles(user: User) -> List[str]:
    """Compute effective server-side roles from system_role and active memberships."""
    roles: set[str] = set()
    if user.system_role:
        roles.add(user.system_role)
    for membership in user.memberships:
        if (
            membership.membership_status == MembershipStatus.ACTIVE.value
            and membership.clinic is not None
            and membership.clinic.is_active
        ):
            roles.add(membership.role)
    return sorted(roles)


def build_user_response(user: User) -> AuthenticatedUserResponse:
    """Serialize sanitized user details and authorized clinic memberships."""
    memberships: List[ClinicMembershipSummary] = []
    for m in user.memberships:
        if m.clinic is None:
            continue
        if m.membership_status != MembershipStatus.ACTIVE.value or not m.clinic.is_active:
            continue
        memberships.append(
            ClinicMembershipSummary(
                membership_id=m.id,
                clinic_id=m.clinic.id,
                clinic_name=m.clinic.name,
                clinic_slug=m.clinic.slug,
                role=m.role,
                membership_status=m.membership_status,
            )
        )

    return AuthenticatedUserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        is_active=user.is_active,
        is_verified=user.is_verified,
        system_role=user.system_role,
        roles=compute_effective_roles(user),
        clinic_memberships=memberships,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


class AuthService:
    """Core business workflows for registration, login, refresh-token rotation, and logout."""

    def __init__(self, session: Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.users = UserRepository(session)
        self.auth_repo = AuthRepository(session)

    def _issue_session(
        self,
        *,
        user: User,
        remember_me: bool,
        family_id: Optional[uuid.UUID] = None,
    ) -> Tuple[IssuedSessionTokens, uuid.UUID]:
        now = datetime.now(timezone.utc)
        roles = compute_effective_roles(user)
        access_token, access_expires_at = create_access_token(
            user_id=user.id,
            roles=roles,
            settings=self.settings,
        )

        raw_refresh = generate_opaque_token(48)
        refresh_hash = hash_refresh_token(raw_refresh)
        refresh_days = (
            self.settings.auth_refresh_token_remember_days
            if remember_me
            else self.settings.auth_refresh_token_expire_days
        )
        refresh_expires_at = now + timedelta(days=refresh_days)
        resolved_family_id = family_id or uuid.uuid4()

        token_record = self.auth_repo.create_refresh_token(
            user_id=user.id,
            family_id=resolved_family_id,
            token_hash=refresh_hash,
            expires_at=refresh_expires_at,
            remember_me=remember_me,
        )
        csrf_token = generate_opaque_token(32)
        return (
            IssuedSessionTokens(
                user=user,
                user_response=build_user_response(user),
                access_token=access_token,
                access_expires_at=access_expires_at,
                refresh_token=raw_refresh,
                csrf_token=csrf_token,
                remember_me=remember_me,
            ),
            token_record.id,
        )

    def register_patient(
        self,
        *,
        full_name: str,
        email: str,
        password: str,
        phone: Optional[str] = None,
    ) -> IssuedSessionTokens:
        """Public self-registration strictly assigns StakeholderRole.PATIENT."""
        normalized_email = normalize_email(email)
        existing = self.users.get_by_email(normalized_email)
        if existing is not None:
            raise EmailAlreadyRegisteredError()

        pwd_hash = hash_password(password)
        try:
            user = self.users.create_user(
                full_name=full_name,
                email=normalized_email,
                password_hash=pwd_hash,
                phone=phone.strip() if phone and phone.strip() else None,
                system_role=StakeholderRole.PATIENT.value,
                is_active=True,
                is_verified=False,
            )
            now = datetime.now(timezone.utc)
            self.users.update_last_login(user, now)
            # Ensure eager relationships exist for serializer
            loaded_user = self.users.get_by_id(user.id) or user
            issued, _ = self._issue_session(user=loaded_user, remember_me=False)
            self.auth_repo.record_audit_log(
                user_id=loaded_user.id,
                event_type="auth.register.success",
                resource_type="user",
                resource_id=str(loaded_user.id),
                metadata={"assigned_role": StakeholderRole.PATIENT.value},
            )
            self.session.commit()
            return issued
        except IntegrityError as exc:
            self.session.rollback()
            raise EmailAlreadyRegisteredError() from exc

    def login(
        self,
        *,
        email: str,
        password: str,
        remember_me: bool = False,
    ) -> IssuedSessionTokens:
        """Authenticate email + password with timing guard, audit log, and disabled check."""
        try:
            normalized_email = normalize_email(email)
        except ValueError:
            dummy_verify_password(password)
            raise InvalidCredentialsError()

        user = self.users.get_by_email(normalized_email)
        if user is None:
            dummy_verify_password(password)
            self.auth_repo.record_audit_log(
                user_id=None,
                event_type="auth.login.failed",
                resource_type="session",
                resource_id=None,
                metadata={"reason": "invalid_credentials"},
            )
            self.session.commit()
            raise InvalidCredentialsError()

        if not verify_password(password, user.password_hash):
            # Do not reveal whether account is disabled or privileged on wrong password.
            self.auth_repo.record_audit_log(
                user_id=user.id,
                event_type="auth.login.failed",
                resource_type="session",
                resource_id=str(user.id),
                metadata={"reason": "invalid_credentials"},
            )
            self.session.commit()
            raise InvalidCredentialsError()

        if not user.is_active:
            self.auth_repo.record_audit_log(
                user_id=user.id,
                event_type="auth.login.rejected_disabled",
                resource_type="user",
                resource_id=str(user.id),
                metadata={"reason": "account_disabled"},
            )
            self.session.commit()
            raise AccountDisabledError()

        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        now = datetime.now(timezone.utc)
        self.users.update_last_login(user, now)
        issued, _ = self._issue_session(user=user, remember_me=remember_me)
        self.auth_repo.record_audit_log(
            user_id=user.id,
            event_type="auth.login.success",
            resource_type="session",
            resource_id=str(user.id),
            metadata={"remember_me": remember_me},
        )
        self.session.commit()
        return issued

    def refresh_session(self, *, raw_refresh_token: Optional[str]) -> IssuedSessionTokens:
        """Rotate an active refresh token or revoke the token family on reuse."""
        if not raw_refresh_token or not raw_refresh_token.strip():
            raise InvalidRefreshSessionError()

        token_hash = hash_refresh_token(raw_refresh_token.strip())
        existing = self.auth_repo.get_refresh_token_by_hash(token_hash)
        if existing is None:
            raise InvalidRefreshSessionError()

        now = datetime.now(timezone.utc)

        if existing.revoked_at is not None:
            # Reuse detection: revoke all active tokens in this rotation family immediately.
            revoked_count = self.auth_repo.revoke_family(
                family_id=existing.family_id,
                revoked_at=now,
                reason="reuse_detected",
            )
            self.auth_repo.record_audit_log(
                user_id=existing.user_id,
                event_type="auth.refresh.reuse_detected",
                resource_type="refresh_token_family",
                resource_id=str(existing.family_id),
                metadata={"revoked_tokens": revoked_count},
            )
            self.session.commit()
            raise InvalidRefreshSessionError(
                "Refresh token reuse detected. Session family has been revoked."
            )

        if _as_utc(existing.expires_at) <= now:
            self.auth_repo.revoke_token(existing, revoked_at=now, reason="expired")
            self.auth_repo.record_audit_log(
                user_id=existing.user_id,
                event_type="auth.refresh.expired",
                resource_type="refresh_token",
                resource_id=str(existing.id),
                metadata={},
            )
            self.session.commit()
            raise InvalidRefreshSessionError()

        user = self.users.get_by_id(existing.user_id)
        if user is None or not user.is_active:
            self.auth_repo.revoke_family(
                family_id=existing.family_id,
                revoked_at=now,
                reason="disabled_account",
            )
            self.session.commit()
            raise AccountDisabledError()

        issued, new_token_id = self._issue_session(
            user=user,
            remember_me=existing.remember_me,
            family_id=existing.family_id,
        )
        self.auth_repo.revoke_token(
            existing,
            revoked_at=now,
            reason="rotated",
            replaced_by_id=new_token_id,
        )
        self.auth_repo.record_audit_log(
            user_id=user.id,
            event_type="auth.refresh.rotated",
            resource_type="refresh_token",
            resource_id=str(new_token_id),
            metadata={"family_id": str(existing.family_id)},
        )
        self.session.commit()
        return issued

    def logout(self, *, raw_refresh_token: Optional[str], actor_user_id: Optional[uuid.UUID]) -> None:
        """Revoke the active refresh token/family and record logout audit event."""
        now = datetime.now(timezone.utc)
        audit_user_id = actor_user_id
        family_id_str: Optional[str] = None

        if raw_refresh_token and raw_refresh_token.strip():
            token_hash = hash_refresh_token(raw_refresh_token.strip())
            existing = self.auth_repo.get_refresh_token_by_hash(token_hash)
            if existing is not None:
                audit_user_id = audit_user_id or existing.user_id
                family_id_str = str(existing.family_id)
                self.auth_repo.revoke_family(
                    family_id=existing.family_id,
                    revoked_at=now,
                    reason="logout",
                )

        self.auth_repo.record_audit_log(
            user_id=audit_user_id,
            event_type="auth.logout",
            resource_type="session",
            resource_id=family_id_str,
            metadata={},
        )
        self.session.commit()
