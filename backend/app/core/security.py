"""Cryptographic password hashing, JWT tokens, refresh hashing, cookies, and CSRF validation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any, Dict, Iterable, List, Optional
import uuid

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from email_validator import EmailNotValidError, validate_email
from fastapi import HTTPException, Request, Response, status
import jwt

from backend.app.core.config import Settings

_PASSWORD_HASHER = PasswordHasher(type=Type.ID)
# Precomputed dummy hash to equalize login timing when email does not exist.
_DUMMY_ARGON2_HASH = _PASSWORD_HASHER.hash("PredictRX-Dummy-Timing-Guard-99!")

_SENSITIVE_METADATA_FRAGMENTS = (
    "password",
    "passphrase",
    "token",
    "secret",
    "cookie",
    "authorization",
    "hash",
    "credential",
    "private_key",
    "api_key",
    "image_bytes",
    "base64",
)


def normalize_email(raw_email: str) -> str:
    """Validate syntax and normalize an email address to lowercase canonical form."""
    cleaned = (raw_email or "").strip()
    try:
        info = validate_email(cleaned, check_deliverability=False)
        return info.normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from exc


def validate_password_policy(password: str) -> None:
    """Enforce baseline medical workstation password strength."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    if not any(ch.islower() for ch in password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Password must include at least one digit.")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify plaintext password against stored Argon2id hash."""
    try:
        return bool(_PASSWORD_HASHER.verify(stored_hash, plain_password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def dummy_verify_password(plain_password: str) -> None:
    """Run constant-cost verification when an email lookup misses."""
    verify_password(plain_password, _DUMMY_ARGON2_HASH)


def password_needs_rehash(stored_hash: str) -> bool:
    try:
        return bool(_PASSWORD_HASHER.check_needs_rehash(stored_hash))
    except Exception:
        return False


def generate_opaque_token(nbytes: int = 48) -> str:
    """Generate a URL-safe cryptographically random token."""
    return secrets.token_urlsafe(nbytes)


def hash_refresh_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest for storing refresh tokens safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    user_id: uuid.UUID,
    roles: Iterable[str],
    settings: Settings,
) -> tuple[str, datetime]:
    """Create a short-lived signed JWT access token."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.auth_access_token_expire_minutes)
    payload: Dict[str, Any] = {
        "sub": str(user_id),
        "jti": str(uuid.uuid4()),
        "type": "access",
        "roles": sorted(set(roles)),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(
        payload,
        settings.get_jwt_secret(),
        algorithm=settings.auth_jwt_algorithm,
    )
    return token, expires_at


def decode_access_token(token: str, settings: Settings) -> Dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    payload = jwt.decode(
        token,
        settings.get_jwt_secret(),
        algorithms=[settings.auth_jwt_algorithm],
        options={"require": ["sub", "exp", "iat", "type"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Token type must be access.")
    return payload


def _cookie_common_kwargs(settings: Settings) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {
        "secure": settings.effective_cookie_secure,
        "samesite": settings.effective_cookie_samesite,
    }
    if settings.auth_cookie_domain:
        kwargs["domain"] = settings.auth_cookie_domain
    return kwargs


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
    settings: Settings,
    remember_me: bool,
) -> None:
    """Attach HttpOnly session cookies and double-submit CSRF cookie."""
    common = _cookie_common_kwargs(settings)
    access_max_age = settings.auth_access_token_expire_minutes * 60
    refresh_days = (
        settings.auth_refresh_token_remember_days
        if remember_me
        else settings.auth_refresh_token_expire_days
    )
    refresh_max_age = refresh_days * 24 * 60 * 60

    response.set_cookie(
        key=settings.auth_access_cookie_name,
        value=access_token,
        max_age=access_max_age,
        httponly=True,
        path=settings.api_v1_prefix,
        **common,
    )
    response.set_cookie(
        key=settings.auth_refresh_cookie_name,
        value=refresh_token,
        max_age=refresh_max_age,
        httponly=True,
        path=f"{settings.api_v1_prefix}/auth",
        **common,
    )
    set_csrf_cookie(response, csrf_token=csrf_token, settings=settings, max_age=refresh_max_age)


def set_csrf_cookie(
    response: Response,
    *,
    csrf_token: str,
    settings: Settings,
    max_age: int = 7 * 24 * 60 * 60,
) -> None:
    """Set readable CSRF token cookie paired with X-CSRF-Token header."""
    common = _cookie_common_kwargs(settings)
    response.set_cookie(
        key=settings.auth_csrf_cookie_name,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        path="/",
        **common,
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    """Expire authentication and CSRF cookies on logout or token compromise."""
    common = _cookie_common_kwargs(settings)
    response.delete_cookie(
        key=settings.auth_access_cookie_name,
        path=settings.api_v1_prefix,
        **common,
    )
    response.delete_cookie(
        key=settings.auth_refresh_cookie_name,
        path=f"{settings.api_v1_prefix}/auth",
        **common,
    )
    response.delete_cookie(
        key=settings.auth_csrf_cookie_name,
        path="/",
        **common,
    )


def verify_csrf_double_submit(request: Request, settings: Settings) -> None:
    """Enforce constant-time double-submit CSRF cookie vs header check."""
    cookie_token = request.cookies.get(settings.auth_csrf_cookie_name, "").strip()
    header_token = request.headers.get(settings.auth_csrf_header_name, "").strip()

    if not cookie_token or not header_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "csrf_validation_failed",
                "message": "Missing CSRF protection cookie or header.",
            },
        )
    if not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "csrf_validation_failed",
                "message": "Invalid CSRF protection token.",
            },
        )


def sanitize_audit_metadata(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Strip sensitive keys (passwords, tokens, image bytes) from audit log JSON."""
    if not raw:
        return {}

    def _clean(value: Any) -> Any:
        if isinstance(value, dict):
            cleaned: Dict[str, Any] = {}
            for k, v in value.items():
                key_str = str(k)
                lower_key = key_str.lower()
                if any(frag in lower_key for frag in _SENSITIVE_METADATA_FRAGMENTS):
                    cleaned[key_str] = "[REDACTED]"
                else:
                    cleaned[key_str] = _clean(v)
            return cleaned
        if isinstance(value, list):
            return [_clean(item) for item in value[:50]]
        if isinstance(value, (str, int, float, bool)) or value is None:
            if isinstance(value, str) and len(value) > 500:
                return value[:500] + "...[TRUNCATED]"
            return value
        return str(value)

    result = _clean(raw)
    return result if isinstance(result, dict) else {}
