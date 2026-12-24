# PredictRX Retina — Production Database Migration Procedure (Railway PostgreSQL)

## 1. Safety Principles

- **Never run `alembic upgrade head` blindly inside container `CMD` on every restart.**
  Concurrent container restarts or rolling deployments can race on `alembic_version` locks, and failed migrations should block deployment before traffic reaches the API.
- **Never run `alembic downgrade` or destructive schema drops against production data.**
- **Always take an automated or manual Railway PostgreSQL snapshot/backup** before running schema migrations.

---

## 2. Explicit Pre-Deployment Migration Command

From the repository root, an authorized operator runs migrations explicitly against the Railway PostgreSQL **Public TCP Proxy URL** before updating/restarting the Hugging Face Space container:

### PowerShell (Windows)
```powershell
$env:DATABASE_URL="postgresql+psycopg://<username>:<password>@<public-railway-host>:<port>/railway"
$env:DB_SSLMODE="require"
python -m alembic -c backend/alembic.ini current
python -m alembic -c backend/alembic.ini upgrade head
python -m alembic -c backend/alembic.ini current
```

### Bash (Linux / macOS)
```bash
export DATABASE_URL="postgresql+psycopg://<username>:<password>@<public-railway-host>:<port>/railway"
export DB_SSLMODE="require"
python -m alembic -c backend/alembic.ini current
python -m alembic -c backend/alembic.ini upgrade head
python -m alembic -c backend/alembic.ini current
```

Expected head revision: **`0003_scan_analysis_persistence`** (covering `0001_foundational_auth` → `0002_patient_management` → `0003_scan_analysis_persistence`).

---

## 3. Verification & Failure Handling

1. Confirm `alembic current` prints `0003_scan_analysis_persistence (head)`.
2. Confirm `GET /api/v1/health` reports `database.configured = true`, `database.connected = true`, `database.status = "connected"`.
3. If `alembic upgrade head` exits non-zero, **halt the Hugging Face Space deployment**, inspect the error without modifying `alembic_version` manually, and restore from snapshot if needed.
