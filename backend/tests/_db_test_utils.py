"""Shared database test utilities supporting isolated SQLite and real PostgreSQL 16 CI runs."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Tuple

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from backend.app.core.database import normalize_database_url
from backend.app.db.base import Base


def resolve_test_database_url(tmp_dir: str, sqlite_filename: str) -> Tuple[str, bool]:
    """
    Resolve database URL for database integration tests.

    When TEST_DATABASE_URL is set (e.g. PostgreSQL 16 in CI), strictly validate that it is
    non-SQLite so tests never silently fall back to SQLite when PostgreSQL is requested.
    """
    custom_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if custom_url:
        normalized = normalize_database_url(custom_url)
        if normalized.startswith("sqlite"):
            raise RuntimeError("TEST_DATABASE_URL must point to PostgreSQL, not SQLite.")
        return normalized, True

    db_file = Path(tmp_dir) / sqlite_filename
    return f"sqlite:///{db_file.as_posix()}", False


def reset_postgres_tables(db_url: str) -> None:
    """Truncate all application tables safely in PostgreSQL without altering Alembic state."""
    if db_url.startswith("sqlite"):
        return
    engine = create_engine(db_url)
    try:
        existing = set(inspect(engine).get_table_names())
        target_tables = [
            f'"{tbl.name}"'
            for tbl in reversed(Base.metadata.sorted_tables)
            if tbl.name in existing
        ]
        if target_tables:
            stmt = f"TRUNCATE TABLE {', '.join(target_tables)} RESTART IDENTITY CASCADE"
            with engine.begin() as conn:
                conn.execute(text(stmt))
    finally:
        engine.dispose()


def prepare_migrated_test_db(db_url: str, alembic_ini: Path, *, is_postgres: bool) -> Config:
    """Run Alembic upgrade to head and reset any leftover PostgreSQL test rows cleanly."""
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    if is_postgres:
        reset_postgres_tables(db_url)
    return cfg
