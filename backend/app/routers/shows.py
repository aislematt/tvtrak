"""Shows router: TMDB search proxy."""
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import ShowOut
from app.tmdb import get_popular_shows, get_show, search_shows

limiter = Limiter(key_func=get_remote_address)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/shows", tags=["shows"])


@router.get("/search", response_model=list[ShowOut])
async def search(
    q: Annotated[str, Query(min_length=1, max_length=200)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[dict]:
    """Search for TV shows via TMDB.

    Results are cached in the local DB. The TMDB API key is never
    exposed to the frontend — this endpoint acts as a server-side proxy.
    """
    logger.info("show_search", query=q)
    return await search_shows(q, db)


@router.get("/detail/{show_id}", response_model=ShowOut)
@limiter.limit("60/minute")
async def detail(
    show_id: int,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Return full details for a single show, fetching from TMDB if needed.

    Includes number_of_seasons which is not available from search/popular results.
    """
    return await get_show(show_id, db)


@router.get("/popular", response_model=list[ShowOut])
async def popular(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[dict]:
    """Return popular TV shows from TMDB (page 1).

    Results are upserted into the local DB cache.
    """
    logger.info("show_popular")
    return await get_popular_shows(db)
