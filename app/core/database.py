"""Database engine, session factory, and declarative base.

A single engine is created for the process lifetime. For SQLite we enable the
``check_same_thread=False`` flag and a ``StaticPool`` so that an in-memory
database can be shared across the connections a test client opens — the rest
of the codebase is storage-agnostic.
"""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

settings = get_settings()


class Base(DeclarativeBase):
    """Declarative base shared by every ORM model."""


def _build_engine() -> Engine:
    connect_args: dict = {}
    kwargs: dict = {"echo": settings.debug, "future": True}

    if settings.is_sqlite:
        connect_args["check_same_thread"] = False
        # An in-memory URL needs a StaticPool so every session sees the same
        # database; a file-backed URL works with the default pool.
        if ":memory:" in settings.database_url or "mode=memory" in settings.database_url:
            kwargs["poolclass"] = StaticPool

    return create_engine(settings.database_url, connect_args=connect_args, **kwargs)


engine = _build_engine()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """SQLite ships with foreign-key enforcement disabled; turn it on so that
    cascading deletes and referential integrity behave like a real RDBMS."""

    module = type(dbapi_connection).__module__
    if module.startswith("sqlite3") or "pysqlite" in module:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a scoped session that is always closed."""

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_all() -> None:
    """Create tables for every registered model. Import side-effects register
    the models, so we import the package here to guarantee metadata is loaded."""

    from app import models  # noqa: F401  (ensures models are registered)

    Base.metadata.create_all(bind=engine)
