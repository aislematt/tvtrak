"""SQLAlchemy ORM models for TVTrak."""
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all ORM models."""


class User(Base):
    """A registered user of TVTrak."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user_shows: Mapped[list["UserShow"]] = relationship("UserShow", back_populates="user")
    comparisons: Mapped[list["Comparison"]] = relationship(
        "Comparison", back_populates="user", foreign_keys="Comparison.user_id"
    )


class Show(Base):
    """A TV show sourced from TMDB. The primary key is the TMDB show ID."""

    __tablename__ = "shows"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)  # = tmdb_id
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    poster_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    overview: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_air_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    genres: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    number_of_seasons: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user_shows: Mapped[list["UserShow"]] = relationship("UserShow", back_populates="show")


class UserShow(Base):
    """A show in a user's ranked list, with ELO score."""

    __tablename__ = "user_shows"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    show_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shows.id", ondelete="CASCADE"), nullable=False
    )
    elo_score: Mapped[float] = mapped_column(Float, nullable=False, default=1500.0)
    comparison_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    seasons_watched: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="user_shows")
    show: Mapped["Show"] = relationship("Show", back_populates="user_shows")

    __table_args__ = (
        UniqueConstraint("user_id", "show_id", name="uq_user_shows_user_show"),
        Index(
            "idx_user_shows_user_active",
            "user_id",
            "elo_score",
            postgresql_where="deleted_at IS NULL",
            postgresql_ops={"elo_score": "DESC"},
        ),
    )


class Comparison(Base):
    """A head-to-head comparison result between two shows for a user."""

    __tablename__ = "comparisons"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    winner_show_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shows.id", ondelete="CASCADE"), nullable=False
    )
    loser_show_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shows.id", ondelete="CASCADE"), nullable=False
    )
    winner_elo_before: Mapped[float | None] = mapped_column(Float, nullable=True)
    loser_elo_before: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_skip: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="comparisons", foreign_keys=[user_id])
    winner_show: Mapped["Show"] = relationship("Show", foreign_keys=[winner_show_id])
    loser_show: Mapped["Show"] = relationship("Show", foreign_keys=[loser_show_id])

    __table_args__ = (
        Index("idx_comparisons_user_pair", "user_id", "winner_show_id", "loser_show_id"),
        Index("idx_comparisons_user_reverse", "user_id", "loser_show_id", "winner_show_id"),
        # Covers undo query (user_id, is_skip=FALSE ORDER BY created_at DESC) and stats count
        Index("idx_comparisons_user_skip_time", "user_id", "is_skip", "created_at"),
    )
