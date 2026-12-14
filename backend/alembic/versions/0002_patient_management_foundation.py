"""Create patient_profiles, patient_clinic_associations, patient_medical_histories, and patient_consents.

Revision ID: 0002_patient_management
Revises: 0001_foundational_auth
Create Date: 2026-12-13 22:48:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_patient_management"
down_revision: Union[str, Sequence[str], None] = "0001_foundational_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json_type() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "patient_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_ref", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        sa.Column("sex", sa.String(length=24), nullable=True),
        sa.Column("contact_phone", sa.String(length=32), nullable=True),
        sa.Column("emergency_contact_name", sa.String(length=120), nullable=True),
        sa.Column("emergency_contact_phone", sa.String(length=32), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "sex IS NULL OR sex IN ('female', 'male', 'other', 'prefer_not_to_say')",
            name=op.f("ck_patient_profiles_valid_patient_sex"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_patient_profiles_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_profiles")),
    )
    op.create_index(op.f("ix_patient_profiles_patient_ref"), "patient_profiles", ["patient_ref"], unique=True)
    op.create_index(op.f("ix_patient_profiles_user_id"), "patient_profiles", ["user_id"], unique=True)

    op.create_table(
        "patient_clinic_associations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("clinic_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("association_status", sa.String(length=24), server_default="active", nullable=False),
        sa.Column("enrolled_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "association_status IN ('active', 'inactive', 'revoked', 'transferred')",
            name=op.f("ck_patient_clinic_associations_valid_association_status"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_clinic_associations_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["enrolled_by_user_id"],
            ["users.id"],
            name=op.f("fk_patient_clinic_associations_enrolled_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient_profiles.id"],
            name=op.f("fk_patient_clinic_associations_patient_id_patient_profiles"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_clinic_associations")),
    )
    op.create_index(
        op.f("ix_patient_clinic_associations_association_status"),
        "patient_clinic_associations",
        ["association_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_patient_clinic_associations_clinic_id"),
        "patient_clinic_associations",
        ["clinic_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_patient_clinic_associations_patient_id"),
        "patient_clinic_associations",
        ["patient_id"],
        unique=False,
    )
    op.create_index(
        "uq_patient_clinic_active",
        "patient_clinic_associations",
        ["patient_id", "clinic_id"],
        unique=True,
        postgresql_where=sa.text("association_status = 'active'"),
        sqlite_where=sa.text("association_status = 'active'"),
    )

    op.create_table(
        "patient_medical_histories",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("clinic_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("entry_source", sa.String(length=32), nullable=False),
        sa.Column("diabetes_type", sa.String(length=32), nullable=True),
        sa.Column("diabetes_duration_years", sa.Float(), nullable=True),
        sa.Column("existing_diagnoses", _json_type(), nullable=False),
        sa.Column("medical_conditions", _json_type(), nullable=False),
        sa.Column("family_history", _json_type(), nullable=False),
        sa.Column("current_medications", _json_type(), nullable=False),
        sa.Column("allergies", _json_type(), nullable=False),
        sa.Column("clinical_notes", sa.Text(), nullable=True),
        sa.Column("recorded_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("verified_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "entry_source IN ('patient_reported', 'clinician_verified')",
            name=op.f("ck_patient_medical_histories_valid_history_entry_source"),
        ),
        sa.CheckConstraint(
            "diabetes_type IS NULL OR diabetes_type IN ('none', 'type_1', 'type_2', 'gestational', 'other', 'unknown')",
            name=op.f("ck_patient_medical_histories_valid_diabetes_type"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_medical_histories_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient_profiles.id"],
            name=op.f("fk_patient_medical_histories_patient_id_patient_profiles"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_user_id"],
            ["users.id"],
            name=op.f("fk_patient_medical_histories_recorded_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name=op.f("fk_patient_medical_histories_verified_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_medical_histories")),
    )
    op.create_index(
        op.f("ix_patient_medical_histories_clinic_id"),
        "patient_medical_histories",
        ["clinic_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_patient_medical_histories_entry_source"),
        "patient_medical_histories",
        ["entry_source"],
        unique=False,
    )
    op.create_index(
        op.f("ix_patient_medical_histories_patient_id"),
        "patient_medical_histories",
        ["patient_id"],
        unique=False,
    )

    op.create_table(
        "patient_consents",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("clinic_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("consent_type", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=500), nullable=False),
        sa.Column("document_version", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="granted", nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawal_reason", sa.String(length=500), nullable=True),
        sa.Column("recorded_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("withdrawn_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "consent_type IN ('ai_screening', 'clinical_data_storage', 'clinic_sharing', 'research_deidentified')",
            name=op.f("ck_patient_consents_valid_consent_type"),
        ),
        sa.CheckConstraint(
            "status IN ('granted', 'withdrawn')",
            name=op.f("ck_patient_consents_valid_consent_status"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_consents_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient_profiles.id"],
            name=op.f("fk_patient_consents_patient_id_patient_profiles"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_user_id"],
            ["users.id"],
            name=op.f("fk_patient_consents_recorded_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["withdrawn_by_user_id"],
            ["users.id"],
            name=op.f("fk_patient_consents_withdrawn_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_consents")),
    )
    op.create_index(op.f("ix_patient_consents_clinic_id"), "patient_consents", ["clinic_id"], unique=False)
    op.create_index(op.f("ix_patient_consents_consent_type"), "patient_consents", ["consent_type"], unique=False)
    op.create_index(op.f("ix_patient_consents_patient_id"), "patient_consents", ["patient_id"], unique=False)
    op.create_index(op.f("ix_patient_consents_status"), "patient_consents", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_patient_consents_status"), table_name="patient_consents")
    op.drop_index(op.f("ix_patient_consents_patient_id"), table_name="patient_consents")
    op.drop_index(op.f("ix_patient_consents_consent_type"), table_name="patient_consents")
    op.drop_index(op.f("ix_patient_consents_clinic_id"), table_name="patient_consents")
    op.drop_table("patient_consents")

    op.drop_index(op.f("ix_patient_medical_histories_patient_id"), table_name="patient_medical_histories")
    op.drop_index(op.f("ix_patient_medical_histories_entry_source"), table_name="patient_medical_histories")
    op.drop_index(op.f("ix_patient_medical_histories_clinic_id"), table_name="patient_medical_histories")
    op.drop_table("patient_medical_histories")

    op.drop_index("uq_patient_clinic_active", table_name="patient_clinic_associations")
    op.drop_index(op.f("ix_patient_clinic_associations_patient_id"), table_name="patient_clinic_associations")
    op.drop_index(op.f("ix_patient_clinic_associations_clinic_id"), table_name="patient_clinic_associations")
    op.drop_index(op.f("ix_patient_clinic_associations_association_status"), table_name="patient_clinic_associations")
    op.drop_table("patient_clinic_associations")

    op.drop_index(op.f("ix_patient_profiles_user_id"), table_name="patient_profiles")
    op.drop_index(op.f("ix_patient_profiles_patient_ref"), table_name="patient_profiles")
    op.drop_table("patient_profiles")
