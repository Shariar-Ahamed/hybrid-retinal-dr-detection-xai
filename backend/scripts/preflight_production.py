"""Non-destructive production deployment preflight validator (never prints secrets)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import sys
from typing import List
from urllib.parse import urlsplit

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings, sanitize_database_url  # noqa: E402
from backend.app.core.database import normalize_database_url  # noqa: E402
from backend.app.services.storage_service import verify_storage_readiness  # noqa: E402


@dataclass
class PreflightReport:
    """Structured non-secret preflight check output with PASS / FAIL / BLOCKED lists."""

    passed: bool
    checks: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    blocked: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


def run_production_preflight(
    settings: Settings,
    *,
    allow_ephemeral_storage: bool = False,
) -> PreflightReport:
    """
    Validate production environment variables, Railway DB driver + SSL, auth/CORS,
    persistent storage mount, and model checkpoints without printing secrets.
    """
    errors: List[str] = []
    blocked: List[str] = []
    warnings: List[str] = []
    checks: List[str] = []

    # 1. Environment & Device
    if settings.environment != "production":
        if allow_ephemeral_storage and settings.environment in {"staging", "test"}:
            warnings.append(
                f"Running preflight in '{settings.environment}' mode with ephemeral storage explicitly acknowledged."
            )
        else:
            errors.append(
                f"ENVIRONMENT must be 'production' for production deployment (got '{settings.environment}')."
            )
    else:
        checks.append("ENVIRONMENT=production verified.")
        if allow_ephemeral_storage:
            errors.append(
                "--allow-ephemeral-storage is forbidden when ENVIRONMENT=production; durable persistent storage is mandatory."
            )

    if settings.device != "cpu":
        warnings.append(
            f"DEVICE is '{settings.device}'; Hugging Face Spaces / ZeroGPU deployments should use DEVICE=cpu."
        )
    else:
        checks.append("DEVICE=cpu verified.")

    # 2. Database URL, PostgreSQL driver & SSL
    raw_db_url = settings.get_database_url()
    if not raw_db_url:
        errors.append("DATABASE_URL is missing. Configure the Railway Public TCP Proxy PostgreSQL URL.")
    else:
        normalized_url = normalize_database_url(raw_db_url)
        parsed = urlsplit(normalized_url)
        sanitized = sanitize_database_url(normalized_url)
        # Never expose even masked URL query params if sensitive; only log scheme + host
        safe_target = f"{parsed.scheme}://{parsed.hostname or '<unknown>'}:{parsed.port or 5432}"

        if not normalized_url.startswith("postgresql+psycopg://"):
            errors.append(
                f"DATABASE_URL must use PostgreSQL psycopg v3 driver (got scheme '{parsed.scheme}')."
            )
        else:
            checks.append(f"DATABASE_URL driver verified ({safe_target}; credentials redacted).")

        host = (parsed.hostname or "").lower()
        if host.endswith(".railway.internal") or host == "postgres.railway.internal":
            errors.append(
                "DATABASE_URL points to private '.railway.internal' host, which is unreachable from Hugging Face Spaces. Use Railway's Public TCP Proxy URL."
            )
        elif host in {"localhost", "127.0.0.1"}:
            warnings.append("DATABASE_URL points to localhost; expected remote Railway Public TCP Proxy host in production.")

        ssl_in_url = "sslmode=require" in normalized_url.lower()
        if settings.db_sslmode != "require" and not ssl_in_url:
            errors.append(
                "DB_SSLMODE=require (or ?sslmode=require in DATABASE_URL) is required for Railway Public TCP Proxy TLS connections."
            )
        else:
            checks.append("PostgreSQL TLS mode verified (sslmode=require).")
        del sanitized

    # 3. Authentication Secret Strength
    try:
        secret = settings.get_jwt_secret()
        if len(secret) < 32:
            errors.append("AUTH_JWT_SECRET must be at least 32 characters in production.")
        else:
            checks.append("AUTH_JWT_SECRET configured with >= 32 characters (value redacted).")
    except ValueError as exc:
        errors.append(str(exc))

    # 4. CORS & Cross-Site HTTPS Cookies
    if not settings.cors_origins:
        errors.append("CORS_ORIGINS must contain at least one explicit trusted origin.")
    else:
        non_https = [
            origin
            for origin in settings.cors_origins
            if not origin.startswith("https://")
            and not origin.startswith("http://localhost")
            and not origin.startswith("http://127.0.0.1")
        ]
        local_only = all(
            origin.startswith("http://localhost") or origin.startswith("http://127.0.0.1")
            for origin in settings.cors_origins
        )
        if non_https:
            errors.append("Production CORS_ORIGINS must use https:// origins.")
        elif local_only:
            errors.append("CORS_ORIGINS only lists localhost origins; include the exact Vercel production origin.")
        else:
            checks.append(f"CORS_ORIGINS verified ({len(settings.cors_origins)} explicit origins).")

    if settings.auth_cookie_samesite != "none" or not settings.effective_cookie_secure:
        errors.append(
            "Cross-site Vercel <-> Hugging Face Spaces cookies require AUTH_COOKIE_SAMESITE=none and AUTH_COOKIE_SECURE=true."
        )
    else:
        checks.append("Cross-site HTTPS cookie policy verified (SameSite=None, Secure=True).")

    # 5. Persistent Private Storage Gate
    require_mount = not (allow_ephemeral_storage and settings.environment in {"staging", "test"})
    storage_status = verify_storage_readiness(
        settings,
        require_persistent_mount=require_mount,
    )
    if not storage_status.ready or (require_mount and not storage_status.durable):
        blocked.append(f"{storage_status.status}: {storage_status.message}")
        errors.append(f"Storage readiness failed ({storage_status.status}): {storage_status.message}")
    else:
        checks.append(f"Private storage verified ({storage_status.status}).")

    # 6. Trained Model Checkpoints
    default_ckpt = settings.model_dir / f"best_dr_model_{settings.default_model_variant}.pth"
    if not default_ckpt.is_file():
        errors.append(f"Default trained checkpoint missing for variant '{settings.default_model_variant}'.")
    elif default_ckpt.stat().st_size < 1024:
        errors.append(
            f"Checkpoint '{default_ckpt.name}' is suspiciously small ({default_ckpt.stat().st_size} bytes) — verify Git LFS checkout."
        )
    else:
        checks.append(f"Default model checkpoint verified ({default_ckpt.name}).")

    return PreflightReport(
        passed=(len(errors) == 0 and len(blocked) == 0),
        checks=checks,
        warnings=warnings,
        blocked=blocked,
        errors=errors,
    )


def main() -> int:
    allow_ephemeral = "--allow-ephemeral-storage" in sys.argv[1:]
    try:
        settings = Settings()
    except Exception as exc:
        print(f"[FAIL] Invalid configuration: {exc}")
        return 1

    report = run_production_preflight(
        settings,
        allow_ephemeral_storage=allow_ephemeral,
    )
    for item in report.checks:
        print(f"[PASS] {item}")
    for warn in report.warnings:
        print(f"[WARN] {warn}")
    for blk in report.blocked:
        print(f"[BLOCKED] {blk}")
    for err in report.errors:
        print(f"[FAIL] {err}")

    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
