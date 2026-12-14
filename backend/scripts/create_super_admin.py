"""One-time secure CLI to provision an initial Super Admin account without hardcoded credentials."""

from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path
import sys
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings, get_settings  # noqa: E402
from backend.app.core.security import (  # noqa: E402
    hash_password,
    normalize_email,
    validate_password_policy,
)
from backend.app.db.session import DatabaseSessionManager  # noqa: E402
from backend.app.models.enums import StakeholderRole  # noqa: E402
from backend.app.models.user import User  # noqa: E402
from backend.app.repositories.auth_repository import AuthRepository  # noqa: E402
from backend.app.repositories.user_repository import UserRepository  # noqa: E402


class ProvisioningError(RuntimeError):
    """Raised when Super Admin provisioning violates safety invariants."""


def provision_super_admin(
    session: Session,
    *,
    full_name: str,
    email: str,
    password: str,
) -> User:
    """Create an initial Super Admin account cleanly without overwriting existing admins."""
    cleaned_name = (full_name or "").strip()
    if len(cleaned_name) < 2:
        raise ProvisioningError("Admin full name must be at least 2 characters.")

    try:
        normalized_email = normalize_email(email)
    except ValueError as exc:
        raise ProvisioningError(f"Invalid admin email: {exc}") from exc

    try:
        validate_password_policy(password)
    except ValueError as exc:
        raise ProvisioningError(f"Weak admin password: {exc}") from exc

    existing_super = session.execute(
        select(User).where(User.system_role == StakeholderRole.SUPER_ADMIN.value)
    ).scalar_one_or_none()
    if existing_super is not None:
        raise ProvisioningError(
            "A Super Admin account already exists; refusing to overwrite or duplicate automatically."
        )

    users = UserRepository(session)
    if users.get_by_email(normalized_email) is not None:
        raise ProvisioningError(
            "An account with this email already exists; refusing to escalate or overwrite."
        )

    admin = users.create_user(
        full_name=cleaned_name,
        email=normalized_email,
        password_hash=hash_password(password),
        system_role=StakeholderRole.SUPER_ADMIN.value,
        is_active=True,
        is_verified=True,
    )
    AuthRepository(session).record_audit_log(
        user_id=admin.id,
        event_type="admin.super_admin.provisioned",
        resource_type="user",
        resource_id=str(admin.id),
        metadata={"system_role": StakeholderRole.SUPER_ADMIN.value},
    )
    session.commit()
    return admin


def _resolve_cli_inputs(args: argparse.Namespace) -> tuple[str, str, str]:
    full_name = args.name or os.environ.get("PREDICTRX_ADMIN_NAME", "").strip()
    email = args.email or os.environ.get("PREDICTRX_ADMIN_EMAIL", "").strip()
    password = os.environ.get(args.password_env, "")

    if not full_name:
        full_name = input("Super Admin full name: ").strip()
    if not email:
        email = input("Super Admin email: ").strip()
    if not password:
        password = getpass.getpass("Super Admin password: ")
        confirm = getpass.getpass("Confirm Super Admin password: ")
        if password != confirm:
            raise ProvisioningError("Passwords do not match.")
    return full_name, email, password


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Provision initial Super Admin account for PredictRX Retina."
    )
    parser.add_argument("--name", help="Super Admin display name (or set PREDICTRX_ADMIN_NAME)")
    parser.add_argument("--email", help="Super Admin email (or set PREDICTRX_ADMIN_EMAIL)")
    parser.add_argument(
        "--password-env",
        default="PREDICTRX_ADMIN_PASSWORD",
        help="Environment variable holding password (default: PREDICTRX_ADMIN_PASSWORD)",
    )
    args = parser.parse_args(argv)

    settings: Settings = get_settings()
    if not settings.get_database_url():
        print("Error: DATABASE_URL is not configured.", file=sys.stderr)
        return 1

    manager = DatabaseSessionManager(settings=settings)
    try:
        full_name, email, password = _resolve_cli_inputs(args)
        with manager.session_scope() as session:
            admin = provision_super_admin(
                session,
                full_name=full_name,
                email=email,
                password=password,
            )
            print(f"Provisioned Super Admin {admin.email} (id={admin.id}).")
        return 0
    except ProvisioningError as exc:
        print(f"Provisioning rejected: {exc}", file=sys.stderr)
        return 1
    finally:
        manager.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
