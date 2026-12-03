"""create tickets table

Revision ID: 0001
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tickets",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="open", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("status IN ('open', 'resolved')", name="ck_tickets_status"),
        # Length is counted in characters, matching the API's Pydantic rules.
        sa.CheckConstraint("char_length(title) BETWEEN 1 AND 150", name="ck_tickets_title_length"),
        # "contains at least one non-whitespace character" (regex \S)
        sa.CheckConstraint(r"title ~ '\S'", name="ck_tickets_title_not_blank"),
        sa.CheckConstraint(
            "char_length(description) BETWEEN 1 AND 5000", name="ck_tickets_description_length"
        ),
        sa.CheckConstraint(r"description ~ '\S'", name="ck_tickets_description_not_blank"),
    )


def downgrade() -> None:
    # Dropping the table also drops its constraints and identity sequence.
    op.drop_table("tickets")
