"""Private binary object storage abstraction for retinal scans and Grad-CAM artifacts."""

from __future__ import annotations

from abc import ABC, abstractmethod
import base64
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import logging
import os
from pathlib import Path, PurePosixPath
import re
from typing import Optional
import uuid

from backend.app.core.config import Settings

logger = logging.getLogger(__name__)


class StorageError(RuntimeError):
    """Raised when reading, writing, or validating private object storage fails."""


class StorageObjectNotFoundError(StorageError):
    """Raised when a referenced private object key does not exist."""


@dataclass(frozen=True)
class StoredObjectMetadata:
    """Checksum and size metadata returned after verified private storage."""

    provider: str
    storage_key: str
    checksum_sha256: str
    size_bytes: int
    mime_type: str


_EXT_BY_MIME = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/bmp": "bmp",
    "image/tiff": "tiff",
    "image/webp": "webp",
}


def sanitize_filename(raw_name: Optional[str]) -> str:
    """Strip paths and unsafe characters from user-supplied upload filenames."""
    base = Path(raw_name or "retinal_scan.png").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    if not cleaned:
        cleaned = "retinal_scan.png"
    return cleaned[:200]


def generate_random_object_key(prefix: str, mime_type: str) -> str:
    """Generate a non-guessable UUID object key partitioned by UTC date."""
    now = datetime.now(timezone.utc)
    ext = _EXT_BY_MIME.get((mime_type or "").lower(), "bin")
    clean_prefix = prefix.strip("/") or "objects"
    return f"{clean_prefix}/{now:%Y/%m}/{uuid.uuid4().hex}.{ext}"


def decode_png_data_url(data_url: str) -> bytes:
    """Decode `data:image/png;base64,...` strings into raw PNG bytes safely."""
    prefix = "data:image/png;base64,"
    if not data_url or not data_url.startswith(prefix):
        raise StorageError("Unexpected Grad-CAM encoding; expected PNG base64 Data URL.")
    try:
        return base64.b64decode(data_url[len(prefix):], validate=True)
    except Exception as exc:
        raise StorageError("Failed to decode Grad-CAM PNG payload.") from exc


def encode_image_data_url(raw_bytes: bytes, mime_type: str = "image/png") -> str:
    """Encode stored bytes back into a standard Data URL if needed for compatibility."""
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


class StorageBackend(ABC):
    """Provider-independent interface keeping scans & artifacts strictly private."""

    provider_name: str

    @abstractmethod
    def put_bytes(self, storage_key: str, data: bytes, mime_type: str) -> StoredObjectMetadata:
        """Persist bytes cleanly under a randomized key and verify checksum."""

    @abstractmethod
    def get_bytes(self, storage_key: str, *, expected_sha256: Optional[str] = None) -> bytes:
        """Read bytes for authorized playback and verify optional checksum."""

    @abstractmethod
    def delete_object(self, storage_key: str) -> bool:
        """Remove an object key cleanly (used during orphan rollback)."""

    @abstractmethod
    def exists(self, storage_key: str) -> bool:
        """Return whether an object exists at the specified key."""


class LocalPrivateStorage(StorageBackend):
    """
    Development filesystem storage strictly outside public frontend/static paths.

    Guards all object keys against path traversal (`..`, absolute paths, escapes).
    """

    provider_name = "local_private"

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir.resolve()
        try:
            self.root_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            # Never crash API startup if a configured persistent mount (e.g., /data)
            # is not yet attached or writable by a non-root container user;
            # GET /api/v1/health and put_bytes() will surface the storage error safely.
            logger.warning(
                "Private storage directory is not currently creatable/writable; deferring creation until write."
            )

    def _resolve_safe_path(self, storage_key: str) -> Path:
        if not storage_key or "\x00" in storage_key or storage_key.startswith(("/", "\\")):
            raise StorageError("Invalid object storage key.")
        posix = PurePosixPath(storage_key.replace("\\", "/"))
        if any(part in ("", ".", "..") for part in posix.parts):
            raise StorageError("Path traversal detected in storage key.")
        candidate = (self.root_dir / Path(*posix.parts)).resolve()
        if candidate != self.root_dir and self.root_dir not in candidate.parents:
            raise StorageError("Resolved storage path escaped private storage root.")
        return candidate

    def put_bytes(self, storage_key: str, data: bytes, mime_type: str) -> StoredObjectMetadata:
        if not data:
            raise StorageError("Cannot store empty binary payload.")
        target = self._resolve_safe_path(storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)

        checksum = hashlib.sha256(data).hexdigest()
        tmp_path = target.with_name(f".tmp_{uuid.uuid4().hex}")
        try:
            with open(tmp_path, "wb") as handle:
                handle.write(data)
            os.replace(tmp_path, target)
        except Exception as exc:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass
            raise StorageError(f"Failed writing private object '{storage_key}'.") from exc

        return StoredObjectMetadata(
            provider=self.provider_name,
            storage_key=storage_key,
            checksum_sha256=checksum,
            size_bytes=len(data),
            mime_type=mime_type,
        )

    def get_bytes(self, storage_key: str, *, expected_sha256: Optional[str] = None) -> bytes:
        target = self._resolve_safe_path(storage_key)
        if not target.is_file():
            raise StorageObjectNotFoundError(f"Private object '{storage_key}' not found.")
        try:
            data = target.read_bytes()
        except OSError as exc:
            raise StorageError(f"Failed reading private object '{storage_key}'.") from exc

        if expected_sha256:
            actual = hashlib.sha256(data).hexdigest()
            if actual != expected_sha256:
                raise StorageError("Checksum mismatch while reading stored retinal image.")
        return data

    def delete_object(self, storage_key: str) -> bool:
        try:
            target = self._resolve_safe_path(storage_key)
        except StorageError:
            return False
        if target.is_file():
            try:
                target.unlink()
                return True
            except OSError:
                return False
        return False

    def exists(self, storage_key: str) -> bool:
        try:
            return self._resolve_safe_path(storage_key).is_file()
        except StorageError:
            return False


class S3PrivateStoragePlaceholder(StorageBackend):
    """Future private S3-compatible object storage adapter placeholder (never public ACL)."""

    provider_name = "s3_private"

    def __init__(self, bucket: Optional[str], region: Optional[str]) -> None:
        self.bucket = bucket
        self.region = region

    def put_bytes(self, storage_key: str, data: bytes, mime_type: str) -> StoredObjectMetadata:
        raise StorageError("S3 private storage adapter is not configured in local environment.")

    def get_bytes(self, storage_key: str, *, expected_sha256: Optional[str] = None) -> bytes:
        raise StorageError("S3 private storage adapter is not configured in local environment.")

    def delete_object(self, storage_key: str) -> bool:
        return False

    def exists(self, storage_key: str) -> bool:
        return False


def build_storage_service(settings: Settings) -> StorageBackend:
    """Instantiate configured private object storage backend."""
    if settings.storage_backend == "s3_private":
        return S3PrivateStoragePlaceholder(
            bucket=settings.s3_private_bucket,
            region=settings.s3_region,
        )
    return LocalPrivateStorage(root_dir=settings.private_storage_dir)


@dataclass(frozen=True)
class StorageReadinessStatus:
    """Sanitized storage readiness & durability report (never exposes absolute paths)."""

    backend: str
    ready: bool
    durable: bool
    status: str
    message: str


def _is_public_static_path(path: Path) -> bool:
    posix = path.as_posix().lower()
    return any(
        marker in posix
        for marker in ("/frontend/public", "/.next/", "/static/", "/public/")
    )


def _extract_persistent_mount_root(path: Path) -> Optional[Path]:
    """Return the `/data` mount root if `path` resides under `/data`, else None."""
    posix = path.as_posix()
    if posix == "/data" or posix.startswith("/data/"):
        return Path("/data")
    if ":/data/" in posix or posix.endswith(":/data"):
        idx = posix.lower().index(":/data")
        drive_prefix = posix[: idx + 2]
        return Path(f"{drive_prefix}data")
    return None


def is_persistent_mount_active(mount_root: Path) -> bool:
    """
    Verify that `mount_root` exists as an actual mounted filesystem, not merely an ordinary directory.

    On POSIX containers (Hugging Face Spaces), `/data` is only durable when attached as a mount point
    (`os.path.ismount(mount_root)` or `st_dev` differs from `/`).
    """
    if not mount_root.exists() or not mount_root.is_dir():
        return False
    if os.path.ismount(mount_root):
        return True
    try:
        parent = mount_root.parent
        if parent.exists():
            return mount_root.stat().st_dev != parent.stat().st_dev
    except OSError:
        return False
    return False


def _probe_directory_writable(directory: Path) -> bool:
    """Safely verify directory creation and write/unlink permissions without touching patient files."""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / f".write_probe_{uuid.uuid4().hex}"
        with open(probe, "wb") as handle:
            handle.write(b"ok")
        probe.unlink()
        return True
    except OSError:
        return False


def verify_storage_readiness(
    settings: Settings,
    *,
    require_persistent_mount: bool = False,
) -> StorageReadinessStatus:
    """
    Evaluate storage backend readiness and durability without leaking internal paths or secrets.
    """
    if settings.storage_backend == "s3_private":
        return StorageReadinessStatus(
            backend="s3_private",
            ready=False,
            durable=False,
            status="unsupported_s3_placeholder",
            message="S3 private storage adapter is not implemented; S3PrivateStoragePlaceholder cannot be used in production.",
        )

    target_dir = settings.private_storage_dir
    if _is_public_static_path(target_dir):
        return StorageReadinessStatus(
            backend="local_private",
            ready=False,
            durable=False,
            status="unsafe_public_path",
            message="PRIVATE_STORAGE_DIR must not reside inside a public or static web directory.",
        )

    mount_root = _extract_persistent_mount_root(target_dir)
    if require_persistent_mount:
        if mount_root is None:
            return StorageReadinessStatus(
                backend="local_private",
                ready=False,
                durable=False,
                status="invalid_production_path",
                message="Production PRIVATE_STORAGE_DIR must be located under persistent mount /data (e.g., /data/predictrx/private).",
            )
        if not is_persistent_mount_active(mount_root):
            return StorageReadinessStatus(
                backend="local_private",
                ready=False,
                durable=False,
                status="missing_persistent_mount",
                message="Persistent mount /data is not attached or not mounted; refusing ephemeral container storage in production.",
            )
        if not _probe_directory_writable(target_dir):
            return StorageReadinessStatus(
                backend="local_private",
                ready=False,
                durable=False,
                status="not_writable",
                message="Configured persistent storage directory is not writable by the runtime user.",
            )
        return StorageReadinessStatus(
            backend="local_private",
            ready=True,
            durable=True,
            status="ready_persistent",
            message="Persistent private storage mount /data verified and writable.",
        )

    # Local development / test / staging ephemeral path
    if not _probe_directory_writable(target_dir):
        return StorageReadinessStatus(
            backend="local_private",
            ready=False,
            durable=False,
            status="not_writable",
            message="Configured local private storage directory is not writable.",
        )
    is_mounted = mount_root is not None and is_persistent_mount_active(mount_root)
    return StorageReadinessStatus(
        backend="local_private",
        ready=True,
        durable=is_mounted,
        status="ready_persistent" if is_mounted else "ready_ephemeral",
        message="Local private storage verified writable.",
    )
