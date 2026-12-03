"""Shared test fixtures and the safety guards for the test database.

Tests that touch the database need TEST_DATABASE_URL (environment or .env) and
refuse to run unless it passes the checks in `_validate_test_database_url`.
Tests that do not need a database (like liveness) never ask for it.
"""

from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session

from app.database import get_db
from app.main import app

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class _TestEnv(BaseSettings):
    """Reads only the two URLs the guards need (from the environment or .env)."""

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    test_database_url: str | None = None
    database_url: str | None = None  # the development database, used only to compare


def _target(url_text: str) -> tuple[str, int, str | None]:
    """Reduce a URL to (host, port, database name) so two URLs can be compared."""
    url = make_url(url_text)
    host = "127.0.0.1" if url.host in LOCAL_HOSTS or not url.host else url.host
    return host, url.port or 5432, url.database


def _validate_test_database_url(test_url: str | None, dev_url: str | None) -> str:
    if not test_url:
        pytest.fail(
            "TEST_DATABASE_URL is not set. Copy .env.example to .env (or export the "
            "variable) and start the test database. See 'Running the tests' in the README.",
            pytrace=False,
        )
    url = make_url(test_url)
    if not url.drivername.startswith("postgresql"):
        pytest.fail("TEST_DATABASE_URL must be a PostgreSQL URL.", pytrace=False)
    if not (url.database or "").endswith("_test"):
        pytest.fail(
            f"Refusing to run: test database name {url.database!r} must end with '_test'.",
            pytrace=False,
        )
    if dev_url and _target(dev_url) == _target(test_url):
        pytest.fail(
            "Refusing to run: TEST_DATABASE_URL points at the development database.",
            pytrace=False,
        )
    return test_url


@pytest.fixture(scope="session")
def test_database_url() -> str:
    env = _TestEnv()
    return _validate_test_database_url(env.test_database_url, env.database_url)


def _alembic_config(database_url: str) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    # '%' is special in Alembic's ini handling, so escape it (matters for passwords).
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture(scope="session")
def engine(test_database_url: str) -> Iterator[Engine]:
    """Engine for the TEST database, with the real Alembic migrations applied
    (we do not use metadata.create_all as a shortcut)."""
    command.upgrade(_alembic_config(test_database_url), "head")
    test_engine = create_engine(test_database_url, connect_args={"connect_timeout": 3})
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def clean_tickets(engine: Engine) -> None:
    """Start every test with an empty tickets table, so tests never depend on order.
    Runs against the test engine only, which the guards above have vetted."""
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE tickets RESTART IDENTITY"))


@pytest.fixture
def client(engine: Engine, clean_tickets: None) -> Iterator[TestClient]:
    """A test client whose requests use the test database."""

    def override_get_db() -> Iterator[Session]:
        session = Session(bind=engine, autoflush=False, expire_on_commit=False)
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)  # restore the app to its real state


@pytest.fixture
def insert_tickets(engine: Engine) -> Callable[[list[tuple[str, datetime]]], list[int]]:
    """Insert rows directly with chosen created_at values (to test ordering).
    Rows get ids in the order given. Returns the generated ids."""

    def _insert(rows: list[tuple[str, datetime]]) -> list[int]:
        ids: list[int] = []
        with engine.begin() as connection:
            for title, created_at in rows:
                ticket_id = connection.execute(
                    text(
                        "INSERT INTO tickets (title, description, created_at) "
                        "VALUES (:title, 'description', :created_at) RETURNING id"
                    ),
                    {"title": title, "created_at": created_at},
                ).scalar_one()
                ids.append(ticket_id)
        return ids

    return _insert
