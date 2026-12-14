"""Pydantic schemas for authentication, session management, and foundational RBAC."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.core.security import normalize_email, validate_password_policy


class RegisterRequest(BaseModel):
    """Public self-registration schema; extra fields (including role) are forbidden."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    password_confirmation: str = Field(min_length=8, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=32)

    @field_validator("full_name")
    @classmethod
    def _clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def _validate_and_normalize_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("password")
    @classmethod
    def _check_password_policy(cls, value: str) -> str:
        validate_password_policy(value)
        return value

    @model_validator(mode="after")
    def _check_passwords_match(self) -> "RegisterRequest":
        if self.password != self.password_confirmation:
            raise ValueError("Password and password confirmation do not match.")
        return self


class LoginRequest(BaseModel):
    """Credentials login schema."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = Field(default=False)

    @field_validator("email")
    @classmethod
    def _clean_email(cls, value: str) -> str:
        return value.strip().lower()


class ClinicMembershipSummary(BaseModel):
    """Sanitized clinic membership entry visible to the authenticated user."""

    membership_id: uuid.UUID
    clinic_id: uuid.UUID
    clinic_name: str
    clinic_slug: str
    role: str
    membership_status: str


class AuthenticatedUserResponse(BaseModel):
    """Sanitized current-user response without password or token hashes."""

    id: uuid.UUID
    full_name: str
    email: str
    phone: Optional[str] = None
    is_active: bool
    is_verified: bool
    system_role: Optional[str] = None
    roles: List[str]
    clinic_memberships: List[ClinicMembershipSummary]
    created_at: datetime
    last_login_at: Optional[datetime] = None


class AuthSessionResponse(BaseModel):
    """Session establishment or refresh response."""

    authenticated: bool = True
    user: AuthenticatedUserResponse
    csrf_token: str
    access_expires_at: datetime
    message: Optional[str] = None


class CurrentUserMeResponse(BaseModel):
    """Response for GET /api/v1/auth/me."""

    authenticated: bool = True
    user: AuthenticatedUserResponse
    csrf_token: str


class CsrfTokenResponse(BaseModel):
    """Response for GET /api/v1/auth/csrf."""

    csrf_token: str


class LogoutResponse(BaseModel):
    """Response for POST /api/v1/auth/logout."""

    authenticated: bool = False
    message: str


class AdminStatusResponse(BaseModel):
    """Minimal Super Admin RBAC check response."""

    status: str
    operator_id: uuid.UUID
    system_role: str


class ClinicAccessContextResponse(BaseModel):
    """Verified clinic-scoped authorization context response."""

    clinic_id: uuid.UUID
    clinic_name: str
    clinic_slug: str
    membership_role: str
    membership_status: str
    user_id: uuid.UUID
