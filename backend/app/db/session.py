"""Database session lifecycle and FastAPI dependency helpers."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator, Optional

from fastapi import Request
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import Settings, get_settings
from backend.app.core.database import (
    DatabaseNotConfiguredError,
    check_database_connectivity,
    create_db_engine,
)


class DatabaseSessionManager:
    """Manages SQLAlchemy Engine and Session lifecycle for the application."""

    def __init__(self, settings: Settings, database_url: Optional[str] = None) -> None:
        self.settings = settings
        resolved_url = database_url if database_url is not None else settings.get_database_url()
        self.configured = bool(resolved_url)
        self.engine: Optional[Engine] = (
            create_db_engine(resolved_url, settings) if resolved_url else None
        )
        self.session_factory: Optional[sessionmaker[Session]] = (
            sessionmaker(
                bind=self.engine,
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
                class_=Session,
            )
            if self.engine is not None
            else None
        )

    def create_session(self) -> Session:
        if self.session_factory is None:
            raise DatabaseNotConfiguredError(
                "Relational database is not configured. Set DATABASE_URL to enable persistence and authentication."
            )
        return self.session_factory()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        session = self.create_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def is_healthy(self) -> bool:
        if self.engine is None:
            return False
        return check_database_connectivity(self.engine)

    def dispose(self) -> None:
        if self.engine is not None:
            self.engine.dispose()


def resolve_db_manager(request: Request) -> DatabaseSessionManager:
    """Fetch or initialize DatabaseSessionManager on app.state."""
    manager: Optional[DatabaseSessionManager] = getattr(request.app.state, "db_manager", None)
    if manager is None:
        settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
        manager = DatabaseSessionManager(settings=settings)
        request.app.state.db_manager = manager
    return manager


def get_db(request: Request) -> Generator[Session, None, None]:
    """FastAPI dependency providing a transactional SQLAlchemy Session."""
    manager = resolve_db_manager(request)
    session = manager.create_session()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
