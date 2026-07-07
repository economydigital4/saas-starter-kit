"""Shared pytest fixtures.

Each test runs against a fresh, isolated in-memory SQLite database. We override
the ``get_db`` dependency so the application and the tests share one session
factory bound to a single ``StaticPool`` connection, then create the schema
before the test and drop it afterwards.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app


@pytest.fixture()
def db_session() -> Iterator:
    """An isolated in-memory database session for a single test."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    # Ensure models are imported so all tables are registered on the metadata.
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, future=True
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session) -> Iterator[TestClient]:
    """A TestClient whose ``get_db`` yields the test's shared session."""

    def _override_get_db():
        try:
            yield db_session
        finally:
            # The fixture owns the session lifecycle; don't close per-request.
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# --------------------------------------------------------------------------- #
# Helper fixtures for building authenticated actors quickly.
# --------------------------------------------------------------------------- #


@pytest.fixture()
def register():
    """Return a helper that registers a user and returns (token, headers)."""

    def _register(client, email: str, *, full_name: str = "Test User",
                  organization_name: str | None = None) -> dict:
        resp = client.post(
            "/api/auth/register",
            json={
                "email": email,
                "full_name": full_name,
                "password": "Password123!",
                "organization_name": organization_name,
            },
        )
        assert resp.status_code == 201, resp.text
        token = resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _register
