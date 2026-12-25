"""SQLAlchemy engine and connection pool builder for PostgreSQL and isolated tests."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.pool import StaticPool

from backend.app.core.config import Settings, sanitize_database_url

logger = logging.getLogger(__name__)

_LOCAL_DB_HOSTS = {"localhost", "127.0.0.1", "::1", "postgres", "db", ""}


class DatabaseNotConfiguredError(RuntimeError):
    """Raised when a relational database operation is requested without DATABASE_URL."""


def normalize_database_url(database_url: str) -> str:
    """Normalize PostgreSQL URLs to psycopg v3 and enforce SSL for remote cloud hosts."""
    cleaned = database_url.strip()
    if cleaned.startswith("postgresql+psycopg2://"):
        cleaned = "postgresql+psycopg://" + cleaned[len("postgresql+psycopg2://"):]
    elif cleaned.startswith("postgresql://"):
        cleaned = "postgresql+psycopg://" + cleaned[len("postgresql://"):]
    elif cleaned.startswith("postgres://"):
        cleaned = "postgresql+psycopg://" + cleaned[len("postgres://"):]

    if not cleaned.startswith("postgresql+psycopg://"):
        return cleaned

    try:
        parts = urlsplit(cleaned)
        host = (parts.hostname or "").strip().lower()
        query_items = parse_qsl(parts.query, keep_blank_values=False)
        query_keys = {k.lower() for k, _ in query_items}

        # Cloud managed Postgres (Neon, Supabase, Render, RDS) requires SSL.
        if host not in _LOCAL_DB_HOSTS and "sslmode" not in query_keys:
            query_items.append(("sslmode", "require"))

        # Neon PgBouncer poolers can reject channel_binding=require with psycopg3.
        if "-pooler." in host:
            query_items = [(k, v) for k, v in query_items if k.lower() != "channel_binding"]

        return urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(query_items), parts.fragment)
        )
    except Exception:
        return cleaned


def create_db_engine(database_url: str, settings: Settings) -> Engine:
    """Create a configured SQLAlchemy 2.x Engine."""
    normalized = normalize_database_url(database_url)
    is_sqlite = normalized.startswith("sqlite")

    engine_kwargs: Dict[str, Any] = {
        "echo": settings.db_echo,
        "future": True,
    }

    if is_sqlite:
        engine_kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in normalized:
            engine_kwargs["poolclass"] = StaticPool
    else:
        connect_timeout = max(int(settings.db_connect_timeout_seconds), 15)
        connect_args: Dict[str, Any] = {
            "connect_timeout": connect_timeout,
            "prepare_threshold": None,
        }
        if settings.db_sslmode and "sslmode=" not in normalized.lower():
            connect_args["sslmode"] = settings.db_sslmode.strip()
        engine_kwargs.update(
            {
                "pool_size": settings.db_pool_size,
                "max_overflow": settings.db_max_overflow,
                "pool_timeout": settings.db_pool_timeout_seconds,
                "pool_recycle": settings.db_pool_recycle_seconds,
                "pool_pre_ping": True,
                # Disable psycopg3 automatic prepared statements so PgBouncer /
                # Supabase / Neon transaction poolers never fail on _pg3_* collisions.
                "connect_args": connect_args,
            }
        )

    engine = create_engine(normalized, **engine_kwargs)

    if is_sqlite:
        @event.listens_for(engine, "connect")
        def _enable_sqlite_fk(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    logger.info(
        "Configured SQLAlchemy engine for %s",
        sanitize_database_url(normalized),
    )
    return engine


def run_alembic_migrations(database_url: str) -> bool:
    """Apply Alembic `upgrade head` safely (advisory-locked on PostgreSQL)."""
    normalized = normalize_database_url(database_url)
    repo_root = Path(__file__).resolve().parents[3]
    alembic_ini = repo_root / "backend" / "alembic.ini"
    if not alembic_ini.exists():
        logger.warning("Alembic config not found at %s; skipping auto-migration.", alembic_ini)
        return False

    try:
        from alembic import command
        from alembic.config import Config

        cfg = Config(str(alembic_ini))
        cfg.set_main_option("script_location", str(repo_root / "backend" / "alembic"))
        cfg.set_main_option("sqlalchemy.url", normalized)

        if normalized.startswith("postgresql"):
            lock_engine = create_engine(
                normalized,
                future=True,
                connect_args={"connect_timeout": 20, "prepare_threshold": None},
            )
            try:
                with lock_engine.connect() as conn:
                    conn.execute(text("SELECT pg_advisory_lock(84291042)"))
                    try:
                        command.upgrade(cfg, "head")
                    finally:
                        conn.execute(text("SELECT pg_advisory_unlock(84291042)"))
            finally:
                lock_engine.dispose()
        else:
            command.upgrade(cfg, "head")

        logger.info("Alembic migrations verified up to head for %s", sanitize_database_url(normalized))
        return True
    except Exception:
        logger.warning(
            "Alembic auto-migration failed for %s.",
            sanitize_database_url(normalized),
            exc_info=True,
        )
        return False


def check_database_connectivity(engine: Engine) -> bool:
    """Execute a lightweight connectivity check without altering schema."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.warning("Database connectivity probe failed.", exc_info=True)
        return False
