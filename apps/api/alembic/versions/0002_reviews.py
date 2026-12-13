"""quiz reviews (spaced repetition) and activity days

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("quiz_items", sa.Column("options", postgresql.JSONB(), nullable=True))
    op.add_column("quiz_items", sa.Column("answer_index", sa.SmallInteger(), nullable=True))
    op.add_column("quiz_items", sa.Column("explanation", sa.Text(), nullable=True))
    op.add_column("quiz_items", sa.Column("page", sa.Integer(), nullable=True))
    op.add_column(
        "quiz_items",
        sa.Column("step", sa.SmallInteger(), server_default="0", nullable=False),
    )
    op.add_column(
        "quiz_items", sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_table(
        "activity_days",
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_activity_days_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "day", name=op.f("pk_activity_days")),
    )


def downgrade() -> None:
    op.drop_table("activity_days")
    for col in ("last_reviewed_at", "step", "page", "explanation", "answer_index", "options"):
        op.drop_column("quiz_items", col)
