"""Database engine and the per-request session dependency."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """Create the engine on first use (not at import time), so importing the app
    never needs a database or a DATABASE_URL."""
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,  # drop dead pooled connections, e.g. after a DB restart
        connect_args={"connect_timeout": settings.db_connect_timeout_seconds},
    )


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        # close() also rolls back any transaction that was left open.
        db.close()
