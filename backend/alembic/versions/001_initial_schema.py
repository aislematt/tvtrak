"""Initial schema — all 4 tables and indexes.

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create all tables and indexes."""
    # users
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("username", sa.String(50), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    # shows
    op.create_table(
        "shows",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("poster_url", sa.Text(), nullable=True),
        sa.Column("overview", sa.Text(), nullable=True),
        sa.Column("first_air_date", sa.String(20), nullable=True),
        sa.Column("genres", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # user_shows
    op.create_table(
        "user_shows",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("show_id", sa.BigInteger(), nullable=False),
        sa.Column("elo_score", sa.Float(), nullable=False, server_default="1500.0"),
        sa.Column("comparison_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "added_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["show_id"], ["shows.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "show_id", name="uq_user_shows_user_show"),
    )
    op.create_index(
        "idx_user_shows_user_active",
        "user_shows",
        ["user_id", sa.text("elo_score DESC")],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    # comparisons
    op.create_table(
        "comparisons",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("winner_show_id", sa.BigInteger(), nullable=False),
        sa.Column("loser_show_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["winner_show_id"], ["shows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["loser_show_id"], ["shows.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_comparisons_user_pair",
        "comparisons",
        ["user_id", "winner_show_id", "loser_show_id"],
    )
    op.create_index(
        "idx_comparisons_user_reverse",
        "comparisons",
        ["user_id", "loser_show_id", "winner_show_id"],
    )


def downgrade() -> None:
    """Drop all tables and indexes in reverse order."""
    op.drop_index("idx_comparisons_user_reverse", table_name="comparisons")
    op.drop_index("idx_comparisons_user_pair", table_name="comparisons")
    op.drop_table("comparisons")

    op.drop_index("idx_user_shows_user_active", table_name="user_shows")
    op.drop_table("user_shows")

    op.drop_table("shows")

    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
