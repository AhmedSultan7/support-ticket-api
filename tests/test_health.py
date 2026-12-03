"""Tests for the health endpoints."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import app.database as database_module
from app.database import get_db
from app.main import app


@pytest.fixture
def override_get_db():
    """Lets a test replace the database dependency; always restores it afterwards."""

    def _override(replacement):
        app.dependency_overrides[get_db] = replacement

    yield _override
    app.dependency_overrides.pop(get_db, None)


def test_liveness_returns_200_without_a_database(override_get_db, monkeypatch):
    # Make ANY attempt to use the database blow up. If /health/live touched it,
    # the request would fail.
    def explode(*args, **kwargs):
        raise AssertionError("liveness must not use the database")

    override_get_db(explode)
    monkeypatch.setattr(database_module, "get_engine", explode)

    response = TestClient(app).get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_returns_200_when_database_is_available(client):
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_readiness_returns_503_when_database_access_fails(override_get_db):
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError(
                "SELECT 1", {}, Exception("password authentication failed for user 'hunter2'")
            )

        def close(self):
            pass

    def broken_get_db() -> Iterator[BrokenSession]:
        session = BrokenSession()
        try:
            yield session
        finally:
            session.close()

    override_get_db(broken_get_db)

    response = TestClient(app).get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready"}
    assert "hunter2" not in response.text  # no internal details leaked


def test_readiness_returns_503_when_database_is_unreachable(override_get_db):
    # A real failed connection: nothing listens on port 1.
    unreachable = create_engine(
        "postgresql+psycopg://someuser:s3cretpw@127.0.0.1:1/nodb",
        connect_args={"connect_timeout": 1},
    )

    def unreachable_get_db() -> Iterator[Session]:
        session = Session(bind=unreachable)
        try:
            yield session
        finally:
            session.close()

    override_get_db(unreachable_get_db)

    response = TestClient(app).get("/health/ready")
    unreachable.dispose()

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready"}
    assert "s3cretpw" not in response.text
    assert "127.0.0.1" not in response.text
