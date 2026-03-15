"""FastAPI application factory and configuration."""
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings
from app.exceptions import register_exception_handlers
from app.routers import auth as auth_router
from app.routers import list as list_router
from app.routers import matchup as matchup_router
from app.routers import public as public_router
from app.routers import shows as shows_router
from app.tmdb import close_http_client

logger = structlog.get_logger(__name__)


def configure_structlog() -> None:
    """Configure structlog for JSON output in production, pretty in dev."""
    processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
    ]
    if settings.environment == "production":
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(20),  # INFO
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage app startup and shutdown tasks."""
    configure_structlog()
    if settings.jwt_secret_key == "change_me_in_production" and settings.environment == "production":
        raise RuntimeError("JWT_SECRET_KEY must be set to a strong secret in production")
    logger.info("app_startup", environment=settings.environment)
    yield
    await close_http_client()
    logger.info("app_shutdown")


limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="TVTrak API",
    version="0.1.0",
    lifespan=lifespan,
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request ID middleware
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
    """Attach a UUID request_id to each request for tracing."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        request_id=request_id,
        path=request.url.path,
        method=request.method,
    )
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# Register custom exception handlers
register_exception_handlers(app)

# Routers — apply rate limit decorator to login at the router level
app.include_router(auth_router.router)
app.include_router(shows_router.router)
app.include_router(list_router.router)
app.include_router(matchup_router.router)
app.include_router(public_router.router)


@app.get("/health")
async def health() -> dict:
    """Health check endpoint."""
    return {"status": "ok"}
