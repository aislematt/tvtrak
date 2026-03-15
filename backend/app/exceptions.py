"""Custom exception classes and FastAPI exception handlers."""
import uuid

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Custom exception classes
# ---------------------------------------------------------------------------


class TMDBError(Exception):
    """Base class for TMDB API errors."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class TMDBTimeoutError(TMDBError):
    """TMDB API request timed out."""

    def __init__(self, message: str = "TMDB API request timed out") -> None:
        super().__init__(message, status_code=504)


class TMDBRateLimitError(TMDBError):
    """TMDB API rate limit exceeded (HTTP 429)."""

    def __init__(self, message: str = "TMDB API rate limit exceeded") -> None:
        super().__init__(message, status_code=429)


class TMDBAuthError(TMDBError):
    """TMDB API authentication failed (HTTP 401)."""

    def __init__(self, message: str = "TMDB API authentication failed") -> None:
        super().__init__(message, status_code=502)


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------


def _error_response(
    request: Request,
    status_code: int,
    error: str,
    detail: str,
) -> JSONResponse:
    """Build a structured JSON error response with request_id."""
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    return JSONResponse(
        status_code=status_code,
        content={
            "error": error,
            "detail": detail,
            "request_id": request_id,
        },
    )


async def tmdb_timeout_handler(request: Request, exc: TMDBTimeoutError) -> JSONResponse:
    """Handle TMDB timeout errors."""
    logger.warning("tmdb_timeout", detail=str(exc))
    return _error_response(request, exc.status_code, "tmdb_timeout", exc.message)


async def tmdb_rate_limit_handler(request: Request, exc: TMDBRateLimitError) -> JSONResponse:
    """Handle TMDB rate limit errors."""
    logger.warning("tmdb_rate_limit", detail=str(exc))
    return _error_response(request, exc.status_code, "tmdb_rate_limit", exc.message)


async def tmdb_auth_handler(request: Request, exc: TMDBAuthError) -> JSONResponse:
    """Handle TMDB authentication errors."""
    logger.error("tmdb_auth_error", detail=str(exc))
    return _error_response(request, exc.status_code, "tmdb_auth_error", exc.message)


async def tmdb_generic_handler(request: Request, exc: TMDBError) -> JSONResponse:
    """Handle generic TMDB errors."""
    logger.error("tmdb_error", detail=str(exc))
    return _error_response(request, exc.status_code, "tmdb_error", exc.message)


async def db_operational_handler(request: Request, exc: OperationalError) -> JSONResponse:
    """Handle SQLAlchemy operational errors (e.g. connection loss)."""
    logger.error("db_operational_error", detail=str(exc))
    return _error_response(request, 503, "database_unavailable", "Database is temporarily unavailable")


def register_exception_handlers(app: FastAPI) -> None:
    """Register all custom exception handlers on the FastAPI app."""
    app.add_exception_handler(TMDBTimeoutError, tmdb_timeout_handler)  # type: ignore[arg-type]
    app.add_exception_handler(TMDBRateLimitError, tmdb_rate_limit_handler)  # type: ignore[arg-type]
    app.add_exception_handler(TMDBAuthError, tmdb_auth_handler)  # type: ignore[arg-type]
    app.add_exception_handler(TMDBError, tmdb_generic_handler)  # type: ignore[arg-type]
    app.add_exception_handler(OperationalError, db_operational_handler)  # type: ignore[arg-type]
