"""Shared FastAPI dependencies for authentication, cookies, CSRF, and active users."""

from __future__ import annotations

from typing import Optional
import uuid

from fastapi import Depends, HTTPException, Request, status
import jwt
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.security import decode_access_token, verify_csrf_double_submit
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.repositories.user_repository import UserRepository


def resolve_settings(request: Request) -> Settings:
    """Resolve Settings from app.state or cached default settings."""
    return getattr(request.app.state, "settings", None) or get_settings()


def _extract_bearer_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        return token or None
    return None


def _extract_access_token(request: Request, settings: Settings) -> Optional[str]:
    cookie_token = request.cookies.get(settings.auth_access_cookie_name, "").strip()
    if cookie_token:
        return cookie_token
    return _extract_bearer_token(request)


def get_optional_current_user(
    request: Request,
    settings: Settings = Depends(resolve_settings),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Resolve authenticated user if valid credentials are provided; otherwise None."""
    token = _extract_access_token(request, settings)
    if not token:
        return None
    try:
        payload = decode_access_token(token, settings)
        user_id = uuid.UUID(str(payload["sub"]))
    except (jwt.InvalidTokenError, ValueError, KeyError):
        return None
    return UserRepository(db).get_by_id(user_id)


def get_current_user(
    request: Request,
    settings: Settings = Depends(resolve_settings),
    db: Session = Depends(get_db),
) -> User:
    """Require a valid JWT access credential (cookie or Bearer) and existing DB user."""
    token = _extract_access_token(request, settings)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "authentication_required",
                "message": "Authentication credentials were not provided.",
            },
        )

    try:
        payload = decode_access_token(token, settings)
        user_id = uuid.UUID(str(payload["sub"]))
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "access_token_expired",
                "message": "Access session has expired. Refresh your session or sign in again.",
            },
        ) from exc
    except (jwt.InvalidTokenError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "invalid_access_token",
                "message": "Invalid authentication credentials.",
            },
        ) from exc

    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "invalid_access_token",
                "message": "Invalid authentication credentials.",
            },
        )
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require the authenticated user account to remain active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "account_disabled",
                "message": "This account is currently disabled.",
            },
        )
    return current_user


def require_csrf(
    request: Request,
    settings: Settings = Depends(resolve_settings),
) -> None:
    """FastAPI dependency verifying double-submit CSRF cookie vs X-CSRF-Token header."""
    verify_csrf_double_submit(request, settings)


def require_csrf_if_cookie_auth(
    request: Request,
    settings: Settings = Depends(resolve_settings),
) -> None:
    """Enforce CSRF double-submit check whenever cookie-based auth credentials are used."""
    has_cookie_session = bool(
        request.cookies.get(settings.auth_access_cookie_name, "").strip()
        or request.cookies.get(settings.auth_refresh_cookie_name, "").strip()
    )
    if has_cookie_session:
        verify_csrf_double_submit(request, settings)
