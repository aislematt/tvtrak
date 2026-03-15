"""Matchup router: get a pair of shows to compare and record choices."""
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import get_current_user
from app.database import get_db
from app.elo import k_factor, updated_ratings
from app.models import Comparison, Show, User, UserShow
from app.schemas import (
    ChoiceIn,
    ChoiceOut,
    MatchupOut,
    ShowOut,
    ShowWithElo,
    SkipIn,
    SkipOut,
    UndoOut,
    UserShowOut,
)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/matchup", tags=["matchup"])


def _user_show_out(us: UserShow, rank: int) -> UserShowOut:
    """Build a UserShowOut for a single UserShow."""
    return UserShowOut(
        show=ShowOut.model_validate(us.show),
        elo_score=us.elo_score,
        comparison_count=us.comparison_count,
        seasons_watched=us.seasons_watched or [],
        rank=rank,
    )


async def _get_active_user_show(
    db: AsyncSession,
    user_id: int,
    show_id: int,
) -> UserShow:
    """Fetch an active (non-deleted) UserShow, raising 403 if not found."""
    result = await db.execute(
        select(UserShow)
        .where(
            UserShow.user_id == user_id,
            UserShow.show_id == show_id,
            UserShow.deleted_at.is_(None),
        )
        .options(selectinload(UserShow.show))
    )
    us = result.scalar_one_or_none()
    if us is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Show {show_id} is not in your active list",
        )
    return us


async def _compute_rank(db: AsyncSession, user_id: int, show_id: int) -> int:
    """Compute the rank of a single show within a user's list."""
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
    result = await db.execute(rank_query, {"user_id": user_id, "show_id": show_id})
    row = result.one_or_none()
    return int(row.rank) if row else 1


@router.get("", response_model=MatchupOut)
async def get_matchup(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MatchupOut:
    """Return a pair of shows for the user to compare.

    Algorithm:
    1. Find any pair that is uncompared AND unskipped.
    2. If none, find any pair that is uncompared but skipped.
    3. If all pairs have been compared (non-skip), return the closest-ELO pair.

    Returns 422 if the user has fewer than 2 active shows.
    """
    # Count active shows
    count_result = await db.execute(
        select(func.count())
        .select_from(UserShow)
        .where(UserShow.user_id == current_user.id, UserShow.deleted_at.is_(None))
    )
    active_count = count_result.scalar_one()

    if active_count < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="You need at least 2 shows in your list to get a matchup. Add more shows first.",
        )

    # Priority 1: uncompared AND unskipped pair
    uncompared_unskipped_query = text(
        """
        SELECT a.show_id AS show_a_id, b.show_id AS show_b_id
        FROM user_shows a
        JOIN user_shows b
          ON a.user_id = b.user_id
         AND a.show_id < b.show_id
        WHERE a.user_id = :user_id
          AND a.deleted_at IS NULL
          AND b.deleted_at IS NULL
          AND NOT EXISTS (
              SELECT 1 FROM comparisons c
              WHERE c.user_id = :user_id
                AND (
                    (c.winner_show_id = a.show_id AND c.loser_show_id = b.show_id)
                    OR
                    (c.winner_show_id = b.show_id AND c.loser_show_id = a.show_id)
                )
          )
        LIMIT 1
        """
    )
    result = await db.execute(uncompared_unskipped_query, {"user_id": current_user.id})
    row = result.one_or_none()

    if row is not None:
        show_a_id, show_b_id = row.show_a_id, row.show_b_id
    else:
        # Priority 2: skipped pairs (uncompared by non-skip, but have a skip record)
        skipped_query = text(
            """
            SELECT a.show_id AS show_a_id, b.show_id AS show_b_id
            FROM user_shows a
            JOIN user_shows b
              ON a.user_id = b.user_id
             AND a.show_id < b.show_id
            WHERE a.user_id = :user_id
              AND a.deleted_at IS NULL
              AND b.deleted_at IS NULL
              AND NOT EXISTS (
                  SELECT 1 FROM comparisons c
                  WHERE c.user_id = :user_id
                    AND c.is_skip = FALSE
                    AND (
                        (c.winner_show_id = a.show_id AND c.loser_show_id = b.show_id)
                        OR
                        (c.winner_show_id = b.show_id AND c.loser_show_id = a.show_id)
                    )
              )
              AND EXISTS (
                  SELECT 1 FROM comparisons c
                  WHERE c.user_id = :user_id
                    AND c.is_skip = TRUE
                    AND (
                        (c.winner_show_id = a.show_id AND c.loser_show_id = b.show_id)
                        OR
                        (c.winner_show_id = b.show_id AND c.loser_show_id = a.show_id)
                    )
              )
            LIMIT 1
            """
        )
        skipped_result = await db.execute(skipped_query, {"user_id": current_user.id})
        skipped_row = skipped_result.one_or_none()

        if skipped_row is not None:
            show_a_id, show_b_id = skipped_row.show_a_id, skipped_row.show_b_id
        else:
            # Priority 3: All pairs compared — find closest-ELO pair
            closest_query = text(
                """
                SELECT a.show_id AS show_a_id, b.show_id AS show_b_id
                FROM user_shows a
                JOIN user_shows b
                  ON a.user_id = b.user_id
                 AND a.show_id < b.show_id
                WHERE a.user_id = :user_id
                  AND a.deleted_at IS NULL
                  AND b.deleted_at IS NULL
                ORDER BY ABS(a.elo_score - b.elo_score) ASC
                LIMIT 1
                """
            )
            closest_result = await db.execute(closest_query, {"user_id": current_user.id})
            closest_row = closest_result.one()
            show_a_id, show_b_id = closest_row.show_a_id, closest_row.show_b_id

    us_a = await _get_active_user_show(db, current_user.id, show_a_id)
    us_b = await _get_active_user_show(db, current_user.id, show_b_id)

    show_a = ShowWithElo(
        **ShowOut.model_validate(us_a.show).model_dump(),
        elo_score=us_a.elo_score,
    )
    show_b = ShowWithElo(
        **ShowOut.model_validate(us_b.show).model_dump(),
        elo_score=us_b.elo_score,
    )
    return MatchupOut(show_a=show_a, show_b=show_b)


@router.post("/choose", response_model=ChoiceOut)
async def choose(
    payload: ChoiceIn,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ChoiceOut:
    """Record a comparison choice and update ELO ratings atomically.

    Both shows must belong to the current user's active list (403 otherwise).
    The ELO update and comparison insert are wrapped in a single DB transaction
    using ``async with db.begin()``.
    """
    if payload.winner_show_id == payload.loser_show_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="winner_show_id and loser_show_id must be different",
        )

    # Validate ownership — raises 403 if not in user's list
    winner_us = await _get_active_user_show(db, current_user.id, payload.winner_show_id)
    loser_us = await _get_active_user_show(db, current_user.id, payload.loser_show_id)

    old_winner_elo = winner_us.elo_score
    old_loser_elo = loser_us.elo_score
    winner_k = k_factor(winner_us.comparison_count)
    loser_k = k_factor(loser_us.comparison_count)

    new_winner_elo, new_loser_elo = updated_ratings(
        winner_us.elo_score,
        loser_us.elo_score,
        winner_us.comparison_count,
        loser_us.comparison_count,
    )

    # Atomically update ELOs and insert comparison record
    winner_us.elo_score = new_winner_elo
    winner_us.comparison_count += 1
    loser_us.elo_score = new_loser_elo
    loser_us.comparison_count += 1

    comparison = Comparison(
        user_id=current_user.id,
        winner_show_id=payload.winner_show_id,
        loser_show_id=payload.loser_show_id,
        winner_elo_before=old_winner_elo,
        loser_elo_before=old_loser_elo,
        is_skip=False,
    )
    db.add(comparison)
    await db.commit()

    logger.info(
        "matchup_choice",
        user_id=current_user.id,
        winner_id=payload.winner_show_id,
        loser_id=payload.loser_show_id,
        old_winner_elo=old_winner_elo,
        new_winner_elo=new_winner_elo,
        old_loser_elo=old_loser_elo,
        new_loser_elo=new_loser_elo,
        winner_k=winner_k,
        loser_k=loser_k,
    )

    winner_rank = await _compute_rank(db, current_user.id, payload.winner_show_id)
    loser_rank = await _compute_rank(db, current_user.id, payload.loser_show_id)

    return ChoiceOut(
        winner=_user_show_out(winner_us, rank=winner_rank),
        loser=_user_show_out(loser_us, rank=loser_rank),
    )


@router.post("/skip", response_model=SkipOut)
async def skip(
    payload: SkipIn,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SkipOut:
    """Record a skip for a matchup pair.

    The pair will be re-presented once all non-skipped pairs are exhausted.
    Both shows must be in the user's active list.
    """
    if payload.show_a_id == payload.show_b_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="show_a_id and show_b_id must be different",
        )

    # Validate both shows are in user's list
    await _get_active_user_show(db, current_user.id, payload.show_a_id)
    await _get_active_user_show(db, current_user.id, payload.show_b_id)

    # Store canonical ordering (lower id as winner_show_id for consistency)
    lower_id = min(payload.show_a_id, payload.show_b_id)
    higher_id = max(payload.show_a_id, payload.show_b_id)

    skip_record = Comparison(
        user_id=current_user.id,
        winner_show_id=lower_id,
        loser_show_id=higher_id,
        winner_elo_before=None,
        loser_elo_before=None,
        is_skip=True,
    )
    db.add(skip_record)
    await db.commit()

    logger.info("matchup_skip", user_id=current_user.id, show_a=payload.show_a_id, show_b=payload.show_b_id)
    return SkipOut(skipped=True)


@router.delete("/undo", response_model=UndoOut)
async def undo(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UndoOut:
    """Undo the most recent non-skip comparison for the current user.

    Restores the ELO scores and comparison counts for both shows,
    then deletes the comparison record. Returns 404 if there is nothing
    to undo.
    """
    # Find most recent non-skip comparison
    result = await db.execute(
        select(Comparison)
        .where(
            Comparison.user_id == current_user.id,
            Comparison.is_skip.is_(False),
        )
        .order_by(Comparison.created_at.desc())
        .limit(1)
    )
    comparison = result.scalar_one_or_none()
    if comparison is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No comparisons to undo",
        )

    if comparison.winner_elo_before is None or comparison.loser_elo_before is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot undo: ELO snapshot not available for this comparison",
        )

    # Load winner and loser UserShow records — intentionally includes soft-deleted
    # rows so that undo works even if the user removed a show after the comparison.
    async def _get_user_show_any(show_id: int) -> UserShow:
        res = await db.execute(
            select(UserShow)
            .where(UserShow.user_id == current_user.id, UserShow.show_id == show_id)
            .options(selectinload(UserShow.show))
        )
        us = res.scalar_one_or_none()
        if us is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Show {show_id} not found in your list",
            )
        return us

    winner_us = await _get_user_show_any(comparison.winner_show_id)
    loser_us = await _get_user_show_any(comparison.loser_show_id)

    # Restore ELO scores and decrement comparison counts
    winner_us.elo_score = comparison.winner_elo_before
    winner_us.comparison_count = max(0, winner_us.comparison_count - 1)
    loser_us.elo_score = comparison.loser_elo_before
    loser_us.comparison_count = max(0, loser_us.comparison_count - 1)

    await db.delete(comparison)
    await db.commit()

    # Count remaining non-skip comparisons
    remaining_result = await db.execute(
        select(func.count())
        .select_from(Comparison)
        .where(
            Comparison.user_id == current_user.id,
            Comparison.is_skip.is_(False),
        )
    )
    comparisons_remaining = remaining_result.scalar_one()

    logger.info(
        "matchup_undo",
        user_id=current_user.id,
        winner_id=comparison.winner_show_id,
        loser_id=comparison.loser_show_id,
    )
    return UndoOut(undone=True, comparisons_remaining=comparisons_remaining)
