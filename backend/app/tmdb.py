"""Async TMDB API client with DB caching."""
import json
from datetime import datetime, timedelta, timezone

import httpx
import structlog
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.exceptions import TMDBAuthError, TMDBError, TMDBRateLimitError, TMDBTimeoutError
from app.models import Show

logger = structlog.get_logger(__name__)

_http_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    """Return (or lazily create) a shared httpx async client."""
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            base_url=settings.tmdb_base_url,
            params={"api_key": settings.tmdb_api_key},
            timeout=settings.tmdb_timeout_seconds,
        )
    return _http_client


async def close_http_client() -> None:
    """Close the shared httpx client (call on app shutdown)."""
    global _http_client
    if _http_client and not _http_client.is_closed:
        await _http_client.aclose()
        _http_client = None


def _parse_show_dict(data: dict) -> dict:
    """Extract and normalise fields from a TMDB show response dict."""
    raw_genres = data.get("genres", data.get("genre_ids", []))
    if raw_genres and isinstance(raw_genres[0], dict):
        genres = [g.get("name") for g in raw_genres]
    else:
        genres = raw_genres  # list of int IDs from search results

    poster_path = data.get("poster_path")
    poster_url = f"/t/p/w300{poster_path}" if poster_path else None

    return {
        "id": data["id"],
        "title": data.get("name") or data.get("title") or "",
        "poster_url": poster_url,
        "overview": data.get("overview"),
        "first_air_date": data.get("first_air_date"),
        "genres": genres or None,
        "number_of_seasons": data.get("number_of_seasons"),
        "updated_at": datetime.now(tz=timezone.utc),
    }


async def _upsert_show(db: AsyncSession, show_data: dict) -> Show:
    """Upsert a show row and return the ORM object."""
    stmt = (
        pg_insert(Show)
        .values(**show_data)
        .on_conflict_do_update(
            index_elements=["id"],
            set_={k: show_data[k] for k in show_data if k != "id"},
        )
        .returning(Show)
    )
    result = await db.execute(stmt)
    await db.commit()
    return result.scalar_one()


async def _fetch_from_tmdb(path: str, params: dict | None = None) -> dict:
    """Perform a GET request against the TMDB API and return parsed JSON.

    Raises typed exceptions on all error conditions.
    """
    client = get_http_client()
    try:
        response = await client.get(path, params=params or {})
    except httpx.TimeoutException as exc:
        raise TMDBTimeoutError() from exc
    except httpx.RequestError as exc:
        raise TMDBError(f"TMDB request failed: {exc}") from exc

    try:
        if response.status_code == 401:
            raise TMDBAuthError()
        if response.status_code == 429:
            raise TMDBRateLimitError()
        if response.status_code >= 500:
            raise TMDBError(f"TMDB server error: HTTP {response.status_code}", status_code=502)
        response.raise_for_status()
    except (TMDBAuthError, TMDBRateLimitError, TMDBError):
        raise
    except httpx.HTTPStatusError as exc:
        raise TMDBError(f"TMDB HTTP error: {exc}") from exc

    try:
        return response.json()
    except json.JSONDecodeError as exc:
        raise TMDBError("TMDB returned non-JSON response") from exc


async def search_shows(query: str, db: AsyncSession) -> list[dict]:
    """Search TMDB for TV shows matching *query*.

    Returns a list of normalised show dicts and upserts each into the DB.
    """
    data = await _fetch_from_tmdb("/search/tv", params={"query": query, "language": "en-US"})
    results = data.get("results", [])[:20]
    shows: list[dict] = []
    for item in results:
        show_data = _parse_show_dict(item)
        await _upsert_show(db, show_data)
        shows.append(show_data)
    logger.info("tmdb_search", query=query, result_count=len(shows))
    return shows


async def get_popular_shows(db: AsyncSession) -> list[dict]:
    """Fetch popular TV shows from TMDB (page 1).

    Returns a list of normalised show dicts and upserts each into the DB.
    """
    data = await _fetch_from_tmdb("/tv/popular", params={"language": "en-US", "page": 1})
    results = data.get("results", [])[:20]
    shows: list[dict] = []
    for item in results:
        show_data = _parse_show_dict(item)
        await _upsert_show(db, show_data)
        shows.append(show_data)
    logger.info("tmdb_popular", result_count=len(shows))
    return shows


async def get_show(tmdb_id: int, db: AsyncSession) -> dict:
    """Return a normalised show dict for *tmdb_id*, using cache when fresh.

    Re-fetches from TMDB if the cached row is older than ``tmdb_cache_days``.
    """
    result = await db.execute(select(Show).where(Show.id == tmdb_id))
    cached: Show | None = result.scalar_one_or_none()

    cache_cutoff = datetime.now(tz=timezone.utc) - timedelta(days=settings.tmdb_cache_days)

    if cached is not None:
        updated = cached.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if updated > cache_cutoff and cached.number_of_seasons is not None:
            logger.debug("tmdb_cache_hit", tmdb_id=tmdb_id)
            return _parse_show_dict(
                {
                    "id": cached.id,
                    "name": cached.title,
                    "poster_path": cached.poster_url.replace("/t/p/w300", "") if cached.poster_url else None,
                    "overview": cached.overview,
                    "first_air_date": cached.first_air_date,
                    "genres": [{"name": g} for g in (cached.genres or [])],
                    "number_of_seasons": cached.number_of_seasons,
                }
            )

    logger.info("tmdb_fetch", tmdb_id=tmdb_id)
    data = await _fetch_from_tmdb(f"/tv/{tmdb_id}")
    show_data = _parse_show_dict(data)
    await _upsert_show(db, show_data)
    return show_data
