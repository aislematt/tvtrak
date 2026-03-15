"""Public router: read-only profile views."""
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import User, UserShow
from app.schemas import PublicUserOut, ShowOut, UserShowOut

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/u", tags=["public"])


@router.get("/{username}")
async def get_profile(
    username: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Return a public profile: user info and their ranked show list.

    The list is ordered by ELO score descending and includes computed ranks.
    Returns 404 if the username does not exist.
    """
    user_result = await db.execute(select(User).where(User.username == username))
    user = user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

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
    rank_result = await db.execute(ranked_query, {"user_id": user.id})
    rank_map: dict[int, int] = {row.id: row.rank for row in rank_result}

    shows_out: list[UserShowOut] = []
    if rank_map:
        result = await db.execute(
            select(UserShow)
            .where(UserShow.user_id == user.id, UserShow.deleted_at.is_(None))
            .options(selectinload(UserShow.show))
            .order_by(UserShow.elo_score.desc())
        )
        user_shows = result.scalars().all()

        for us in user_shows:
            shows_out.append(
                UserShowOut(
                    show=ShowOut.model_validate(us.show),
                    elo_score=us.elo_score,
                    comparison_count=us.comparison_count,
                    seasons_watched=us.seasons_watched or [],
                    rank=rank_map[us.id],
                )
            )

    logger.info("public_profile_view", username=username, user_id=user.id)
    return {
        "user": PublicUserOut.model_validate(user),
        "shows": shows_out,
    }
