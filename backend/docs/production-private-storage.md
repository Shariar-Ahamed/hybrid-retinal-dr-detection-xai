# PredictRX Retina — Production Private Retinal Image & Artifact Storage

## 1. Current Storage Architecture (`backend/app/services/storage_service.py`)

`backend/app/services/storage_service.py` provides:
- **`LocalPrivateStorage` (`STORAGE_BACKEND=local_private`):** Atomic writes (`os.replace`), path-traversal guards, non-guessable UUID object keys, SHA-256 checksum verification, and orphan cleanup on DB failures.
- **`S3PrivateStoragePlaceholder` (`STORAGE_BACKEND=s3_private`):** Explicit placeholder raising `StorageError`. It does **not** upload to S3 and **cannot be used for production** until a real `boto3` adapter is implemented.
- **`verify_storage_readiness()` & `is_persistent_mount_active()`:** Shared readiness/mount verification used by both `GET /api/v1/health` and `backend/scripts/preflight_production.py`.

---

## 2. Why Standard Container Storage Is Unsafe in Production

On standard Hugging Face Docker Spaces (`shariar-ahamed/retinarag-api`), `/home/user/app/backend/storage/private` is **ephemeral**:
- Space rebuilds, restarts, or sleep/wake cycles wipe container-local files.
- Simply creating a `/data` directory inside a container does **not** make it persistent.
- Therefore, when `ENVIRONMENT=production`, `verify_storage_readiness()` and `preflight_production.py` enforce:
  1. `PRIVATE_STORAGE_DIR` must reside under `/data` (e.g., `/data/predictrx/private`) and never inside `frontend/public`, `.next`, or static mounts.
  2. `/data` must be an **actual mounted filesystem** (`os.path.ismount("/data")` or differing `st_dev` from `/`).
  3. `/data/predictrx/private` must be writable by the non-root runtime user (`UID 1000`).

If persistent storage is unavailable in production:
- `GET /api/v1/health` reports `status="degraded"`, `storage.ready=false`, `storage.durable=false` (without exposing internal paths).
- `preflight_production.py` outputs `[BLOCKED]` / `[FAIL]` and exits with code `1` (`--allow-ephemeral-storage` is **rejected** when `ENVIRONMENT=production`).

---

## 3. How to Attach & Configure Hugging Face Persistent Storage

1. Open the Hugging Face Space (`https://huggingface.co/spaces/shariar-ahamed/retinarag-api`) → **Settings** → **Persistent Storage**.
2. Select a Persistent Storage tier (e.g. Small 20GB) so Hugging Face mounts a durable volume at **`/data`**.
3. In **Settings → Variables and secrets**, set:
   - `STORAGE_BACKEND=local_private`
   - `PRIVATE_STORAGE_DIR=/data/predictrx/private`
4. Restart/rebuild the Space.

### Verifying the `/data` Mount
- Check `GET https://shariar-ahamed-retinarag-api.hf.space/api/v1/health`:
  - `storage.backend == "local_private"`
  - `storage.ready == true`
  - `storage.durable == true`
  - `storage.status == "ready_persistent"`
- Or run preflight in an environment with the `/data` mount attached:
  ```bash
  python backend/scripts/preflight_production.py
  ```

---

## 4. Why `S3PrivateStoragePlaceholder` Cannot Be Used Yet

- `S3PrivateStoragePlaceholder` raises `StorageError("S3 private storage adapter is not configured in local environment.")` on `put_bytes`/`get_bytes`.
- Real S3-compatible object storage (AWS S3 / Cloudflare R2 / Backblaze B2 via `boto3` with Block Public Access + SSE-S3/KMS) is **NOT IMPLEMENTED** in this phase.

---

## 5. Safely Deferring Persistent Patient Scan Uploads

Until Hugging Face Persistent Storage (`/data`) is attached or a real S3 adapter is implemented:
1. Do **not** upload real patient fundus images to production.
2. Keep `POST /api/v1/analysis` restricted to stateless verification (`persist_scan=false`) or staging tests (`ENVIRONMENT=staging` with `--allow-ephemeral-storage`).
3. Do not store image binaries in PostgreSQL `BYTEA` or Base64 columns as a workaround.
