"""Repository for patient profiles, clinic associations, medical histories, and consents."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.models.enums import AssociationStatus, ConsentStatus
from backend.app.models.patient_clinic_association import PatientClinicAssociation
from backend.app.models.patient_consent import PatientConsent
from backend.app.models.patient_medical_history import PatientMedicalHistory
from backend.app.models.patient_profile import PatientProfile


class PatientRepository:
    """Relational persistence operations for Patient Management Foundation."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_profile_by_id(self, patient_id: uuid.UUID) -> Optional[PatientProfile]:
        stmt = (
            select(PatientProfile)
            .options(
                joinedload(PatientProfile.clinic_associations).joinedload(
                    PatientClinicAssociation.clinic
                )
            )
            .where(PatientProfile.id == patient_id)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_profile_by_user_id(self, user_id: uuid.UUID) -> Optional[PatientProfile]:
        stmt = (
            select(PatientProfile)
            .options(
                joinedload(PatientProfile.clinic_associations).joinedload(
                    PatientClinicAssociation.clinic
                )
            )
            .where(PatientProfile.user_id == user_id)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_profile_by_ref(self, patient_ref: str) -> Optional[PatientProfile]:
        stmt = (
            select(PatientProfile)
            .options(
                joinedload(PatientProfile.clinic_associations).joinedload(
                    PatientClinicAssociation.clinic
                )
            )
            .where(PatientProfile.patient_ref == patient_ref)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def create_profile(
        self,
        *,
        user_id: uuid.UUID,
        patient_ref: str,
        display_name: str,
        date_of_birth: Optional[date],
        sex: Optional[str],
        contact_phone: Optional[str],
        emergency_contact_name: Optional[str],
        emergency_contact_phone: Optional[str],
    ) -> PatientProfile:
        profile = PatientProfile(
            user_id=user_id,
            patient_ref=patient_ref,
            display_name=display_name,
            date_of_birth=date_of_birth,
            sex=sex,
            contact_phone=contact_phone,
            emergency_contact_name=emergency_contact_name,
            emergency_contact_phone=emergency_contact_phone,
            is_active=True,
        )
        self.session.add(profile)
        self.session.flush()
        return profile

    def get_active_association(
        self,
        *,
        patient_id: uuid.UUID,
        clinic_id: uuid.UUID,
    ) -> Optional[PatientClinicAssociation]:
        stmt = (
            select(PatientClinicAssociation)
            .options(joinedload(PatientClinicAssociation.clinic))
            .where(
                PatientClinicAssociation.patient_id == patient_id,
                PatientClinicAssociation.clinic_id == clinic_id,
                PatientClinicAssociation.association_status == AssociationStatus.ACTIVE.value,
            )
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def list_associations_for_patient(
        self,
        patient_id: uuid.UUID,
    ) -> List[PatientClinicAssociation]:
        stmt = (
            select(PatientClinicAssociation)
            .options(joinedload(PatientClinicAssociation.clinic))
            .where(PatientClinicAssociation.patient_id == patient_id)
            .order_by(PatientClinicAssociation.enrolled_at.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def list_active_associations_for_clinic(
        self,
        clinic_id: uuid.UUID,
    ) -> List[PatientClinicAssociation]:
        stmt = (
            select(PatientClinicAssociation)
            .options(joinedload(PatientClinicAssociation.patient))
            .where(
                PatientClinicAssociation.clinic_id == clinic_id,
                PatientClinicAssociation.association_status == AssociationStatus.ACTIVE.value,
            )
            .order_by(PatientClinicAssociation.enrolled_at.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def create_association(
        self,
        *,
        patient_id: uuid.UUID,
        clinic_id: uuid.UUID,
        enrolled_by_user_id: uuid.UUID,
        notes: Optional[str],
        enrolled_at: datetime,
    ) -> PatientClinicAssociation:
        assoc = PatientClinicAssociation(
            patient_id=patient_id,
            clinic_id=clinic_id,
            association_status=AssociationStatus.ACTIVE.value,
            enrolled_by_user_id=enrolled_by_user_id,
            notes=notes,
            enrolled_at=enrolled_at,
        )
        self.session.add(assoc)
        self.session.flush()
        return assoc

    def list_medical_histories(
        self,
        patient_id: uuid.UUID,
    ) -> List[PatientMedicalHistory]:
        stmt = (
            select(PatientMedicalHistory)
            .where(
                PatientMedicalHistory.patient_id == patient_id,
                PatientMedicalHistory.is_active.is_(True),
            )
            .order_by(PatientMedicalHistory.created_at.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_medical_history_by_id(
        self,
        entry_id: uuid.UUID,
    ) -> Optional[PatientMedicalHistory]:
        stmt = select(PatientMedicalHistory).where(
            PatientMedicalHistory.id == entry_id,
            PatientMedicalHistory.is_active.is_(True),
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def create_medical_history(
        self,
        *,
        patient_id: uuid.UUID,
        clinic_id: Optional[uuid.UUID],
        entry_source: str,
        diabetes_type: Optional[str],
        diabetes_duration_years: Optional[float],
        existing_diagnoses: List[str],
        medical_conditions: List[str],
        family_history: List[str],
        current_medications: List[str],
        allergies: List[str],
        clinical_notes: Optional[str],
        recorded_by_user_id: uuid.UUID,
        verified_by_user_id: Optional[uuid.UUID],
        verified_at: Optional[datetime],
    ) -> PatientMedicalHistory:
        record = PatientMedicalHistory(
            patient_id=patient_id,
            clinic_id=clinic_id,
            entry_source=entry_source,
            diabetes_type=diabetes_type,
            diabetes_duration_years=diabetes_duration_years,
            existing_diagnoses=existing_diagnoses,
            medical_conditions=medical_conditions,
            family_history=family_history,
            current_medications=current_medications,
            allergies=allergies,
            clinical_notes=clinical_notes,
            recorded_by_user_id=recorded_by_user_id,
            verified_by_user_id=verified_by_user_id,
            verified_at=verified_at,
            is_active=True,
        )
        self.session.add(record)
        self.session.flush()
        return record

    def list_consents(
        self,
        patient_id: uuid.UUID,
        *,
        clinic_id: Optional[uuid.UUID] = None,
    ) -> List[PatientConsent]:
        stmt = select(PatientConsent).where(PatientConsent.patient_id == patient_id)
        if clinic_id is not None:
            stmt = stmt.where(
                (PatientConsent.clinic_id == clinic_id) | (PatientConsent.clinic_id.is_(None))
            )
        stmt = stmt.order_by(PatientConsent.created_at.desc())
        return list(self.session.execute(stmt).scalars().all())

    def get_consent_by_id(self, consent_id: uuid.UUID) -> Optional[PatientConsent]:
        stmt = select(PatientConsent).where(PatientConsent.id == consent_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def create_consent(
        self,
        *,
        patient_id: uuid.UUID,
        clinic_id: Optional[uuid.UUID],
        consent_type: str,
        purpose: str,
        document_version: str,
        granted_at: datetime,
        recorded_by_user_id: uuid.UUID,
    ) -> PatientConsent:
        record = PatientConsent(
            patient_id=patient_id,
            clinic_id=clinic_id,
            consent_type=consent_type,
            purpose=purpose,
            document_version=document_version,
            status=ConsentStatus.GRANTED.value,
            granted_at=granted_at,
            recorded_by_user_id=recorded_by_user_id,
        )
        self.session.add(record)
        self.session.flush()
        return record
