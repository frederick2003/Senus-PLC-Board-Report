"""Typed application settings, loaded once from the environment."""

from functools import lru_cache
from typing import Literal

from fastapi import Request
from pydantic import Field, PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["local", "test", "prod"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

ASYNC_POSTGRES_SCHEME = "postgresql+asyncpg"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    app_env: AppEnv
    database_url: PostgresDsn
    log_level: LogLevel = "INFO"
    log_json: bool = True
    db_ready_timeout_seconds: float = Field(default=2.0, gt=0)

    @field_validator("database_url")
    @classmethod
    def require_async_driver(cls, database_url: PostgresDsn) -> PostgresDsn:
        # The app uses async SQLAlchemy throughout; a sync DSN would only fail at first query.
        if database_url.scheme != ASYNC_POSTGRES_SCHEME:
            raise ValueError(f"DATABASE_URL must use the {ASYNC_POSTGRES_SCHEME} scheme")
        return database_url


@lru_cache
def load_settings() -> Settings:
    """Read settings from the environment once per process.

    Raises:
        pydantic.ValidationError: if a required variable is missing or invalid,
            so the process fails fast at startup instead of on first use.
    """
    return Settings()


def get_settings(request: Request) -> Settings:
    """Dependency: the settings the running app was built with."""
    settings: Settings = request.app.state.settings
    return settings
