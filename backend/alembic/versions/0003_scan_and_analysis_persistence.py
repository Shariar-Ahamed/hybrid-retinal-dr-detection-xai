"""Create retinal_scans, ai_analyses, analysis_artifacts, and analysis_events tables.

Revision ID: 0003_scan_analysis_persistence
Revises: 0002_patient_management
Create Date: 2026-12-14 00:25:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_scan_analysis_persistence"
down_revision: Union[str, Sequence[str], None] = "0002_patient_management"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json_type() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "retinal_scans",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("scan_ref", sa.String(length=32), nullable=False),
        sa.Column("patient_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("clinic_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("uploaded_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_provider", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("file_checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("image_width", sa.Integer(), nullable=True),
        sa.Column("image_height", sa.Integer(), nullable=True),
        sa.Column("eye_side", sa.String(length=32), nullable=True),
        sa.Column("processing_status", sa.String(length=32), server_default="uploaded", nullable=False),
        sa.Column("retention_status", sa.String(length=32), server_default="active", nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("ai_screening_consent_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("clinical_storage_consent_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("ai_screening_consent_version", sa.String(length=64), nullable=True),
        sa.Column("clinical_storage_consent_version", sa.String(length=64), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "processing_status IN ('uploaded', 'validated', 'rejected', 'processing', 'completed', 'partial', 'failed')",
            name=op.f("ck_retinal_scans_valid_scan_processing_status"),
        ),
        sa.CheckConstraint(
            "retention_status IN ('active', 'archived', 'pending_deletion', 'deleted')",
            name=op.f("ck_retinal_scans_valid_scan_retention_status"),
        ),
        sa.ForeignKeyConstraint(
            ["ai_screening_consent_id"],
            ["patient_consents.id"],
            name=op.f("fk_retinal_scans_ai_screening_consent_id_patient_consents"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_retinal_scans_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["clinical_storage_consent_id"],
            ["patient_consents.id"],
            name=op.f("fk_retinal_scans_clinical_storage_consent_id_patient_consents"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient_profiles.id"],
            name=op.f("fk_retinal_scans_patient_id_patient_profiles"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"],
            ["users.id"],
            name=op.f("fk_retinal_scans_uploaded_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_retinal_scans")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_retinal_scans_storage_key")),
    )
    op.create_index(op.f("ix_retinal_scans_clinic_id"), "retinal_scans", ["clinic_id"], unique=False)
    op.create_index(op.f("ix_retinal_scans_file_checksum_sha256"), "retinal_scans", ["file_checksum_sha256"], unique=False)
    op.create_index(op.f("ix_retinal_scans_patient_id"), "retinal_scans", ["patient_id"], unique=False)
    op.create_index(op.f("ix_retinal_scans_processing_status"), "retinal_scans", ["processing_status"], unique=False)
    op.create_index(op.f("ix_retinal_scans_scan_ref"), "retinal_scans", ["scan_ref"], unique=True)
    op.create_index(op.f("ix_retinal_scans_uploaded_at"), "retinal_scans", ["uploaded_at"], unique=False)
    op.create_index(op.f("ix_retinal_scans_uploaded_by_user_id"), "retinal_scans", ["uploaded_by_user_id"], unique=False)
    op.create_index(
        "uq_retinal_scans_patient_idempotency",
        "retinal_scans",
        ["patient_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
        sqlite_where=sa.text("idempotency_key IS NOT NULL"),
    )

    op.create_table(
        "ai_analyses",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("analysis_ref", sa.String(length=32), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column("retinal_scan_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("model_variant", sa.String(length=64), nullable=False),
        sa.Column("model_version", sa.String(length=128), nullable=False),
        sa.Column("predicted_grade", sa.Integer(), nullable=True),
        sa.Column("predicted_label", sa.String(length=64), nullable=True),
        sa.Column("class_probabilities", _json_type(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("confidence_percentage", sa.Float(), nullable=True),
        sa.Column("analysis_status", sa.String(length=32), nullable=False),
        sa.Column("validation_is_valid", sa.Boolean(), nullable=False),
        sa.Column("validation_category", sa.String(length=32), nullable=False),
        sa.Column("validation_summary", _json_type(), nullable=False),
        sa.Column("explainability_status", sa.String(length=32), nullable=False),
        sa.Column("visual_rag_status", sa.String(length=32), nullable=False),
        sa.Column("clinical_rag_status", sa.String(length=32), nullable=False),
        sa.Column("warnings", _json_type(), nullable=False),
        sa.Column("limitations", _json_type(), nullable=False),
        sa.Column("processing_duration_ms", sa.Float(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "analysis_status IN ('completed', 'partial', 'failed', 'rejected')",
            name=op.f("ck_ai_analyses_valid_ai_analysis_status"),
        ),
        sa.CheckConstraint(
            "predicted_grade IS NULL OR (predicted_grade >= 0 AND predicted_grade <= 4)",
            name=op.f("ck_ai_analyses_valid_predicted_grade_range"),
        ),
        sa.ForeignKeyConstraint(
            ["retinal_scan_id"],
            ["retinal_scans.id"],
            name=op.f("fk_ai_analyses_retinal_scan_id_retinal_scans"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_analyses")),
    )
    op.create_index(op.f("ix_ai_analyses_analysis_ref"), "ai_analyses", ["analysis_ref"], unique=True)
    op.create_index(op.f("ix_ai_analyses_analysis_status"), "ai_analyses", ["analysis_status"], unique=False)
    op.create_index(op.f("ix_ai_analyses_created_at"), "ai_analyses", ["created_at"], unique=False)
    op.create_index(op.f("ix_ai_analyses_predicted_grade"), "ai_analyses", ["predicted_grade"], unique=False)
    op.create_index(op.f("ix_ai_analyses_request_id"), "ai_analyses", ["request_id"], unique=True)
    op.create_index(op.f("ix_ai_analyses_retinal_scan_id"), "ai_analyses", ["retinal_scan_id"], unique=False)

    op.create_table(
        "analysis_artifacts",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("ai_analysis_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("artifact_type", sa.String(length=48), nullable=False),
        sa.Column("storage_provider", sa.String(length=32), nullable=True),
        sa.Column("storage_key", sa.String(length=255), nullable=True),
        sa.Column("mime_type", sa.String(length=64), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=True),
        sa.Column("metadata", _json_type(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "artifact_type IN ('original_image', 'gradcam_heatmap', 'gradcam_overlay', 'visual_rag_metadata', 'clinical_rag_metadata')",
            name=op.f("ck_analysis_artifacts_valid_artifact_type"),
        ),
        sa.ForeignKeyConstraint(
            ["ai_analysis_id"],
            ["ai_analyses.id"],
            name=op.f("fk_analysis_artifacts_ai_analysis_id_ai_analyses"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis_artifacts")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_analysis_artifacts_storage_key")),
    )
    op.create_index(op.f("ix_analysis_artifacts_ai_analysis_id"), "analysis_artifacts", ["ai_analysis_id"], unique=False)
    op.create_index(op.f("ix_analysis_artifacts_artifact_type"), "analysis_artifacts", ["artifact_type"], unique=False)

    op.create_table(
        "analysis_events",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("retinal_scan_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("ai_analysis_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("detail", sa.String(length=500), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "event_type IN ('upload_received', 'validation_completed', 'analysis_started', 'analysis_completed', 'analysis_rejected', 'analysis_failed')",
            name=op.f("ck_analysis_events_valid_analysis_event_type"),
        ),
        sa.ForeignKeyConstraint(
            ["ai_analysis_id"],
            ["ai_analyses.id"],
            name=op.f("fk_analysis_events_ai_analysis_id_ai_analyses"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["retinal_scan_id"],
            ["retinal_scans.id"],
            name=op.f("fk_analysis_events_retinal_scan_id_retinal_scans"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis_events")),
    )
    op.create_index(op.f("ix_analysis_events_ai_analysis_id"), "analysis_events", ["ai_analysis_id"], unique=False)
    op.create_index(op.f("ix_analysis_events_event_type"), "analysis_events", ["event_type"], unique=False)
    op.create_index(op.f("ix_analysis_events_occurred_at"), "analysis_events", ["occurred_at"], unique=False)
    op.create_index(op.f("ix_analysis_events_retinal_scan_id"), "analysis_events", ["retinal_scan_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_analysis_events_retinal_scan_id"), table_name="analysis_events")
    op.drop_index(op.f("ix_analysis_events_occurred_at"), table_name="analysis_events")
    op.drop_index(op.f("ix_analysis_events_event_type"), table_name="analysis_events")
    op.drop_index(op.f("ix_analysis_events_ai_analysis_id"), table_name="analysis_events")
    op.drop_table("analysis_events")

    op.drop_index(op.f("ix_analysis_artifacts_artifact_type"), table_name="analysis_artifacts")
    op.drop_index(op.f("ix_analysis_artifacts_ai_analysis_id"), table_name="analysis_artifacts")
    op.drop_table("analysis_artifacts")

    op.drop_index(op.f("ix_ai_analyses_retinal_scan_id"), table_name="ai_analyses")
    op.drop_index(op.f("ix_ai_analyses_request_id"), table_name="ai_analyses")
    op.drop_index(op.f("ix_ai_analyses_predicted_grade"), table_name="ai_analyses")
    op.drop_index(op.f("ix_ai_analyses_created_at"), table_name="ai_analyses")
    op.drop_index(op.f("ix_ai_analyses_analysis_status"), table_name="ai_analyses")
    op.drop_index(op.f("ix_ai_analyses_analysis_ref"), table_name="ai_analyses")
    op.drop_table("ai_analyses")

    op.drop_index("uq_retinal_scans_patient_idempotency", table_name="retinal_scans")
    op.drop_index(op.f("ix_retinal_scans_uploaded_by_user_id"), table_name="retinal_scans")
    op.drop_index(op.f("ix_retinal_scans_uploaded_at"), table_name="retinal_scans")
    op.drop_index(op.f("ix_retinal_scans_scan_ref"), table_name="retinal_scans")
    op.drop_index(op.f("ix_retinal_scans_processing_status"), table_name="retinal_scans")
    op.drop_index(op.f("ix_retinal_scans_patient_id"), table_name="retinal_scans")
    op.drop_index(op.f("ix_retinal_scans_file_checksum_sha256"), table_name="retinal_scans")
    op.drop_index(op.f("ix_retinal_scans_clinic_id"), table_name="retinal_scans")
    op.drop_table("retinal_scans")
