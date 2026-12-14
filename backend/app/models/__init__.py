"""SQLAlchemy ORM model exports for Alembic metadata discovery."""

from backend.app.models.ai_analysis import AIAnalysis
from backend.app.models.analysis_artifact import AnalysisArtifact
from backend.app.models.analysis_event import AnalysisEvent
from backend.app.models.audit_log import AuditLog
from backend.app.models.clinic import Clinic
from backend.app.models.clinic_membership import ClinicMembership
from backend.app.models.enums import (
    ANALYSIS_EVENT_TYPE_VALUES,
    ARTIFACT_TYPE_VALUES,
    ASSOCIATION_STATUS_VALUES,
    CLINIC_ROLE_VALUES,
    CONSENT_STATUS_VALUES,
    CONSENT_TYPE_VALUES,
    DIABETES_TYPE_VALUES,
    HISTORY_SOURCE_VALUES,
    MEMBERSHIP_STATUS_VALUES,
    PATIENT_SEX_VALUES,
    SCAN_PROCESSING_STATUS_VALUES,
    SCAN_RETENTION_STATUS_VALUES,
    SYSTEM_ROLE_VALUES,
    AnalysisEventType,
    ArtifactType,
    AssociationStatus,
    ClinicRole,
    ConsentStatus,
    ConsentType,
    DiabetesType,
    HistoryEntrySource,
    MembershipStatus,
    PatientSex,
    ScanProcessingStatus,
    ScanRetentionStatus,
    StakeholderRole,
)
from backend.app.models.patient_clinic_association import PatientClinicAssociation
from backend.app.models.patient_consent import PatientConsent
from backend.app.models.patient_medical_history import PatientMedicalHistory
from backend.app.models.patient_profile import PatientProfile
from backend.app.models.refresh_token import RefreshToken
from backend.app.models.retinal_scan import RetinalScan
from backend.app.models.user import User

__all__ = [
    "AIAnalysis",
    "AnalysisArtifact",
    "AnalysisEvent",
    "AuditLog",
    "Clinic",
    "ClinicMembership",
    "PatientClinicAssociation",
    "PatientConsent",
    "PatientMedicalHistory",
    "PatientProfile",
    "RefreshToken",
    "RetinalScan",
    "User",
    "AnalysisEventType",
    "ArtifactType",
    "AssociationStatus",
    "ClinicRole",
    "ConsentStatus",
    "ConsentType",
    "DiabetesType",
    "HistoryEntrySource",
    "MembershipStatus",
    "PatientSex",
    "ScanProcessingStatus",
    "ScanRetentionStatus",
    "StakeholderRole",
    "ANALYSIS_EVENT_TYPE_VALUES",
    "ARTIFACT_TYPE_VALUES",
    "ASSOCIATION_STATUS_VALUES",
    "CLINIC_ROLE_VALUES",
    "CONSENT_STATUS_VALUES",
    "CONSENT_TYPE_VALUES",
    "DIABETES_TYPE_VALUES",
    "HISTORY_SOURCE_VALUES",
    "MEMBERSHIP_STATUS_VALUES",
    "PATIENT_SEX_VALUES",
    "SCAN_PROCESSING_STATUS_VALUES",
    "SCAN_RETENTION_STATUS_VALUES",
    "SYSTEM_ROLE_VALUES",
]
