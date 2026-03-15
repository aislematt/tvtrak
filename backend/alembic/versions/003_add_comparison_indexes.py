"""Add composite index on comparisons (user_id, is_skip, created_at) for undo/stats queries.

Revision ID: 003
Revises: 002
Create Date: 2024-01-03 00:00:00.000000
"""
import sqlalchemy as sa
from alembic import op

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add index covering undo and stats queries."""
    op.create_index(
        "idx_comparisons_user_skip_time",
        "comparisons",
        ["user_id", "is_skip", "created_at"],
    )


def downgrade() -> None:
    """Drop the index."""
    op.drop_index("idx_comparisons_user_skip_time", table_name="comparisons")
