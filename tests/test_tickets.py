"""Integration tests for the ticket endpoints (real PostgreSQL)."""

from datetime import datetime, timedelta, timezone

import pytest

VALID = {
    "title": "Cannot access dashboard",
    "description": "The dashboard returns an error after signing in.",
}


def make_ticket(client, **overrides):
    return client.post("/tickets", json={**VALID, **overrides})


# --- creating tickets --------------------------------------------------------


def test_create_valid_ticket_returns_201(client):
    response = make_ticket(client)

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == VALID["title"]
    assert body["description"] == VALID["description"]


def test_created_ticket_has_generated_fields(client):
    body = make_ticket(client).json()

    assert isinstance(body["id"], int) and body["id"] > 0
    assert body["status"] == "open"

    assert body["created_at"].endswith("Z")  # UTC
    created_at = datetime.fromisoformat(body["created_at"])
    assert created_at.tzinfo is not None  # timezone-aware
    assert created_at.utcoffset() == timedelta(0)
    assert abs(datetime.now(timezone.utc) - created_at) < timedelta(minutes=5)


def test_created_ticket_can_be_retrieved_by_id(client):
    created = make_ticket(client).json()

    response = client.get(f"/tickets/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_unknown_ticket_returns_404(client):
    response = client.get("/tickets/999999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Ticket not found"}


def test_id_larger_than_database_integer_returns_404(client):
    response = client.get("/tickets/99999999999999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Ticket not found"}


@pytest.mark.parametrize("bad_id", ["0", "-1", "abc", "1.5"])
def test_ticket_id_must_be_a_positive_integer(client, bad_id):
    assert client.get(f"/tickets/{bad_id}").status_code == 422


# --- title validation --------------------------------------------------------


@pytest.mark.parametrize("title", ["", "   ", "\t\n  "])
def test_empty_or_whitespace_title_is_rejected(client, title):
    response = make_ticket(client, title=title)

    assert response.status_code == 422
    assert "title" in response.json()["detail"][0]["loc"]


def test_title_longer_than_150_characters_is_rejected(client):
    assert make_ticket(client, title="x" * 151).status_code == 422


def test_title_of_exactly_150_characters_is_accepted(client):
    assert make_ticket(client, title="x" * 150).status_code == 201


def test_title_length_is_checked_after_trimming(client):
    response = make_ticket(client, title="  " + "x" * 150 + "  ")

    assert response.status_code == 201
    assert response.json()["title"] == "x" * 150


# --- description validation --------------------------------------------------


@pytest.mark.parametrize("description", ["", "   ", "\n\t "])
def test_empty_or_whitespace_description_is_rejected(client, description):
    response = make_ticket(client, description=description)

    assert response.status_code == 422
    assert "description" in response.json()["detail"][0]["loc"]


def test_description_longer_than_5000_characters_is_rejected(client):
    assert make_ticket(client, description="x" * 5001).status_code == 422


def test_description_of_exactly_5000_characters_is_accepted(client):
    assert make_ticket(client, description="x" * 5000).status_code == 201


# --- other request validation ------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        {"description": VALID["description"]},  # missing title
        {"title": VALID["title"]},  # missing description
        {},  # missing both
    ],
)
def test_missing_required_fields_are_rejected(client, payload):
    assert client.post("/tickets", json=payload).status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {**VALID, "title": None},
        {**VALID, "title": 123},
        {**VALID, "description": ["not", "text"]},
    ],
)
def test_wrong_field_types_are_rejected(client, payload):
    assert client.post("/tickets", json=payload).status_code == 422


@pytest.mark.parametrize(
    "extra",
    [
        {"id": 5},
        {"status": "resolved"},
        {"created_at": "2020-01-01T00:00:00Z"},
        {"priority": "high"},
    ],
)
def test_unexpected_fields_are_rejected(client, extra):
    response = client.post("/tickets", json={**VALID, **extra})

    assert response.status_code == 422
    assert client.get("/tickets").json() == []  # nothing was stored


def test_nul_character_is_rejected_instead_of_crashing(client):
    assert make_ticket(client, title="bad\x00title").status_code == 422


def test_surrounding_whitespace_is_trimmed_before_storage(client):
    response = make_ticket(client, title="  Printer is jammed \n", description="\t Paper stuck.  ")

    assert response.status_code == 201
    created = response.json()
    assert created["title"] == "Printer is jammed"
    assert created["description"] == "Paper stuck."

    stored = client.get(f"/tickets/{created['id']}").json()
    assert stored["title"] == "Printer is jammed"
    assert stored["description"] == "Paper stuck."


# --- listing and pagination --------------------------------------------------

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_list_is_empty_when_there_are_no_tickets(client):
    response = client.get("/tickets")

    assert response.status_code == 200
    assert response.json() == []


def test_list_orders_by_created_at_desc_then_id_desc(client, insert_tickets):
    hour = timedelta(hours=1)
    ids = insert_tickets(
        [
            ("first", T0),
            ("second", T0 + hour),
            ("third (same time as second)", T0 + hour),
            ("fourth (oldest)", T0 - hour),
        ]
    )
    first, second, third, fourth = ids

    response = client.get("/tickets")

    assert response.status_code == 200
    # Newest created_at first; ties broken by the higher id.
    assert [t["id"] for t in response.json()] == [third, second, first, fourth]


def test_pagination_with_limit_and_offset(client, insert_tickets):
    ids = insert_tickets([(f"ticket {n}", T0 + timedelta(minutes=n)) for n in range(5)])
    newest_first = list(reversed(ids))

    def page(**params):
        response = client.get("/tickets", params=params)
        assert response.status_code == 200
        return [t["id"] for t in response.json()]

    assert page(limit=2) == newest_first[0:2]
    assert page(limit=2, offset=2) == newest_first[2:4]
    assert page(limit=2, offset=4) == newest_first[4:5]
    assert page(limit=2, offset=5) == []
    assert page(offset=3) == newest_first[3:]


def test_default_limit_is_20_and_maximum_is_100(client, insert_tickets):
    insert_tickets([(f"ticket {n}", T0 + timedelta(minutes=n)) for n in range(105)])

    assert len(client.get("/tickets").json()) == 20
    assert len(client.get("/tickets", params={"limit": 100}).json()) == 100


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": -1},
        {"limit": 101},
        {"limit": "abc"},
        {"offset": -1},
        {"offset": "abc"},
        {"offset": 99999999999999999999},  # larger than PostgreSQL's BIGINT
    ],
)
def test_invalid_pagination_values_are_rejected(client, params):
    assert client.get("/tickets", params=params).status_code == 422
