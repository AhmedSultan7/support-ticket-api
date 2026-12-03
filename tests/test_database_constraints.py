"""The database must enforce the rules itself, not only the API.

These tests insert rows with raw SQL, bypassing FastAPI and Pydantic entirely.
"""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError

INSERT = text("INSERT INTO tickets (title, description) VALUES (:title, :description)")
VALID_TITLE = "A title"
VALID_DESCRIPTION = "A description"


@pytest.mark.parametrize(
    ("title", "description"),
    [
        ("", VALID_DESCRIPTION),
        ("   ", VALID_DESCRIPTION),
        ("\t\n ", VALID_DESCRIPTION),
        ("x" * 151, VALID_DESCRIPTION),
        (VALID_TITLE, ""),
        (VALID_TITLE, "   "),
        (VALID_TITLE, "\n\t "),
        (VALID_TITLE, "x" * 5001),
        (None, VALID_DESCRIPTION),
        (VALID_TITLE, None),
    ],
)
def test_database_rejects_invalid_title_or_description(engine, clean_tickets, title, description):
    # IntegrityError = a CHECK or NOT NULL constraint said no.
    # DataError = the column type itself said no (e.g. a VARCHAR(150) overflow).
    with pytest.raises((IntegrityError, DataError)):
        with engine.begin() as connection:
            connection.execute(INSERT, {"title": title, "description": description})


def test_database_rejects_unknown_status(engine, clean_tickets):
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                text("INSERT INTO tickets (title, description, status) VALUES ('t', 'd', 'closed')")
            )


def test_database_accepts_boundary_lengths_and_sets_defaults(engine, clean_tickets):
    with engine.begin() as connection:
        row = connection.execute(
            text(
                "INSERT INTO tickets (title, description) "
                "VALUES (repeat('x', 150), repeat('y', 5000)) RETURNING status, created_at"
            )
        ).one()

    assert row.status == "open"
    assert row.created_at.tzinfo is not None
