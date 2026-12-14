"""Pydantic v2 request and response schemas for Patient Management Foundation."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.models.enums import (
    AssociationStatus,
    ConsentStatus,
    ConsentType,
    DiabetesType,
    HistoryEntrySource,
    PatientSex,
)


def _clean_optional_str(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _clean_string_list(items: List[str]) -> List[str]:
    seen: set[str] = set()
    cleaned: List[str] = []
    for raw in items[:50]:
        val = raw.strip()
        if not val:
            continue
        key = val.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(val[:160])
    return cleaned


class PatientProfileCreateRequest(BaseModel):
    """Self-service patient profile creation schema (minimal personal details)."""

    model_config = ConfigDict(extra="forbid")

    display_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    date_of_birth: Optional[date] = None
    sex: Optional[PatientSex] = None
    contact_phone: Optional[str] = Field(default=None, max_length=32)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=120)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=32)

    @field_validator("date_of_birth")
    @classmethod
    def _validate_dob(cls, value: Optional[date]) -> Optional[date]:
        if value is not None and value > date.today():
            raise ValueError("Date of birth cannot be in the future.")
        return value

    @field_validator("display_name", "contact_phone", "emergency_contact_name", "emergency_contact_phone")
    @classmethod
    def _strip_optional(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional_str(value)


class PatientProfileUpdateRequest(BaseModel):
    """Permitted patient profile self-update fields (cannot mutate IDs or clinic bindings)."""

    model_config = ConfigDict(extra="forbid")

    display_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    date_of_birth: Optional[date] = None
    sex: Optional[PatientSex] = None
    contact_phone: Optional[str] = Field(default=None, max_length=32)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=120)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=32)

    @field_validator("date_of_birth")
    @classmethod
    def _validate_dob(cls, value: Optional[date]) -> Optional[date]:
        if value is not None and value > date.today():
            raise ValueError("Date of birth cannot be in the future.")
        return value

    @field_validator("display_name", "contact_phone", "emergency_contact_name", "emergency_contact_phone")
    @classmethod
    def _strip_optional(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional_str(value)


class PatientClinicAssociationSummary(BaseModel):
    """Serialized association summary between a patient and a clinic."""

    association_id: uuid.UUID
    clinic_id: uuid.UUID
    clinic_name: str
    clinic_slug: str
    association_status: str
    enrolled_at: datetime
    ended_at: Optional[datetime] = None


class PatientProfileResponse(BaseModel):
    """Sanitized patient profile view."""

    id: uuid.UUID
    user_id: uuid.UUID
    patient_ref: str
    display_name: str
    date_of_birth: Optional[date] = None
    sex: Optional[str] = None
    contact_phone: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    clinic_associations: List[PatientClinicAssociationSummary]


class MedicalHistoryPayloadRequest(BaseModel):
    """Medical history payload shared across patient-reported and clinician-verified writes."""

    model_config = ConfigDict(extra="forbid")

    diabetes_type: Optional[DiabetesType] = None
    diabetes_duration_years: Optional[float] = Field(default=None, ge=0.0, le=120.0)
    existing_diagnoses: List[str] = Field(default_factory=list)
    medical_conditions: List[str] = Field(default_factory=list)
    family_history: List[str] = Field(default_factory=list)
    current_medications: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    clinical_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator(
        "existing_diagnoses",
        "medical_conditions",
        "family_history",
        "current_medications",
        "allergies",
    )
    @classmethod
    def _normalize_lists(cls, value: List[str]) -> List[str]:
        return _clean_string_list(value)

    @field_validator("clinical_notes")
    @classmethod
    def _clean_notes(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional_str(value)


class MedicalHistoryResponse(BaseModel):
    """Attributed medical history entry clearly distinguishing self-reported vs verified data."""

    id: uuid.UUID
    patient_id: uuid.UUID
    clinic_id: Optional[uuid.UUID] = None
    entry_source: HistoryEntrySource
    diabetes_type: Optional[str] = None
    diabetes_duration_years: Optional[float] = None
    existing_diagnoses: List[str]
    medical_conditions: List[str]
    family_history: List[str]
    current_medications: List[str]
    allergies: List[str]
    clinical_notes: Optional[str] = None
    recorded_by_user_id: Optional[uuid.UUID] = None
    verified_by_user_id: Optional[uuid.UUID] = None
    verified_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class ConsentGrantRequest(BaseModel):
    """Record a new versioned patient consent decision."""

    model_config = ConfigDict(extra="forbid")

    consent_type: ConsentType
    purpose: str = Field(min_length=5, max_length=500)
    document_version: str = Field(min_length=1, max_length=64)
    clinic_id: Optional[uuid.UUID] = None

    @field_validator("purpose", "document_version")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned


class ConsentWithdrawRequest(BaseModel):
    """Withdraw a granted consent record."""

    model_config = ConfigDict(extra="forbid")

    withdrawal_reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("withdrawal_reason")
    @classmethod
    def _strip_reason(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional_str(value)


class ConsentRecordResponse(BaseModel):
    """Single immutable consent history item."""

    id: uuid.UUID
    patient_id: uuid.UUID
    clinic_id: Optional[uuid.UUID] = None
    consent_type: ConsentType
    purpose: str
    document_version: str
    status: ConsentStatus
    granted_at: datetime
    withdrawn_at: Optional[datetime] = None
    withdrawal_reason: Optional[str] = None
    recorded_by_user_id: Optional[uuid.UUID] = None
    withdrawn_by_user_id: Optional[uuid.UUID] = None
    created_at: datetime


class ConsentTypeEffectiveStatus(BaseModel):
    """Independent active status summary per consent type."""

    consent_type: ConsentType
    is_granted_active: bool
    latest_status: Optional[ConsentStatus] = None
    latest_document_version: Optional[str] = None
    latest_consent_id: Optional[uuid.UUID] = None
    updated_at: Optional[datetime] = None


class PatientConsentHistoryResponse(BaseModel):
    """Full consent timeline alongside independent effective status per consent scope."""

    patient_id: uuid.UUID
    effective_statuses: List[ConsentTypeEffectiveStatus]
    history: List[ConsentRecordResponse]


class ClinicPatientAssociationCreateRequest(BaseModel):
    """Enroll an existing patient (by patient_ref or patient_id) into a clinic."""

    model_config = ConfigDict(extra="forbid")

    patient_ref: Optional[str] = Field(default=None, max_length=32)
    patient_id: Optional[uuid.UUID] = None
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("patient_ref", "notes")
    @classmethod
    def _clean(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional_str(value)


class ClinicPatientAssociationUpdateRequest(BaseModel):
    """Transition an active clinic-patient association while retaining history."""

    model_config = ConfigDict(extra="forbid")

    association_status: AssociationStatus
    notes: Optional[str] = Field(default=None, max_length=500)


class ClinicPatientDirectoryItem(BaseModel):
    """Clinic-scoped directory row minimized according to caller role."""

    patient_id: uuid.UUID
    patient_ref: str
    display_name: str
    association_status: str
    enrolled_at: datetime
    date_of_birth: Optional[date] = None
    sex: Optional[str] = None
    ai_screening_consent_granted: bool
    clinical_data_storage_consent_granted: bool


class ClinicPatientDirectoryResponse(BaseModel):
    """Paginated/list directory response strictly scoped to one authorized clinic."""

    clinic_id: uuid.UUID
    clinic_name: str
    caller_role: str
    patients: List[ClinicPatientDirectoryItem]


class ClinicPatientDetailResponse(BaseModel):
    """Clinic-scoped patient inspection payload enforcing role boundaries."""

    clinic_id: uuid.UUID
    clinic_name: str
    caller_role: str
    profile: PatientProfileResponse
    consents: PatientConsentHistoryResponse
    medical_history_access_granted: bool
    medical_histories: List[MedicalHistoryResponse]
