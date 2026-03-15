"""Application configuration via pydantic-settings."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    tmdb_api_key: str = ""
    jwt_secret_key: str = "change_me_in_production"
    jwt_algorithm: str = "HS256"
    jwt_expire_days: int = 7

    database_url: str = "postgresql+asyncpg://tvtrak:tvtrak@localhost:5432/tvtrak"
    test_database_url: str = "postgresql+asyncpg://tvtrak:tvtrak@localhost:5432/tvtrak_test"

    environment: str = "development"

    # CORS origins — comma-separated in env
    cors_origins: str = "http://localhost:5173"

    @property
    def allowed_origins(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    tmdb_base_url: str = "https://api.themoviedb.org/3"
    tmdb_timeout_seconds: float = 10.0
    tmdb_cache_days: int = 7


settings = Settings()
