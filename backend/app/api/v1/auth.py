"""Version 1 authentication, session cookie, CSRF, and foundational RBAC routes."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.app.api.deps import (
    get_current_active_user,
    get_optional_current_user,
    require_csrf,
    resolve_settings,
)
from backend.app.core.config import Settings
from backend.app.core.security import (
    clear_auth_cookies,
    generate_opaque_token,
    set_auth_cookies,
    set_csrf_cookie,
)
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.auth import (
    AdminStatusResponse,
    AuthSessionResponse,
    ClinicAccessContextResponse,
    CsrfTokenResponse,
    CurrentUserMeResponse,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
)
from backend.app.services.auth_service import (
    AuthService,
    AuthServiceError,
    InvalidRefreshSessionError,
    build_user_response,
)
from backend.app.services.rbac import (
    ClinicAccessContext,
    require_clinic_membership,
    require_super_admin,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


def _auth_error_response(exc: AuthServiceError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": {"code": exc.code, "message": exc.message}},
    )


@router.get("/csrf", response_model=CsrfTokenResponse, summary="Issue double-submit CSRF token")
def get_csrf_token(
    request: Request,
    response: Response,
    settings: Settings = Depends(resolve_settings),
) -> CsrfTokenResponse:
    """Ensure a CSRF double-submit cookie exists for browser state-changing requests."""
    existing = request.cookies.get(settings.auth_csrf_cookie_name, "").strip()
    token = existing or generate_opaque_token(32)
    set_csrf_cookie(response, csrf_token=token, settings=settings)
    return CsrfTokenResponse(csrf_token=token)


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a Patient account",
)
def register_patient(
    payload: RegisterRequest,
    response: Response,
    settings: Settings = Depends(resolve_settings),
    db: Session = Depends(get_db),
) -> AuthSessionResponse | JSONResponse:
    """Public self-registration strictly creates a Patient account and sets HttpOnly cookies."""
    service = AuthService(session=db, settings=settings)
    try:
        issued = service.register_patient(
            full_name=payload.full_name,
            email=payload.email,
            password=payload.password,
            phone=payload.phone,
        )
    except AuthServiceError as exc:
        return _auth_error_response(exc)

    set_auth_cookies(
        response,
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
        csrf_token=issued.csrf_token,
        settings=settings,
        remember_me=False,
    )
    return AuthSessionResponse(
        authenticated=True,
        user=issued.user_response,
        csrf_token=issued.csrf_token,
        access_expires_at=issued.access_expires_at,
        message="Patient account registered and signed in.",
    )


@router.post("/login", response_model=AuthSessionResponse, summary="Sign in with email and password")
def login(
    payload: LoginRequest,
    response: Response,
    settings: Settings = Depends(resolve_settings),
    db: Session = Depends(get_db),
) -> AuthSessionResponse | JSONResponse:
    """Verify credentials, record login audit log, and issue HttpOnly session cookies."""
    service = AuthService(session=db, settings=settings)
    try:
        issued = service.login(
            email=payload.email,
            password=payload.password,
            remember_me=payload.remember_me,
        )
    except AuthServiceError as exc:
        return _auth_error_response(exc)

    set_auth_cookies(
        response,
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
        csrf_token=issued.csrf_token,
        settings=settings,
        remember_me=issued.remember_me,
    )
    return AuthSessionResponse(
        authenticated=True,
        user=issued.user_response,
        csrf_token=issued.csrf_token,
        access_expires_at=issued.access_expires_at,
        message="Signed in successfully.",
    )


@router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    summary="Rotate refresh token and issue fresh session cookies",
)
def refresh_session(
    request: Request,
    response: Response,
    _: None = Depends(require_csrf),
    settings: Settings = Depends(resolve_settings),
    db: Session = Depends(get_db),
) -> AuthSessionResponse | JSONResponse:
    """Validate CSRF double-submit token and rotate the HttpOnly refresh token."""
    raw_refresh = request.cookies.get(settings.auth_refresh_cookie_name)
    service = AuthService(session=db, settings=settings)
    try:
        issued = service.refresh_session(raw_refresh_token=raw_refresh)
    except InvalidRefreshSessionError as exc:
        error_resp = _auth_error_response(exc)
        clear_auth_cookies(error_resp, settings)
        return error_resp
    except AuthServiceError as exc:
        error_resp = _auth_error_response(exc)
        clear_auth_cookies(error_resp, settings)
        return error_resp

    set_auth_cookies(
        response,
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
        csrf_token=issued.csrf_token,
        settings=settings,
        remember_me=issued.remember_me,
    )
    return AuthSessionResponse(
        authenticated=True,
        user=issued.user_response,
        csrf_token=issued.csrf_token,
        access_expires_at=issued.access_expires_at,
        message="Session refreshed.",
    )


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Revoke active session and clear authentication cookies",
)
def logout(
    request: Request,
    response: Response,
    _: None = Depends(require_csrf),
    optional_user: Optional[User] = Depends(get_optional_current_user),
    settings: Settings = Depends(resolve_settings),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Revoke refresh token family and clear HttpOnly + CSRF cookies."""
    raw_refresh = request.cookies.get(settings.auth_refresh_cookie_name)
    service = AuthService(session=db, settings=settings)
    service.logout(
        raw_refresh_token=raw_refresh,
        actor_user_id=optional_user.id if optional_user is not None else None,
    )
    clear_auth_cookies(response, settings)
    return LogoutResponse(authenticated=False, message="Signed out cleanly.")


@router.get("/me", response_model=CurrentUserMeResponse, summary="Get authenticated user context")
def get_me(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_active_user),
    settings: Settings = Depends(resolve_settings),
) -> CurrentUserMeResponse:
    """Return current user profile, server-derived roles, active clinic memberships, and CSRF token."""
    csrf_token = request.cookies.get(settings.auth_csrf_cookie_name, "").strip()
    if not csrf_token:
        csrf_token = generate_opaque_token(32)
        set_csrf_cookie(response, csrf_token=csrf_token, settings=settings)

    return CurrentUserMeResponse(
        authenticated=True,
        user=build_user_response(current_user),
        csrf_token=csrf_token,
    )


@router.get(
    "/admin/status",
    response_model=AdminStatusResponse,
    summary="Foundational Super Admin authorization check",
)
def admin_authorization_status(
    admin_user: User = Depends(require_super_admin),
) -> AdminStatusResponse:
    """Verify server-enforced Super Admin role gating."""
    return AdminStatusResponse(
        status="authorized",
        operator_id=admin_user.id,
        system_role=str(admin_user.system_role),
    )


@router.get(
    "/clinics/{clinic_id}/context",
    response_model=ClinicAccessContextResponse,
    summary="Foundational clinic-scoped membership verification endpoint",
)
def clinic_membership_context(
    context: ClinicAccessContext = Depends(require_clinic_membership(allow_super_admin=False)),
) -> ClinicAccessContextResponse:
    """Verify user holds an active membership inside the requested clinic UUID."""
    return ClinicAccessContextResponse(
        clinic_id=context.clinic_id,
        clinic_name=context.clinic_name,
        clinic_slug=context.clinic_slug,
        membership_role=context.membership_role,
        membership_status=context.membership_status,
        user_id=context.user.id,
    )
