# PredictRX Retina — Secure Private Image Storage Architecture

## 1. Security Principles

Retinal fundus photographs and Grad-CAM heatmaps are treated as sensitive clinical artifacts and are **never** stored:
- inside PostgreSQL `BYTEA` / Base64 BLOB columns;
- inside Next.js `public/`, FastAPI static mounts, or public S3 buckets;
- inside browser `localStorage` or `sessionStorage`.

All access to persisted scan images and Grad-CAM PNG artifacts passes exclusively through authorized FastAPI routes (`GET /api/v1/scans/{scan_id}/image` and `GET /api/v1/scans/{scan_id}/artifacts/{artifact_id}/content`) with `Cache-Control: private, no-store` response headers.

---

## 2. Storage Abstraction (`backend/app/services/storage_service.py`)

`StorageBackend` defines the provider-agnostic contract:
- `put_bytes(storage_key, data, mime_type) -> StoredObjectMetadata`
- `get_bytes(storage_key, *, expected_sha256=None) -> bytes`
- `delete_object(storage_key) -> bool`
- `exists(storage_key) -> bool`

### Development Provider: `LocalPrivateStorage`
- Configured via `STORAGE_BACKEND=local_private` and `PRIVATE_STORAGE_DIR` (defaults to `backend/storage/private`, git-ignored via `backend/storage/`).
- Enforces path traversal protection in `_resolve_safe_path()` (rejects null bytes, leading `/` or `\`, `.` and `..` segments, and resolved paths escaping `root_dir`).
- Writes atomically via a temporary file + `os.replace()` and computes `checksum_sha256` + `size_bytes`.
- Reads verify stored `file_checksum_sha256` against actual file bytes and raise `StorageError` on mismatch or corruption.
- Keys use non-guessable UTC partitioned UUIDs (`generate_random_object_key`: `<prefix>/<YYYY>/<MM>/<uuid4>.<ext>`), while user upload filenames are sanitized (`sanitize_filename`) as metadata only.

### Future Production Path: `S3PrivateStoragePlaceholder`
- Configured via `STORAGE_BACKEND=s3_private`, `S3_PRIVATE_BUCKET`, and `S3_REGION`.
- Designed as the plug-in point for private S3-compatible object storage (SSE-KMS encryption at rest, Block Public Access enabled, private VPC/IAM credentials).
- Currently raises an explicit `StorageError` rather than falling back silently or creating public URLs when `s3_private` is selected without an active adapter.

---

## 3. Configuration (`backend/.env.example` & `backend/app/core/config.py`)

| Setting | Default | Notes |
|---|---|---|
| `STORAGE_BACKEND` | `local_private` | `local_private` or `s3_private` |
| `PRIVATE_STORAGE_DIR` | `backend/storage/private` | Validated path outside public frontend directories |
| `S3_PRIVATE_BUCKET` | `None` | Reserved for private S3 bucket name |
| `S3_REGION` | `None` | Reserved for cloud region |

---

## 4. Migration Path to S3-Compatible Private Object Storage

1. Implement `S3PrivateStorage(StorageBackend)` using `boto3` (with `ServerSideEncryption="aws:kms"`, private ACL, and no public bucket policies).
2. Migrate existing objects stored under `local_private` keys (`scans/<patient_id>/<YYYY>/<MM>/<uuid>.<ext>` and `artifacts/<scan_id>/<YYYY>/<MM>/<uuid>.png`) to the private bucket keeping identical `storage_key` and `checksum_sha256` values.
3. Update `storage_provider` in existing `retinal_scans` and `analysis_artifacts` rows (or run dual-provider lookup on `row.storage_provider`) and switch `STORAGE_BACKEND=s3_private`.
4. Keep browser downloads routed through authorized FastAPI endpoints (or short-lived user-verified pre-signed URLs bound to strict clinic/patient RBAC checks).
