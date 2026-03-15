"""Pydantic v2 schemas for TVTrak API."""
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Auth schemas
# ---------------------------------------------------------------------------


class UserCreate(BaseModel):
    """Payload for registering a new user."""

    email: EmailStr
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    """Payload for logging in."""

    email: EmailStr
    password: str


class UserOut(BaseModel):
    """Full user representation (authenticated contexts only)."""

    model_config = {"from_attributes": True}

    id: int
    email: str
    username: str
    created_at: datetime


class PublicUserOut(BaseModel):
    """User representation for public endpoints — no email."""

    model_config = {"from_attributes": True}

    id: int
    username: str
    created_at: datetime


class Token(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"


# ---------------------------------------------------------------------------
# Show schemas
# ---------------------------------------------------------------------------


class ShowOut(BaseModel):
    """Public representation of a TV show."""

    model_config = {"from_attributes": True}

    id: int
    title: str
    poster_url: str | None = None
    overview: str | None = None
    first_air_date: str | None = None
    genres: list | None = None
    number_of_seasons: int | None = None


# ---------------------------------------------------------------------------
# UserShow schemas
# ---------------------------------------------------------------------------


class UserShowOut(BaseModel):
    """A show in a user's ranked list."""

    model_config = {"from_attributes": True}

    show: ShowOut
    elo_score: float
    comparison_count: int
    seasons_watched: list[int] = []
    rank: int


# ---------------------------------------------------------------------------
# Matchup schemas
# ---------------------------------------------------------------------------


class ShowWithElo(ShowOut):
    """Show enriched with the user's current ELO score for matchup display."""

    elo_score: float


class MatchupOut(BaseModel):
    """Two shows to compare."""

    show_a: ShowWithElo
    show_b: ShowWithElo


class ChoiceIn(BaseModel):
    """User's choice in a head-to-head comparison."""

    winner_show_id: int
    loser_show_id: int


class ChoiceOut(BaseModel):
    """Result after recording a comparison choice."""

    winner: UserShowOut
    loser: UserShowOut


# ---------------------------------------------------------------------------
# Skip schemas
# ---------------------------------------------------------------------------


class SkipIn(BaseModel):
    """Payload for skipping a matchup pair."""

    show_a_id: int
    show_b_id: int


class SkipOut(BaseModel):
    """Response after skipping a pair."""

    skipped: bool


# ---------------------------------------------------------------------------
# List stats schema
# ---------------------------------------------------------------------------


class ListStats(BaseModel):
    """Ranking progress stats for the current user."""

    total_shows: int
    total_comparisons: int
    possible_pairs: int
    completion_pct: int


# ---------------------------------------------------------------------------
# Seasons schemas
# ---------------------------------------------------------------------------


def _validate_seasons(seasons: list[int]) -> list[int]:
    """Ensure season numbers are positive, unique, and sorted."""
    for s in seasons:
        if s < 1:
            raise ValueError("Season numbers must be >= 1")
    if len(seasons) != len(set(seasons)):
        raise ValueError("Season numbers must be unique")
    return sorted(seasons)


class UpdateSeasonsPayload(BaseModel):
    """Payload for updating which seasons a user has watched."""

    seasons_watched: list[int]

    @field_validator("seasons_watched")
    @classmethod
    def validate_seasons(cls, v: list[int]) -> list[int]:
        return _validate_seasons(v)


# ---------------------------------------------------------------------------
# Undo schema
# ---------------------------------------------------------------------------


class UndoOut(BaseModel):
    """Response after undoing the last comparison."""

    undone: bool
    comparisons_remaining: int
