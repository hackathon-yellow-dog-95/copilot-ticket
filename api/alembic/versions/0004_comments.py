"""Comments: append-only messages by a User on a Ticket.

Revision ID: 0004_comments
Revises: 0003_tickets
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_comments"
down_revision = "0003_tickets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "comments",
        sa.Column("id", sa.Integer, sa.Identity(), primary_key=True),
        sa.Column("ticket_number", sa.Integer, sa.ForeignKey("tickets.number"), nullable=False),
        sa.Column("author_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_comments_ticket_number", "comments", ["ticket_number"])


def downgrade() -> None:
    op.drop_table("comments")
