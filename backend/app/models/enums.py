"""Canonical stakeholder roles, clinic membership states, and patient-domain enums."""

from enum import StrEnum


class StakeholderRole(StrEnum):
    """Six platform stakeholder roles defined in the PredictRX Retina blueprint."""

    SUPER_ADMIN = "super_admin"
    CLINIC_ADMIN = "clinic_admin"
    OPHTHALMOLOGIST = "ophthalmologist"
    TECHNICIAN = "technician"
    RESEARCHER = "researcher"
    PATIENT = "patient"


class ClinicRole(StrEnum):
    """Roles assignable inside an organization/clinic membership."""

    CLINIC_ADMIN = "clinic_admin"
    OPHTHALMOLOGIST = "ophthalmologist"
    TECHNICIAN = "technician"
    RESEARCHER = "researcher"
    PATIENT = "patient"


class MembershipStatus(StrEnum):
    """Lifecycle states for a user's clinic membership."""

    ACTIVE = "active"
    INVITED = "invited"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class PatientSex(StrEnum):
    """Optional clinically relevant demographic categories."""

    FEMALE = "female"
    MALE = "male"
    OTHER = "other"
    PREFER_NOT_TO_SAY = "prefer_not_to_say"


class AssociationStatus(StrEnum):
    """Lifecycle states for patient-to-clinic association."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    REVOKED = "revoked"
    TRANSFERRED = "transferred"


class HistoryEntrySource(StrEnum):
    """Distinguishes self-reported history from clinician-verified clinical entries."""

    PATIENT_REPORTED = "patient_reported"
    CLINICIAN_VERIFIED = "clinician_verified"


class DiabetesType(StrEnum):
    """Structured diabetes history categories."""

    NONE = "none"
    TYPE_1 = "type_1"
    TYPE_2 = "type_2"
    GESTATIONAL = "gestational"
    OTHER = "other"
    UNKNOWN = "unknown"


class ConsentType(StrEnum):
    """Granular independent consent purposes; granting one never implies another."""

    AI_SCREENING = "ai_screening"
    CLINICAL_DATA_STORAGE = "clinical_data_storage"
    CLINIC_SHARING = "clinic_sharing"
    RESEARCH_DEIDENTIFIED = "research_deidentified"


class ConsentStatus(StrEnum):
    """Versioned consent record status."""

    GRANTED = "granted"
    WITHDRAWN = "withdrawn"


class ScanProcessingStatus(StrEnum):
    """Lifecycle states for an uploaded retinal fundus scan."""

    UPLOADED = "uploaded"
    VALIDATED = "validated"
    REJECTED = "rejected"
    PROCESSING = "processing"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class ScanRetentionStatus(StrEnum):
    """Retention lifecycle states for stored retinal scan files."""

    ACTIVE = "active"
    ARCHIVED = "archived"
    PENDING_DELETION = "pending_deletion"
    DELETED = "deleted"


class ArtifactType(StrEnum):
    """Types of persisted explainability and retrieval artifacts."""

    ORIGINAL_IMAGE = "original_image"
    GRADCAM_HEATMAP = "gradcam_heatmap"
    GRADCAM_OVERLAY = "gradcam_overlay"
    VISUAL_RAG_METADATA = "visual_rag_metadata"
    CLINICAL_RAG_METADATA = "clinical_rag_metadata"


class AnalysisEventType(StrEnum):
    """Pipeline operational event stages separate from AuditLog."""

    UPLOAD_RECEIVED = "upload_received"
    VALIDATION_COMPLETED = "validation_completed"
    ANALYSIS_STARTED = "analysis_started"
    ANALYSIS_COMPLETED = "analysis_completed"
    ANALYSIS_REJECTED = "analysis_rejected"
    ANALYSIS_FAILED = "analysis_failed"


SYSTEM_ROLE_VALUES = tuple(role.value for role in StakeholderRole)
CLINIC_ROLE_VALUES = tuple(role.value for role in ClinicRole)
MEMBERSHIP_STATUS_VALUES = tuple(status.value for status in MembershipStatus)
PATIENT_SEX_VALUES = tuple(item.value for item in PatientSex)
ASSOCIATION_STATUS_VALUES = tuple(item.value for item in AssociationStatus)
HISTORY_SOURCE_VALUES = tuple(item.value for item in HistoryEntrySource)
DIABETES_TYPE_VALUES = tuple(item.value for item in DiabetesType)
CONSENT_TYPE_VALUES = tuple(item.value for item in ConsentType)
CONSENT_STATUS_VALUES = tuple(item.value for item in ConsentStatus)
SCAN_PROCESSING_STATUS_VALUES = tuple(item.value for item in ScanProcessingStatus)
SCAN_RETENTION_STATUS_VALUES = tuple(item.value for item in ScanRetentionStatus)
ARTIFACT_TYPE_VALUES = tuple(item.value for item in ArtifactType)
ANALYSIS_EVENT_TYPE_VALUES = tuple(item.value for item in AnalysisEventType)
