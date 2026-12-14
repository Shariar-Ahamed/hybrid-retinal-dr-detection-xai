# PredictRX Retina — Foundational Database Architecture

## 1. Phase 1 Audit Summary (Pre-Implementation State)

Before Prompt 11:
- **Backend Database:** No relational database, ORM models, connection manager, or Alembic migrations existed. Clinical RAG and Visual RAG store local FAISS/NumPy/JSON indexes under `backend/data/`.
- **Authentication:** No `/api/v1/auth` routes or user accounts existed. Frontend `/login` and `/register` pages were UI-only forms simulating navigation via timers.
- **Blueprint Scope (`PredictRX Retina.pdf`):** Full product requires six stakeholder roles (`Super Admin`, `Clinic Admin`, `Ophthalmologist`, `Technician`, `Researcher`, `Patient`), multi-clinic isolation, longitudinal patient/scan persistence, doctor review, and centralized audit logging.

Prompt 11 implements **only the foundational database schema, migrations, authentication, session persistence, and role/clinic authorization primitives**. Clinical patient, scan, review, and PDF tables belong to a subsequent phase.

---

## 2. Database Technology Stack

- **Primary Relational Target:** PostgreSQL
- **ORM:** SQLAlchemy 2.x (`2.1.10`) with declarative mapped columns and naming conventions (`NAMING_CONVENTION` in `backend/app/db/base.py`)
- **PostgreSQL Driver:** `psycopg[binary]` (`3.3.10`, selected automatically for `postgresql://` and `postgres://` URLs via `normalize_database_url()`)
- **Migrations:** Alembic (`1.20.1`, configured in `backend/alembic.ini` and `backend/alembic/env.py`)
- **Portable Column Types:** `Uuid(as_uuid=True)`, `DateTime(timezone=True)`, and `JSONBCompat` (`JSONB` on PostgreSQL, `JSON` variant on isolated SQLite test databases)

---

## 3. Database Configuration & Session Management

Configured in `backend/app/core/config.py`, `backend/app/core/database.py`, `backend/app/db/session.py`, and documented in `backend/.env.example`:

- `DATABASE_URL` (`SecretStr`, excluded from config serialization)
- `DB_POOL_SIZE` (default `5`)
- `DB_MAX_OVERFLOW` (default `10`)
- `DB_POOL_TIMEOUT_SECONDS` (default `30`)
- `DB_POOL_RECYCLE_SECONDS` (default `1800`)
- `DB_CONNECT_TIMEOUT_SECONDS` (default `10`)
- `DB_ECHO` (default `false`)
- `DB_AUTO_INIT_ON_STARTUP` (default `false` — never calls `Base.metadata.drop_all()` or recreates schema on startup)

Credential safety:
- `sanitize_database_url()` masks URL passwords (`user:***@host:port/db`) before logging.
- Unconfigured `DATABASE_URL` raises `DatabaseNotConfiguredError`, mapped to HTTP `503` (`database_unavailable`) without crashing `/api/v1/health` or AI endpoints.
- SQLAlchemy errors on auth endpoints are caught globally and returned as sanitized HTTP `503` (`database_error`) without exposing DB credentials or connection strings.

---

## 4. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ clinic_memberships : "has"
    clinics ||--o{ clinic_memberships : "grants access to"
    users ||--o{ refresh_tokens : "owns"
    refresh_tokens ||--o| refresh_tokens : "replaced_by"
    users ||--o{ audit_logs : "actors (nullable)"

    users {
        uuid id PK
        varchar full_name
        varchar email UK
        varchar password_hash
        varchar phone
        varchar system_role
        boolean is_active
        boolean is_verified
        timestamptz created_at
        timestamptz updated_at
        timestamptz last_login_at
    }

    clinics {
        uuid id PK
        varchar name
        varchar slug UK
        text address
        varchar contact_email
        varchar contact_phone
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    clinic_memberships {
        uuid id PK
        uuid user_id FK
        uuid clinic_id FK
        varchar role
        varchar membership_status
        timestamptz created_at
        timestamptz updated_at
    }

    refresh_tokens {
        uuid id PK
        uuid user_id FK
        uuid family_id
        varchar token_hash UK
        uuid replaced_by_id FK
        boolean remember_me
        timestamptz expires_at
        timestamptz revoked_at
        varchar revocation_reason
        timestamptz created_at
        timestamptz last_used_at
    }

    audit_logs {
        uuid id PK
        uuid user_id FK
        varchar event_type
        varchar resource_type
        varchar resource_id
        jsonb metadata
        timestamptz created_at
    }
```

---

## 5. Table Descriptions, Constraints & Retention Rules

1. **`users` (`backend/app/models/user.py`)**
   - Unique normalized lowercase email (`ix_users_email`).
   - Stores Argon2id `password_hash` (`$argon2id$...`), never plaintext passwords.
   - `system_role` is nullable and constrained by check constraint `valid_system_role` (`super_admin`, `clinic_admin`, `ophthalmologist`, `technician`, `researcher`, `patient`).
2. **`clinics` (`backend/app/models/clinic.py`)**
   - Multi-tenant clinic entity with unique URL-safe `slug` (`ix_clinics_slug`) and `is_active` toggle.
3. **`clinic_memberships` (`backend/app/models/clinic_membership.py`)**
   - Supports users holding clinic-scoped access across multiple clinics without assuming all users belong to a clinic.
   - `UniqueConstraint("user_id", "clinic_id", name="uq_clinic_memberships_user_clinic")`.
   - `CheckConstraint` enforces valid `role` (`clinic_admin`, `ophthalmologist`, `technician`, `researcher`, `patient` — `super_admin` is global, never clinic-scoped) and `membership_status` (`active`, `invited`, `suspended`, `revoked`).
   - Foreign keys use `ondelete="RESTRICT"` on both `user_id` and `clinic_id` so organizations or users with membership history cannot be accidentally cascade-deleted.
4. **`refresh_tokens` (`backend/app/models/refresh_token.py`)**
   - Stores SHA-256 `token_hash` (unique index), `family_id` (indexed for rotation reuse detection), `replaced_by_id` (`ondelete="SET NULL"`), `revoked_at`, `revocation_reason`, and `expires_at`.
   - Foreign key `user_id` uses `ondelete="CASCADE"` solely for ephemeral auth session tokens.
5. **`audit_logs` (`backend/app/models/audit_log.py`)**
   - Records security events (`auth.register.success`, `auth.login.success`, `auth.login.failed`, `auth.login.rejected_disabled`, `auth.refresh.rotated`, `auth.refresh.reuse_detected`, `auth.logout`, `admin.super_admin.provisioned`).
   - Foreign key `user_id` is nullable with `ondelete="SET NULL"` so security trails remain intact even if a user reference were removed.
   - `sanitize_audit_metadata()` strips keys matching `password`, `token`, `secret`, `cookie`, `authorization`, `hash`, `base64`, `image_bytes`.

---

## 6. Alembic Migrations

Initial revision: `backend/alembic/versions/0001_foundational_auth_schema.py` (`0001_foundational_auth`).

Run against a configured `DATABASE_URL` from the repository root:

```powershell
# Apply latest migrations
python -m alembic -c backend/alembic.ini upgrade head

# Roll back one revision (only on test/dev databases)
python -m alembic -c backend/alembic.ini downgrade -1

# Inspect current revision
python -m alembic -c backend/alembic.ini current
```

> [!WARNING]
> **PostgreSQL Verification Status on Local Host:** No running PostgreSQL binary or service was available on port `5432`/`5433` on this Windows host (`D:\PostgreSQL\18\bin` absent, `psql`/`pg_isready` unavailable). Full `upgrade head -> downgrade base -> upgrade head` and ORM constraint tests ran against isolated temporary SQLite databases. Live PostgreSQL server verification must be executed via `TEST_DATABASE_URL="postgresql+psycopg://..."` in an environment with PostgreSQL running.
