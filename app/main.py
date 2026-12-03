"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.database import get_engine
from app.routes import health, tickets


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    get_settings()  # fail fast at startup if DATABASE_URL is missing or malformed
    yield
    get_engine().dispose()  # close pooled connections on shutdown
    # Note: tables are NOT created here. Run `alembic upgrade head` instead.


app = FastAPI(title="Support Ticket API", version="0.1.0", lifespan=lifespan)

app.include_router(health.router)
app.include_router(tickets.router)
