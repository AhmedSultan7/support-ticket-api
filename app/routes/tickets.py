"""Ticket endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Ticket
from app.schemas import TicketCreate, TicketRead

router = APIRouter(prefix="/tickets", tags=["tickets"])

# Largest value of PostgreSQL's 4-byte INTEGER (our id column) and of BIGINT (OFFSET).
# Bigger numbers would make PostgreSQL raise an error, so we handle them up front.
INT4_MAX = 2_147_483_647
BIGINT_MAX = 9_223_372_036_854_775_807


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(payload: TicketCreate, db: Annotated[Session, Depends(get_db)]) -> Ticket:
    # Status and created_at are NOT set here: the database fills in the defaults.
    ticket = Ticket(title=payload.title, description=payload.description)
    db.add(ticket)
    try:
        db.commit()
    except Exception:
        db.rollback()  # leave the session clean, then let FastAPI return a 500
        raise
    db.refresh(ticket)  # load the generated id, status and created_at
    return ticket


@router.get("", response_model=list[TicketRead])
def list_tickets(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=BIGINT_MAX)] = 0,
) -> list[Ticket]:
    # Newest first; id breaks ties so the order (and therefore paging) is stable.
    statement = (
        select(Ticket)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(statement).all())


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(
    ticket_id: Annotated[int, Path(gt=0)], db: Annotated[Session, Depends(get_db)]
) -> Ticket:
    # An id above INT4_MAX cannot exist, so answer 404 without querying
    # (PostgreSQL would raise "integer out of range" otherwise).
    ticket = db.get(Ticket, ticket_id) if ticket_id <= INT4_MAX else None
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket
