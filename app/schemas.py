"""Pydantic schemas: the shapes of API requests and responses."""

from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator


def _as_utc_iso(value: datetime) -> str:
    # The DB driver returns timestamps in the session time zone; always answer in UTC.
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


UTCDateTime = Annotated[datetime, PlainSerializer(_as_utc_iso, return_type=str, when_used="json")]


class TicketCreate(BaseModel):
    """Request body for POST /tickets."""

    # extra="forbid": unknown fields (id, status, created_at, typos...) give a 422.
    # str_strip_whitespace: whitespace is trimmed BEFORE the length rules run, so a
    # whitespace-only value becomes "" and fails min_length.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1, max_length=5000)

    @field_validator("title", "description")
    @classmethod
    def reject_nul_character(cls, value: str) -> str:
        # PostgreSQL cannot store NUL characters; reject them here with a 422
        # instead of letting the database raise a 500 error.
        if "\x00" in value:
            raise ValueError("must not contain NUL characters")
        return value


class TicketRead(BaseModel):
    """Response body for a ticket."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    status: Literal["open", "resolved"]
    created_at: UTCDateTime
