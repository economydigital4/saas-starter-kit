"""Application configuration.

Settings are read from environment variables (and an optional ``.env`` file)
so the same image can be promoted across environments without code changes.
Sensible, development-friendly defaults are provided for every value, but the
JWT signing secret **must** be overridden in production.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="",
        extra="ignore",
    )

    # --- General ---------------------------------------------------------
    app_name: str = Field(default="SaaS Starter Kit")
    environment: str = Field(default="development")
    debug: bool = Field(default=False)

    # --- Database --------------------------------------------------------
    # A synchronous SQLAlchemy URL. Defaults to a local SQLite file so the
    # project runs with zero external dependencies; point this at Postgres in
    # production (e.g. ``postgresql+psycopg://user:pass@host/db``).
    database_url: str = Field(default="sqlite:///./saas.db")

    # --- Security / JWT --------------------------------------------------
    jwt_secret: str = Field(
        default="dev-only-insecure-secret-change-me",
        description="HMAC signing secret for access tokens.",
    )
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=60 * 24)  # 24 hours

    # --- CORS ------------------------------------------------------------
    # Comma-separated list of allowed origins for the browser SPA.
    cors_origins: str = Field(default="*")

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if raw == "*" or not raw:
            return ["*"]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance."""

    return Settings()
