"""Ticket Events: append-only records of Status, Priority and Assignee changes.

Revision ID: 0005_ticket_events
Revises: 0004_comments
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_ticket_events"
down_revision = "0004_comments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ticket_events",
        sa.Column("id", sa.Integer, sa.Identity(), primary_key=True),
        sa.Column("ticket_number", sa.Integer, sa.ForeignKey("tickets.number"), nullable=False),
        sa.Column("actor_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("old_value", sa.Text, nullable=True),
        sa.Column("new_value", sa.Text, nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "kind IN ('status', 'priority', 'assignee')", name="ck_ticket_events_kind"
        ),
    )
    op.create_index("ix_ticket_events_ticket_number", "ticket_events", ["ticket_number"])


def downgrade() -> None:
    op.drop_table("ticket_events")
