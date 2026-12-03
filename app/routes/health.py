"""Health endpoints used by humans now, and by orchestrators/monitors later."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def live() -> dict[str, str]:
    """Is the process running? Deliberately never touches the database."""
    return {"status": "ok"}


@router.get("/ready")
def ready(db: Annotated[Session, Depends(get_db)]) -> JSONResponse:
    """Can the app reach PostgreSQL right now?"""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        # Log only the error type: the full message can contain host names or
        # credentials. The response body is a fixed string for the same reason.
        logger.warning("Readiness check failed (%s)", type(exc).__name__)
        return JSONResponse(status_code=503, content={"status": "not_ready"})
    return JSONResponse(status_code=200, content={"status": "ready"})
