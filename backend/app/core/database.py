"""SQLAlchemy engine and connection pool builder for PostgreSQL and isolated tests."""

from __future__ import annotations

import logging
from typing import Any, Dict

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.pool import StaticPool

from backend.app.core.config import Settings, sanitize_database_url

logger = logging.getLogger(__name__)


class DatabaseNotConfiguredError(RuntimeError):
    """Raised when a relational database operation is requested without DATABASE_URL."""


def normalize_database_url(database_url: str) -> str:
    """Ensure generic postgresql:// URLs select the installed psycopg v3 driver."""
    cleaned = database_url.strip()
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://"):]
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://"):]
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
        engine_kwargs.update(
            {
                "pool_size": settings.db_pool_size,
                "max_overflow": settings.db_max_overflow,
                "pool_timeout": settings.db_pool_timeout_seconds,
                "pool_recycle": settings.db_pool_recycle_seconds,
                "pool_pre_ping": True,
                "connect_args": {"connect_timeout": settings.db_connect_timeout_seconds},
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


def check_database_connectivity(engine: Engine) -> bool:
    """Execute a lightweight connectivity check without altering schema."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.warning("Database connectivity probe failed.", exc_info=True)
        return False
