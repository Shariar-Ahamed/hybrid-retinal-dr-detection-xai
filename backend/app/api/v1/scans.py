"""Authorized scan history, patient timeline, analysis detail, and private artifact routes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_active_user
from backend.app.core.config import Settings, get_settings
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.repositories.patient_repository import PatientRepository
from backend.app.schemas.scan import (
    PersistedAnalysisDetailResponse,
    ScanHistoryResponse,
)
from backend.app.services.scan_persistence_service import (
    ScanPersistenceService,
    ScreeningPersistenceError,
)
from backend.app.services.storage_service import StorageBackend, build_storage_service

router = APIRouter(tags=["scans-and-history"])


def _resolve_storage(request: Request) -> StorageBackend:
    storage: Optional[StorageBackend] = getattr(request.app.state, "storage_service", None)
    if storage is None:
        settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
        storage = build_storage_service(settings)
        request.app.state.storage_service = storage
    return storage


def _scan_error(exc: ScreeningPersistenceError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": {"code": exc.code, "message": exc.message}},
    )


def _parse_iso_dt(raw: Optional[str], *, end_of_day: bool = False) -> Optional[datetime]:
    if not raw or not raw.strip():
        return None
    val = raw.strip()
    if len(val) == 10:
        suffix = "23:59:59.999999+00:00" if end_of_day else "00:00:00+00:00"
        dt = datetime.fromisoformat(f"{val}T{suffix}")
    else:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@router.get(
    "/patients/me/scans",
    response_model=ScanHistoryResponse,
    summary="List paginated scan history and timeline for the signed-in patient",
)
def list_my_scans(
    request: Request,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ScanHistoryResponse | JSONResponse:
    profile = PatientRepository(db).get_profile_by_user_id(current_user.id)
    if profile is None:
        return _scan_error(
            ScreeningPersistenceError(
                404,
                "patient_profile_not_found",
                "Complete your Patient Profile before accessing scan history.",
            )
        )

    svc = ScanPersistenceService(session=db, storage=_resolve_storage(request))
    try:
        return svc.get_patient_scan_history(
            actor=current_user,
            patient_id=profile.id,
            status_filter=status_filter,
            date_from=_parse_iso_dt(date_from),
            date_to=_parse_iso_dt(date_to, end_of_day=True),
            limit=limit,
            offset=offset,
        )
    except ValueError:
        return _scan_error(
            ScreeningPersistenceError(422, "invalid_parameters", "Invalid ISO date filter format.")
        )
    except ScreeningPersistenceError as exc:
        return _scan_error(exc)


@router.get(
    "/patients/me/scans/{scan_id}",
    response_model=PersistedAnalysisDetailResponse,
    summary="Retrieve single persisted scan & analysis details for the signed-in patient",
)
def get_my_scan_detail(
    scan_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PersistedAnalysisDetailResponse | JSONResponse:
    svc = ScanPersistenceService(session=db, storage=_resolve_storage(request))
    try:
        return svc.get_latest_analysis_for_scan(actor=current_user, scan_id=scan_id)
    except ScreeningPersistenceError as exc:
        return _scan_error(exc)


@router.get(
    "/patients/{patient_id}/scans",
    response_model=ScanHistoryResponse,
    summary="List paginated scan history and timeline for an authorized patient or clinic staff member",
)
def list_patient_scans(
    patient_id: uuid.UUID,
    request: Request,
    clinic_id: Optional[uuid.UUID] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ScanHistoryResponse | JSONResponse:
    svc = ScanPersistenceService(session=db, storage=_resolve_storage(request))
    try:
        return svc.get_patient_scan_history(
            actor=current_user,
            patient_id=patient_id,
            clinic_id=clinic_id,
            status_filter=status_filter,
            date_from=_parse_iso_dt(date_from),
            date_to=_parse_iso_dt(date_to, end_of_day=True),
            limit=limit,
            offset=offset,
        )
    except ValueError:
        return _scan_error(
            ScreeningPersistenceError(422, "invalid_parameters", "Invalid ISO date filter format.")
        )
    except ScreeningPersistenceError as exc:
        return _scan_error(exc)


@router.get(
    "/scans/{scan_id}/analysis",
    response_model=PersistedAnalysisDetailResponse,
    summary="Retrieve persisted AI analysis and artifact descriptors for an authorized scan",
)
def get_scan_analysis(
    scan_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PersistedAnalysisDetailResponse | JSONResponse:
    svc = ScanPersistenceService(session=db, storage=_resolve_storage(request))
    try:
        return svc.get_latest_analysis_for_scan(actor=current_user, scan_id=scan_id)
    except ScreeningPersistenceError as exc:
        return _scan_error(exc)


@router.get(
    "/analysis/{analysis_id}",
    response_model=PersistedAnalysisDetailResponse,
    summary="Retrieve persisted AI analysis by UUID, analysis_ref, or request_id",
)
def get_persisted_analysis(
    analysis_id: str,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PersistedAnalysisDetailResponse | JSONResponse:
    svc = ScanPersistenceService(session=db, storage=_resolve_storage(request))
    try:
        return svc.get_analysis_by_identifier(actor=current_user, analysis_identifier=analysis_id)
    except ScreeningPersistenceError as exc:
        return _scan_error(exc)


@router.get(
    "/scans/{scan_id}/image",
    summary="Authorized private download of uploaded retinal fundus image bytes",
)
def get_authorized_scan_image(
    scan_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> Response:
    svc = ScanPersistenceService(session=db, storage=_resolve_storage(request))
    try:
        raw, mime = svc.read_authorized_scan_image(actor=current_user, scan_id=scan_id)
        return Response(
            content=raw,
            media_type=mime,
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )
    except ScreeningPersistenceError as exc:
        return _scan_error(exc)


@router.get(
    "/scans/{scan_id}/artifacts/{artifact_id}/content",
    summary="Authorized private download of persisted Grad-CAM PNG artifact bytes",
)
def get_authorized_artifact_content(
    scan_id: uuid.UUID,
    artifact_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> Response:
    svc = ScanPersistenceService(session=db, storage=_resolve_storage(request))
    try:
        raw, mime = svc.read_authorized_artifact_bytes(
            actor=current_user,
            scan_id=scan_id,
            artifact_id=artifact_id,
        )
        return Response(
            content=raw,
            media_type=mime,
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )
    except ScreeningPersistenceError as exc:
        return _scan_error(exc)
