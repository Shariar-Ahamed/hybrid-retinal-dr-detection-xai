"""Business logic, ownership checks, clinic scoping, consent lifecycle, and audit logging."""

from __future__ import annotations

from datetime import datetime, timezone
import secrets
from typing import List, Optional
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.enums import (
    AssociationStatus,
    ClinicRole,
    ConsentStatus,
    ConsentType,
    HistoryEntrySource,
    StakeholderRole,
)
from backend.app.models.patient_clinic_association import PatientClinicAssociation
from backend.app.models.patient_consent import PatientConsent
from backend.app.models.patient_medical_history import PatientMedicalHistory
from backend.app.models.patient_profile import PatientProfile
from backend.app.models.user import User
from backend.app.repositories.auth_repository import AuthRepository
from backend.app.repositories.patient_repository import PatientRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.patient import (
    ClinicPatientAssociationCreateRequest,
    ClinicPatientAssociationUpdateRequest,
    ClinicPatientDetailResponse,
    ClinicPatientDirectoryItem,
    ClinicPatientDirectoryResponse,
    ConsentGrantRequest,
    ConsentRecordResponse,
    ConsentTypeEffectiveStatus,
    ConsentWithdrawRequest,
    MedicalHistoryPayloadRequest,
    MedicalHistoryResponse,
    PatientClinicAssociationSummary,
    PatientConsentHistoryResponse,
    PatientProfileCreateRequest,
    PatientProfileResponse,
    PatientProfileUpdateRequest,
)


class PatientServiceError(Exception):
    """Domain error mapped cleanly to HTTP responses without leaking sensitive data."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def _generate_patient_ref() -> str:
    return f"PT-{secrets.token_hex(4).upper()}"


def _to_association_summary(assoc: PatientClinicAssociation) -> PatientClinicAssociationSummary:
    clinic = assoc.clinic
    return PatientClinicAssociationSummary(
        association_id=assoc.id,
        clinic_id=assoc.clinic_id,
        clinic_name=clinic.name if clinic else "Unknown Clinic",
        clinic_slug=clinic.slug if clinic else "",
        association_status=assoc.association_status,
        enrolled_at=assoc.enrolled_at,
        ended_at=assoc.ended_at,
    )


def _to_profile_response(profile: PatientProfile) -> PatientProfileResponse:
    assocs = [_to_association_summary(a) for a in profile.clinic_associations]
    return PatientProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        patient_ref=profile.patient_ref,
        display_name=profile.display_name,
        date_of_birth=profile.date_of_birth,
        sex=profile.sex,
        contact_phone=profile.contact_phone,
        emergency_contact_name=profile.emergency_contact_name,
        emergency_contact_phone=profile.emergency_contact_phone,
        is_active=profile.is_active,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
        clinic_associations=assocs,
    )


def _to_history_response(record: PatientMedicalHistory) -> MedicalHistoryResponse:
    return MedicalHistoryResponse(
        id=record.id,
        patient_id=record.patient_id,
        clinic_id=record.clinic_id,
        entry_source=HistoryEntrySource(record.entry_source),
        diabetes_type=record.diabetes_type,
        diabetes_duration_years=record.diabetes_duration_years,
        existing_diagnoses=list(record.existing_diagnoses or []),
        medical_conditions=list(record.medical_conditions or []),
        family_history=list(record.family_history or []),
        current_medications=list(record.current_medications or []),
        allergies=list(record.allergies or []),
        clinical_notes=record.clinical_notes,
        recorded_by_user_id=record.recorded_by_user_id,
        verified_by_user_id=record.verified_by_user_id,
        verified_at=record.verified_at,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _to_consent_response(record: PatientConsent) -> ConsentRecordResponse:
    return ConsentRecordResponse(
        id=record.id,
        patient_id=record.patient_id,
        clinic_id=record.clinic_id,
        consent_type=ConsentType(record.consent_type),
        purpose=record.purpose,
        document_version=record.document_version,
        status=ConsentStatus(record.status),
        granted_at=record.granted_at,
        withdrawn_at=record.withdrawn_at,
        withdrawal_reason=record.withdrawal_reason,
        recorded_by_user_id=record.recorded_by_user_id,
        withdrawn_by_user_id=record.withdrawn_by_user_id,
        created_at=record.created_at,
    )


def build_consent_history_response(
    patient_id: uuid.UUID,
    records: List[PatientConsent],
) -> PatientConsentHistoryResponse:
    """Compute independent effective consent state per ConsentType from ordered history."""
    effective: List[ConsentTypeEffectiveStatus] = []
    for ctype in ConsentType:
        matching = [r for r in records if r.consent_type == ctype.value]
        if not matching:
            effective.append(
                ConsentTypeEffectiveStatus(
                    consent_type=ctype,
                    is_granted_active=False,
                )
            )
            continue
        latest = matching[0]
        is_active = (
            latest.status == ConsentStatus.GRANTED.value
            and latest.withdrawn_at is None
        )
        effective.append(
            ConsentTypeEffectiveStatus(
                consent_type=ctype,
                is_granted_active=is_active,
                latest_status=ConsentStatus(latest.status),
                latest_document_version=latest.document_version,
                latest_consent_id=latest.id,
                updated_at=latest.withdrawn_at or latest.granted_at,
            )
        )
    return PatientConsentHistoryResponse(
        patient_id=patient_id,
        effective_statuses=effective,
        history=[_to_consent_response(r) for r in records],
    )


class PatientService:
    """Coordinates patient management workflows with strict RBAC and IDOR safeguards."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.patients = PatientRepository(session)
        self.users = UserRepository(session)
        self.audit = AuthRepository(session)

    def _require_patient_actor(self, user: User) -> None:
        """Ensure non-patient privileged roles do not repurpose self-service patient endpoints."""
        has_patient_role = user.system_role == StakeholderRole.PATIENT.value or any(
            m.role == ClinicRole.PATIENT.value for m in user.memberships
        )
        if not has_patient_role:
            raise PatientServiceError(
                403,
                "patient_role_required",
                "Patient self-service endpoints are restricted to Patient accounts.",
            )

    def _require_own_profile(self, user: User) -> PatientProfile:
        self._require_patient_actor(user)
        profile = self.patients.get_profile_by_user_id(user.id)
        if profile is None:
            raise PatientServiceError(
                404,
                "patient_profile_not_found",
                "Patient profile has not been completed yet.",
            )
        return profile

    def _require_enrolled_patient(
        self,
        *,
        clinic_id: uuid.UUID,
        patient_id: uuid.UUID,
    ) -> tuple[PatientProfile, PatientClinicAssociation]:
        assoc = self.patients.get_active_association(patient_id=patient_id, clinic_id=clinic_id)
        if assoc is None:
            # Generic 404 prevents leaking whether patient_id exists in another clinic (IDOR prevention).
            raise PatientServiceError(
                404,
                "patient_not_in_clinic",
                "Patient record not found in the authorized clinic.",
            )
        profile = self.patients.get_profile_by_id(patient_id)
        if profile is None or not profile.is_active:
            raise PatientServiceError(
                404,
                "patient_not_in_clinic",
                "Patient record not found in the authorized clinic.",
            )
        return profile, assoc

    # --- Patient Self-Service Workflows ---

    def create_own_profile(
        self,
        user: User,
        payload: PatientProfileCreateRequest,
    ) -> PatientProfileResponse:
        self._require_patient_actor(user)
        if self.patients.get_profile_by_user_id(user.id) is not None:
            raise PatientServiceError(
                409,
                "patient_profile_already_exists",
                "Patient profile already exists for this account.",
            )

        profile = self.patients.create_profile(
            user_id=user.id,
            patient_ref=_generate_patient_ref(),
            display_name=payload.display_name or user.full_name,
            date_of_birth=payload.date_of_birth,
            sex=payload.sex.value if payload.sex else None,
            contact_phone=payload.contact_phone or user.phone,
            emergency_contact_name=payload.emergency_contact_name,
            emergency_contact_phone=payload.emergency_contact_phone,
        )
        self.audit.record_audit_log(
            user_id=user.id,
            event_type="patient.profile.created",
            resource_type="patient_profile",
            resource_id=str(profile.id),
            metadata={"patient_ref": profile.patient_ref},
        )
        self.session.commit()
        loaded = self.patients.get_profile_by_id(profile.id) or profile
        return _to_profile_response(loaded)

    def get_own_profile(self, user: User) -> PatientProfileResponse:
        profile = self._require_own_profile(user)
        self.audit.record_audit_log(
            user_id=user.id,
            event_type="patient.profile.viewed",
            resource_type="patient_profile",
            resource_id=str(profile.id),
            metadata={"scope": "self"},
        )
        self.session.commit()
        return _to_profile_response(profile)

    def update_own_profile(
        self,
        user: User,
        payload: PatientProfileUpdateRequest,
    ) -> PatientProfileResponse:
        profile = self._require_own_profile(user)
        fields_set = payload.model_fields_set
        if "display_name" in fields_set and payload.display_name is not None:
            profile.display_name = payload.display_name
        if "date_of_birth" in fields_set:
            profile.date_of_birth = payload.date_of_birth
        if "sex" in fields_set:
            profile.sex = payload.sex.value if payload.sex else None
        if "contact_phone" in fields_set:
            profile.contact_phone = payload.contact_phone
        if "emergency_contact_name" in fields_set:
            profile.emergency_contact_name = payload.emergency_contact_name
        if "emergency_contact_phone" in fields_set:
            profile.emergency_contact_phone = payload.emergency_contact_phone

        self.audit.record_audit_log(
            user_id=user.id,
            event_type="patient.profile.updated",
            resource_type="patient_profile",
            resource_id=str(profile.id),
            metadata={"updated_fields": sorted(fields_set)},
        )
        self.session.commit()
        loaded = self.patients.get_profile_by_id(profile.id) or profile
        return _to_profile_response(loaded)

    def list_own_medical_history(self, user: User) -> List[MedicalHistoryResponse]:
        profile = self._require_own_profile(user)
        entries = self.patients.list_medical_histories(profile.id)
        self.audit.record_audit_log(
            user_id=user.id,
            event_type="patient.medical_history.viewed",
            resource_type="patient_profile",
            resource_id=str(profile.id),
            metadata={"scope": "self", "entry_count": len(entries)},
        )
        self.session.commit()
        return [_to_history_response(e) for e in entries]

    def create_own_medical_history(
        self,
        user: User,
        payload: MedicalHistoryPayloadRequest,
    ) -> MedicalHistoryResponse:
        profile = self._require_own_profile(user)
        entry = self.patients.create_medical_history(
            patient_id=profile.id,
            clinic_id=None,
            entry_source=HistoryEntrySource.PATIENT_REPORTED.value,
            diabetes_type=payload.diabetes_type.value if payload.diabetes_type else None,
            diabetes_duration_years=payload.diabetes_duration_years,
            existing_diagnoses=payload.existing_diagnoses,
            medical_conditions=payload.medical_conditions,
            family_history=payload.family_history,
            current_medications=payload.current_medications,
            allergies=payload.allergies,
            clinical_notes=payload.clinical_notes,
            recorded_by_user_id=user.id,
            verified_by_user_id=None,
            verified_at=None,
        )
        self.audit.record_audit_log(
            user_id=user.id,
            event_type="patient.medical_history.reported",
            resource_type="patient_medical_history",
            resource_id=str(entry.id),
            metadata={"entry_source": HistoryEntrySource.PATIENT_REPORTED.value},
        )
        self.session.commit()
        return _to_history_response(entry)

    def update_own_medical_history(
        self,
        user: User,
        entry_id: uuid.UUID,
        payload: MedicalHistoryPayloadRequest,
    ) -> MedicalHistoryResponse:
        profile = self._require_own_profile(user)
        entry = self.patients.get_medical_history_by_id(entry_id)
        if entry is None or entry.patient_id != profile.id:
            raise PatientServiceError(
                404,
                "medical_history_not_found",
                "Medical history entry not found.",
            )
        if entry.entry_source != HistoryEntrySource.PATIENT_REPORTED.value:
            raise PatientServiceError(
                403,
                "clinician_record_immutable_by_patient",
                "Clinician-verified medical history entries cannot be modified by patients.",
            )

        entry.diabetes_type = payload.diabetes_type.value if payload.diabetes_type else None
        entry.diabetes_duration_years = payload.diabetes_duration_years
        entry.existing_diagnoses = payload.existing_diagnoses
        entry.medical_conditions = payload.medical_conditions
        entry.family_history = payload.family_history
        entry.current_medications = payload.current_medications
        entry.allergies = payload.allergies
        entry.clinical_notes = payload.clinical_notes

        self.audit.record_audit_log(
            user_id=user.id,
            event_type="patient.medical_history.updated",
            resource_type="patient_medical_history",
            resource_id=str(entry.id),
            metadata={"entry_source": HistoryEntrySource.PATIENT_REPORTED.value},
        )
        self.session.commit()
        return _to_history_response(entry)

    def list_own_consents(self, user: User) -> PatientConsentHistoryResponse:
        profile = self._require_own_profile(user)
        records = self.patients.list_consents(profile.id)
        self.audit.record_audit_log(
            user_id=user.id,
            event_type="patient.consent.viewed",
            resource_type="patient_profile",
            resource_id=str(profile.id),
            metadata={"scope": "self", "record_count": len(records)},
        )
        self.session.commit()
        return build_consent_history_response(profile.id, records)

    def grant_own_consent(
        self,
        user: User,
        payload: ConsentGrantRequest,
    ) -> ConsentRecordResponse:
        profile = self._require_own_profile(user)
        if payload.clinic_id is not None:
            clinic = self.users.get_clinic_by_id(payload.clinic_id)
            if clinic is None or not clinic.is_active:
                raise PatientServiceError(404, "clinic_not_found", "Referenced clinic not found.")

        now = datetime.now(timezone.utc)
        record = self.patients.create_consent(
            patient_id=profile.id,
            clinic_id=payload.clinic_id,
            consent_type=payload.consent_type.value,
            purpose=payload.purpose,
            document_version=payload.document_version,
            granted_at=now,
            recorded_by_user_id=user.id,
        )
        self.audit.record_audit_log(
            user_id=user.id,
            event_type="patient.consent.granted",
            resource_type="patient_consent",
            resource_id=str(record.id),
            metadata={
                "consent_type": payload.consent_type.value,
                "document_version": payload.document_version,
                "clinic_id": str(payload.clinic_id) if payload.clinic_id else None,
            },
        )
        self.session.commit()
        return _to_consent_response(record)

    def withdraw_own_consent(
        self,
        user: User,
        consent_id: uuid.UUID,
        payload: ConsentWithdrawRequest,
    ) -> ConsentRecordResponse:
        profile = self._require_own_profile(user)
        record = self.patients.get_consent_by_id(consent_id)
        if record is None or record.patient_id != profile.id:
            raise PatientServiceError(404, "consent_not_found", "Consent record not found.")
        if record.status == ConsentStatus.WITHDRAWN.value or record.withdrawn_at is not None:
            raise PatientServiceError(
                409,
                "consent_already_withdrawn",
                "This consent record has already been withdrawn.",
            )

        now = datetime.now(timezone.utc)
        record.status = ConsentStatus.WITHDRAWN.value
        record.withdrawn_at = now
        record.withdrawn_by_user_id = user.id
        record.withdrawal_reason = payload.withdrawal_reason

        self.audit.record_audit_log(
            user_id=user.id,
            event_type="patient.consent.withdrawn",
            resource_type="patient_consent",
            resource_id=str(record.id),
            metadata={
                "consent_type": record.consent_type,
                "document_version": record.document_version,
            },
        )
        self.session.commit()
        return _to_consent_response(record)

    # --- Clinic-Scoped Staff Workflows ---

    def list_clinic_patients(
        self,
        *,
        clinic_id: uuid.UUID,
        clinic_name: str,
        actor: User,
        caller_role: str,
    ) -> ClinicPatientDirectoryResponse:
        assocs = self.patients.list_active_associations_for_clinic(clinic_id)
        is_technician = caller_role == ClinicRole.TECHNICIAN.value
        items: List[ClinicPatientDirectoryItem] = []

        for assoc in assocs:
            pt = assoc.patient
            if pt is None or not pt.is_active:
                continue
            consents = self.patients.list_consents(pt.id, clinic_id=clinic_id)
            effective = build_consent_history_response(pt.id, consents).effective_statuses
            status_map = {item.consent_type: item.is_granted_active for item in effective}

            items.append(
                ClinicPatientDirectoryItem(
                    patient_id=pt.id,
                    patient_ref=pt.patient_ref,
                    display_name=pt.display_name,
                    association_status=assoc.association_status,
                    enrolled_at=assoc.enrolled_at,
                    date_of_birth=None if is_technician else pt.date_of_birth,
                    sex=None if is_technician else pt.sex,
                    ai_screening_consent_granted=status_map.get(ConsentType.AI_SCREENING, False),
                    clinical_data_storage_consent_granted=(
                        False if is_technician else status_map.get(ConsentType.CLINICAL_DATA_STORAGE, False)
                    ),
                )
            )

        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="patient.clinic_directory.viewed",
            resource_type="clinic",
            resource_id=str(clinic_id),
            metadata={"caller_role": caller_role, "returned_count": len(items)},
        )
        self.session.commit()
        return ClinicPatientDirectoryResponse(
            clinic_id=clinic_id,
            clinic_name=clinic_name,
            caller_role=caller_role,
            patients=items,
        )

    def associate_patient_with_clinic(
        self,
        *,
        clinic_id: uuid.UUID,
        actor: User,
        payload: ClinicPatientAssociationCreateRequest,
    ) -> PatientClinicAssociationSummary:
        target_profile: Optional[PatientProfile] = None
        if payload.patient_id is not None:
            target_profile = self.patients.get_profile_by_id(payload.patient_id)
        elif payload.patient_ref:
            target_profile = self.patients.get_profile_by_ref(payload.patient_ref.upper())

        if target_profile is None or not target_profile.is_active:
            raise PatientServiceError(
                404,
                "patient_not_found",
                "Specified patient profile was not found.",
            )

        existing = self.patients.get_active_association(
            patient_id=target_profile.id,
            clinic_id=clinic_id,
        )
        if existing is not None:
            raise PatientServiceError(
                409,
                "association_already_active",
                "Patient already has an active association with this clinic.",
            )

        now = datetime.now(timezone.utc)
        try:
            assoc = self.patients.create_association(
                patient_id=target_profile.id,
                clinic_id=clinic_id,
                enrolled_by_user_id=actor.id,
                notes=payload.notes,
                enrolled_at=now,
            )
            self.audit.record_audit_log(
                user_id=actor.id,
                event_type="patient.clinic_association.created",
                resource_type="patient_clinic_association",
                resource_id=str(assoc.id),
                metadata={"clinic_id": str(clinic_id), "patient_id": str(target_profile.id)},
            )
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise PatientServiceError(
                409,
                "association_already_active",
                "Patient already has an active association with this clinic.",
            ) from exc

        assoc.clinic = self.users.get_clinic_by_id(clinic_id)
        return _to_association_summary(assoc)

    def update_clinic_association_status(
        self,
        *,
        clinic_id: uuid.UUID,
        patient_id: uuid.UUID,
        actor: User,
        payload: ClinicPatientAssociationUpdateRequest,
    ) -> PatientClinicAssociationSummary:
        assoc = self.patients.get_active_association(patient_id=patient_id, clinic_id=clinic_id)
        if assoc is None:
            raise PatientServiceError(
                404,
                "patient_not_in_clinic",
                "Active clinic association not found for this patient.",
            )
        if payload.association_status == AssociationStatus.ACTIVE:
            raise PatientServiceError(
                400,
                "invalid_status_transition",
                "Association is already active.",
            )

        now = datetime.now(timezone.utc)
        assoc.association_status = payload.association_status.value
        assoc.ended_at = now
        if payload.notes:
            assoc.notes = payload.notes

        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="patient.clinic_association.updated",
            resource_type="patient_clinic_association",
            resource_id=str(assoc.id),
            metadata={"new_status": assoc.association_status, "clinic_id": str(clinic_id)},
        )
        self.session.commit()
        return _to_association_summary(assoc)

    def get_clinic_patient_detail(
        self,
        *,
        clinic_id: uuid.UUID,
        clinic_name: str,
        patient_id: uuid.UUID,
        actor: User,
        caller_role: str,
    ) -> ClinicPatientDetailResponse:
        profile, _ = self._require_enrolled_patient(clinic_id=clinic_id, patient_id=patient_id)
        consents = self.patients.list_consents(profile.id, clinic_id=clinic_id)
        consent_summary = build_consent_history_response(profile.id, consents)

        # Ophthalmologist only may read granular clinical medical history.
        can_read_history = caller_role == ClinicRole.OPHTHALMOLOGIST.value
        histories = (
            [_to_history_response(h) for h in self.patients.list_medical_histories(profile.id)]
            if can_read_history
            else []
        )

        # Restrict association list in clinic view to the authorized clinic only (prevent leaking other clinics)
        scoped_profile = _to_profile_response(profile)
        scoped_profile.clinic_associations = [
            a for a in scoped_profile.clinic_associations if a.clinic_id == clinic_id
        ]

        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="patient.clinic_profile.viewed",
            resource_type="patient_profile",
            resource_id=str(profile.id),
            metadata={
                "clinic_id": str(clinic_id),
                "caller_role": caller_role,
                "included_medical_history": can_read_history,
            },
        )
        self.session.commit()
        return ClinicPatientDetailResponse(
            clinic_id=clinic_id,
            clinic_name=clinic_name,
            caller_role=caller_role,
            profile=scoped_profile,
            consents=consent_summary,
            medical_history_access_granted=can_read_history,
            medical_histories=histories,
        )

    def list_clinic_patient_medical_history(
        self,
        *,
        clinic_id: uuid.UUID,
        patient_id: uuid.UUID,
        actor: User,
    ) -> List[MedicalHistoryResponse]:
        profile, _ = self._require_enrolled_patient(clinic_id=clinic_id, patient_id=patient_id)
        entries = self.patients.list_medical_histories(profile.id)
        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="patient.medical_history.viewed",
            resource_type="patient_profile",
            resource_id=str(profile.id),
            metadata={"clinic_id": str(clinic_id), "scope": "ophthalmologist"},
        )
        self.session.commit()
        return [_to_history_response(e) for e in entries]

    def record_clinician_verified_history(
        self,
        *,
        clinic_id: uuid.UUID,
        patient_id: uuid.UUID,
        actor: User,
        payload: MedicalHistoryPayloadRequest,
    ) -> MedicalHistoryResponse:
        profile, _ = self._require_enrolled_patient(clinic_id=clinic_id, patient_id=patient_id)
        now = datetime.now(timezone.utc)
        entry = self.patients.create_medical_history(
            patient_id=profile.id,
            clinic_id=clinic_id,
            entry_source=HistoryEntrySource.CLINICIAN_VERIFIED.value,
            diabetes_type=payload.diabetes_type.value if payload.diabetes_type else None,
            diabetes_duration_years=payload.diabetes_duration_years,
            existing_diagnoses=payload.existing_diagnoses,
            medical_conditions=payload.medical_conditions,
            family_history=payload.family_history,
            current_medications=payload.current_medications,
            allergies=payload.allergies,
            clinical_notes=payload.clinical_notes,
            recorded_by_user_id=actor.id,
            verified_by_user_id=actor.id,
            verified_at=now,
        )
        self.audit.record_audit_log(
            user_id=actor.id,
            event_type="patient.medical_history.verified",
            resource_type="patient_medical_history",
            resource_id=str(entry.id),
            metadata={"clinic_id": str(clinic_id), "patient_id": str(profile.id)},
        )
        self.session.commit()
        return _to_history_response(entry)
