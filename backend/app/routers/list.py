"""List router: manage a user's show list."""
from datetime import datetime, timezone
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import get_current_user
from app.database import get_db
from app.models import Comparison, Show, User, UserShow
from app.schemas import ListStats, ShowOut, UpdateSeasonsPayload, UserShowOut, _validate_seasons

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/list", tags=["list"])


class AddShowPayload(BaseModel):
    """Payload for adding a show to the list."""

    show_id: int
    seasons_watched: list[int] = []

    @field_validator("seasons_watched")
    @classmethod
    def validate_seasons(cls, v: list[int]) -> list[int]:
        return _validate_seasons(v)


def _build_user_show_out(us: UserShow, rank: int) -> UserShowOut:
    """Construct a UserShowOut from an ORM UserShow with a pre-computed rank."""
    show_out = ShowOut.model_validate(us.show)
    return UserShowOut(
        show=show_out,
        elo_score=us.elo_score,
        comparison_count=us.comparison_count,
        seasons_watched=us.seasons_watched or [],
        rank=rank,
    )


@router.post("/add", response_model=UserShowOut, status_code=status.HTTP_201_CREATED)
async def add_show(
    payload: AddShowPayload,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserShowOut:
    """Add a show to the current user's list.

    If the show was previously soft-deleted, it is restored with its
    original ELO intact. Returns 404 if the show_id is not in the DB.
    Returns 409 if the show is already in the active list.
    """
    show_result = await db.execute(select(Show).where(Show.id == payload.show_id))
    show = show_result.scalar_one_or_none()
    if show is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Show not found")

    existing_result = await db.execute(
        select(UserShow).where(
            UserShow.user_id == current_user.id,
            UserShow.show_id == payload.show_id,
        )
    )
    user_show = existing_result.scalar_one_or_none()

    if user_show is not None and user_show.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Show already in list")

    if user_show is not None:
        # Restore soft-deleted entry
        user_show.deleted_at = None
        user_show.seasons_watched = payload.seasons_watched
        await db.commit()
        await db.refresh(user_show)
    else:
        user_show = UserShow(
            user_id=current_user.id,
            show_id=payload.show_id,
            seasons_watched=payload.seasons_watched,
        )
        db.add(user_show)
        await db.commit()
        await db.refresh(user_show)

    # Load the show relationship
    result = await db.execute(
        select(UserShow)
        .where(UserShow.id == user_show.id)
        .options(selectinload(UserShow.show))
    )
    user_show = result.scalar_one()

    logger.info("show_added", user_id=current_user.id, show_id=payload.show_id)
    return _build_user_show_out(user_show, rank=1)


@router.put("/{show_id}/seasons", response_model=UserShowOut)
async def update_seasons(
    show_id: int,
    payload: UpdateSeasonsPayload,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserShowOut:
    """Update which seasons the user has watched for a show.

    Returns 404 if the show is not in the user's active list.
    """
    result = await db.execute(
        select(UserShow)
        .where(
            UserShow.user_id == current_user.id,
            UserShow.show_id == show_id,
            UserShow.deleted_at.is_(None),
        )
        .options(selectinload(UserShow.show))
    )
    user_show = result.scalar_one_or_none()
    if user_show is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Show not in list")

    user_show.seasons_watched = payload.seasons_watched
    await db.commit()
    await db.refresh(user_show)

    # Reload with show relationship
    result2 = await db.execute(
        select(UserShow)
        .where(UserShow.id == user_show.id)
        .options(selectinload(UserShow.show))
    )
    user_show = result2.scalar_one()

    # Compute rank
    rank_query = text(
        """
        SELECT rank FROM (
            SELECT
                us.show_id,
                ROW_NUMBER() OVER (ORDER BY us.elo_score DESC) AS rank
            FROM user_shows us
            WHERE us.user_id = :user_id
              AND us.deleted_at IS NULL
        ) ranked
        WHERE show_id = :show_id
        """
    )
    rank_result = await db.execute(rank_query, {"user_id": current_user.id, "show_id": show_id})
    row = rank_result.one_or_none()
    rank = int(row.rank) if row else 1

    logger.info("seasons_updated", user_id=current_user.id, show_id=show_id)
    return _build_user_show_out(user_show, rank=rank)


@router.delete("/{show_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_show(
    show_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Soft-delete a show from the current user's list.

    Sets deleted_at to the current timestamp. Returns 404 if the show
    is not in the user's active list.
    """
    result = await db.execute(
        select(UserShow).where(
            UserShow.user_id == current_user.id,
            UserShow.show_id == show_id,
            UserShow.deleted_at.is_(None),
        )
    )
    user_show = result.scalar_one_or_none()
    if user_show is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Show not in list")

    user_show.deleted_at = datetime.now(tz=timezone.utc)
    await db.commit()
    logger.info("show_removed", user_id=current_user.id, show_id=show_id)


@router.get("/stats", response_model=ListStats)
async def get_stats(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ListStats:
    """Return ranking progress stats for the current user."""
    total_shows_result = await db.execute(
        select(func.count())
        .select_from(UserShow)
        .where(UserShow.user_id == current_user.id, UserShow.deleted_at.is_(None))
    )
    total_shows = total_shows_result.scalar_one()

    total_comparisons_result = await db.execute(
        select(func.count())
        .select_from(Comparison)
        .where(Comparison.user_id == current_user.id, Comparison.is_skip.is_(False))
    )
    total_comparisons = total_comparisons_result.scalar_one()

    possible_pairs = total_shows * (total_shows - 1) // 2
    if possible_pairs > 0:
        completion_pct = min(100, round(total_comparisons / possible_pairs * 100))
    else:
        completion_pct = 0

    return ListStats(
        total_shows=total_shows,
        total_comparisons=total_comparisons,
        possible_pairs=possible_pairs,
        completion_pct=completion_pct,
    )


@router.get("", response_model=list[UserShowOut])
async def get_list(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[UserShowOut]:
    """Return the current user's active show list, ranked by ELO score.

    Rank is computed at query time using ROW_NUMBER() OVER (ORDER BY elo_score DESC).
    Soft-deleted entries are excluded.
    """
    ranked_query = text(
        """
        SELECT
            us.id,
            ROW_NUMBER() OVER (ORDER BY us.elo_score DESC) AS rank
        FROM user_shows us
        WHERE us.user_id = :user_id
          AND us.deleted_at IS NULL
        """
    )
    rank_result = await db.execute(ranked_query, {"user_id": current_user.id})
    rank_map: dict[int, int] = {row.id: row.rank for row in rank_result}

    if not rank_map:
        return []

    result = await db.execute(
        select(UserShow)
        .where(
            UserShow.user_id == current_user.id,
            UserShow.deleted_at.is_(None),
        )
        .options(selectinload(UserShow.show))
        .order_by(UserShow.elo_score.desc())
    )
    user_shows = result.scalars().all()

    return [_build_user_show_out(us, rank=rank_map[us.id]) for us in user_shows]
