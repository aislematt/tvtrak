"""Add seasons_watched to user_shows; add winner/loser elo_before and is_skip to comparisons;
add number_of_seasons to shows.

Revision ID: 002
Revises: 001
Create Date: 2024-01-02 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add new columns to user_shows, comparisons, and shows tables."""
    # user_shows: seasons_watched column (JSONB, default empty array)
    op.add_column(
        "user_shows",
        sa.Column(
            "seasons_watched",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
    )

    # shows: number_of_seasons column
    op.add_column(
        "shows",
        sa.Column("number_of_seasons", sa.Integer(), nullable=True),
    )

    # comparisons: winner_elo_before and loser_elo_before (nullable Float)
    op.add_column(
        "comparisons",
        sa.Column("winner_elo_before", sa.Float(), nullable=True),
    )
    op.add_column(
        "comparisons",
        sa.Column("loser_elo_before", sa.Float(), nullable=True),
    )

    # comparisons: is_skip (Boolean, default False)
    op.add_column(
        "comparisons",
        sa.Column(
            "is_skip",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("FALSE"),
        ),
    )


def downgrade() -> None:
    """Remove added columns in reverse order."""
    op.drop_column("comparisons", "is_skip")
    op.drop_column("comparisons", "loser_elo_before")
    op.drop_column("comparisons", "winner_elo_before")
    op.drop_column("shows", "number_of_seasons")
    op.drop_column("user_shows", "seasons_watched")
