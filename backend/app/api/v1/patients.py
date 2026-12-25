"""Version 1 Patient Management API routes enforcing RBAC, ownership, clinic isolation, and CSRF."""

from __future__ import annotations

from typing import List
import uuid

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_active_user, require_csrf_if_cookie_auth
from backend.app.db.session import get_db
from backend.app.models.enums import ClinicRole
from backend.app.models.user import User
from backend.app.schemas.patient import (
    ClinicPatientAssociationCreateRequest,
    ClinicPatientAssociationUpdateRequest,
    ClinicPatientDetailResponse,
    ClinicPatientDirectoryResponse,
    ConsentGrantRequest,
    ConsentRecordResponse,
    ConsentWithdrawRequest,
    MedicalHistoryPayloadRequest,
    MedicalHistoryResponse,
    PatientClinicAssociationSummary,
    PatientConsentHistoryResponse,
    PatientProfileCreateRequest,
    PatientProfileResponse,
    PatientProfileUpdateRequest,
)
from backend.app.services.patient_service import PatientService, PatientServiceError
from backend.app.services.rbac import ClinicAccessContext, require_clinic_membership

router = APIRouter(prefix="/patients", tags=["patients"])


def _patient_error(exc: PatientServiceError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": {"code": exc.code, "message": exc.message}},
    )


# --- Patient Self-Service Endpoints ---


@router.post(
    "/me/profile",
    response_model=PatientProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create or complete own patient profile",
)
def create_my_profile(
    payload: PatientProfileCreateRequest,
    _: None = Depends(require_csrf_if_cookie_auth),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PatientProfileResponse | JSONResponse:
    try:
        return PatientService(db).create_own_profile(current_user, payload)
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.get(
    "/me/profile",
    response_model=PatientProfileResponse,
    summary="Retrieve own patient profile and clinic associations",
)
def get_my_profile(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PatientProfileResponse | JSONResponse:
    try:
        return PatientService(db).get_own_profile(current_user)
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.patch(
    "/me/profile",
    response_model=PatientProfileResponse,
    summary="Update permitted fields on own patient profile",
)
def update_my_profile(
    payload: PatientProfileUpdateRequest,
    _: None = Depends(require_csrf_if_cookie_auth),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PatientProfileResponse | JSONResponse:
    try:
        return PatientService(db).update_own_profile(current_user, payload)
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.get(
    "/me/medical-history",
    response_model=List[MedicalHistoryResponse],
    summary="Retrieve own patient-reported and clinician-verified medical history",
)
def list_my_medical_history(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> List[MedicalHistoryResponse] | JSONResponse:
    try:
        return PatientService(db).list_own_medical_history(current_user)
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.post(
    "/me/medical-history",
    response_model=MedicalHistoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a patient-reported medical history record",
)
def create_my_medical_history(
    payload: MedicalHistoryPayloadRequest,
    _: None = Depends(require_csrf_if_cookie_auth),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> MedicalHistoryResponse | JSONResponse:
    try:
        return PatientService(db).create_own_medical_history(current_user, payload)
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.put(
    "/me/medical-history/{entry_id}",
    response_model=MedicalHistoryResponse,
    summary="Update an existing patient-reported medical history record",
)
def update_my_medical_history(
    entry_id: uuid.UUID,
    payload: MedicalHistoryPayloadRequest,
    _: None = Depends(require_csrf_if_cookie_auth),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> MedicalHistoryResponse | JSONResponse:
    try:
        return PatientService(db).update_own_medical_history(current_user, entry_id, payload)
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.get(
    "/me/consents",
    response_model=PatientConsentHistoryResponse,
    summary="Retrieve own versioned consent history and effective consent statuses",
)
def list_my_consents(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PatientConsentHistoryResponse | JSONResponse:
    try:
        return PatientService(db).list_own_consents(current_user)
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.post(
    "/me/consents",
    response_model=ConsentRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Grant a new versioned patient consent",
)
def grant_my_consent(
    payload: ConsentGrantRequest,
    _: None = Depends(require_csrf_if_cookie_auth),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ConsentRecordResponse | JSONResponse:
    try:
        return PatientService(db).grant_own_consent(current_user, payload)
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.post(
    "/me/consents/{consent_id}/withdraw",
    response_model=ConsentRecordResponse,
    summary="Withdraw an active consent record",
)
def withdraw_my_consent(
    consent_id: uuid.UUID,
    payload: ConsentWithdrawRequest,
    _: None = Depends(require_csrf_if_cookie_auth),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ConsentRecordResponse | JSONResponse:
    try:
        return PatientService(db).withdraw_own_consent(current_user, consent_id, payload)
    except PatientServiceError as exc:
        return _patient_error(exc)


# --- Clinic-Scoped Staff Endpoints ---


@router.get(
    "/clinic/{clinic_id}",
    response_model=ClinicPatientDirectoryResponse,
    summary="List enrolled patients strictly within an authorized clinic",
)
def list_clinic_patients(
    context: ClinicAccessContext = Depends(
        require_clinic_membership(
            allowed_roles=[
                ClinicRole.CLINIC_ADMIN,
                ClinicRole.OPHTHALMOLOGIST,
                ClinicRole.TECHNICIAN,
            ],
            allow_super_admin=False,
        )
    ),
    db: Session = Depends(get_db),
) -> ClinicPatientDirectoryResponse:
    return PatientService(db).list_clinic_patients(
        clinic_id=context.clinic_id,
        clinic_name=context.clinic_name,
        actor=context.user,
        caller_role=context.membership_role,
    )


@router.post(
    "/clinic/{clinic_id}/associations",
    response_model=PatientClinicAssociationSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Enroll an existing patient into an authorized clinic (Clinic Admin only)",
)
def create_clinic_patient_association(
    payload: ClinicPatientAssociationCreateRequest,
    _: None = Depends(require_csrf_if_cookie_auth),
    context: ClinicAccessContext = Depends(
        require_clinic_membership(
            allowed_roles=[ClinicRole.CLINIC_ADMIN],
            allow_super_admin=False,
        )
    ),
    db: Session = Depends(get_db),
) -> PatientClinicAssociationSummary | JSONResponse:
    try:
        return PatientService(db).associate_patient_with_clinic(
            clinic_id=context.clinic_id,
            actor=context.user,
            payload=payload,
        )
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.patch(
    "/clinic/{clinic_id}/associations/{patient_id}",
    response_model=PatientClinicAssociationSummary,
    summary="Transition an active clinic-patient association while retaining history",
)
def update_clinic_patient_association(
    patient_id: uuid.UUID,
    payload: ClinicPatientAssociationUpdateRequest,
    _: None = Depends(require_csrf_if_cookie_auth),
    context: ClinicAccessContext = Depends(
        require_clinic_membership(
            allowed_roles=[ClinicRole.CLINIC_ADMIN],
            allow_super_admin=False,
        )
    ),
    db: Session = Depends(get_db),
) -> PatientClinicAssociationSummary | JSONResponse:
    try:
        return PatientService(db).update_clinic_association_status(
            clinic_id=context.clinic_id,
            patient_id=patient_id,
            actor=context.user,
            payload=payload,
        )
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.get(
    "/clinic/{clinic_id}/patients/{patient_id}",
    response_model=ClinicPatientDetailResponse,
    summary="View enrolled patient profile and consents within an authorized clinic",
)
def get_clinic_patient_detail(
    patient_id: uuid.UUID,
    context: ClinicAccessContext = Depends(
        require_clinic_membership(
            allowed_roles=[ClinicRole.CLINIC_ADMIN, ClinicRole.OPHTHALMOLOGIST],
            allow_super_admin=False,
        )
    ),
    db: Session = Depends(get_db),
) -> ClinicPatientDetailResponse | JSONResponse:
    try:
        return PatientService(db).get_clinic_patient_detail(
            clinic_id=context.clinic_id,
            clinic_name=context.clinic_name,
            patient_id=patient_id,
            actor=context.user,
            caller_role=context.membership_role,
        )
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.get(
    "/clinic/{clinic_id}/patients/{patient_id}/medical-history",
    response_model=List[MedicalHistoryResponse],
    summary="View medical history for an enrolled clinic patient (Ophthalmologist only)",
)
def list_clinic_patient_medical_history(
    patient_id: uuid.UUID,
    context: ClinicAccessContext = Depends(
        require_clinic_membership(
            allowed_roles=[ClinicRole.OPHTHALMOLOGIST],
            allow_super_admin=False,
        )
    ),
    db: Session = Depends(get_db),
) -> List[MedicalHistoryResponse] | JSONResponse:
    try:
        return PatientService(db).list_clinic_patient_medical_history(
            clinic_id=context.clinic_id,
            patient_id=patient_id,
            actor=context.user,
        )
    except PatientServiceError as exc:
        return _patient_error(exc)


@router.post(
    "/clinic/{clinic_id}/patients/{patient_id}/medical-history",
    response_model=MedicalHistoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record clinician-verified medical history for an enrolled patient (Ophthalmologist only)",
)
def create_clinician_verified_history(
    patient_id: uuid.UUID,
    payload: MedicalHistoryPayloadRequest,
    _: None = Depends(require_csrf_if_cookie_auth),
    context: ClinicAccessContext = Depends(
        require_clinic_membership(
            allowed_roles=[ClinicRole.OPHTHALMOLOGIST],
            allow_super_admin=False,
        )
    ),
    db: Session = Depends(get_db),
) -> MedicalHistoryResponse | JSONResponse:
    try:
        return PatientService(db).record_clinician_verified_history(
            clinic_id=context.clinic_id,
            patient_id=patient_id,
            actor=context.user,
            payload=payload,
        )
    except PatientServiceError as exc:
        return _patient_error(exc)
