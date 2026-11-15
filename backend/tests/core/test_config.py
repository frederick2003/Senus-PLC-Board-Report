from pathlib import Path

import pytest
from pydantic import PostgresDsn, ValidationError

from app.core.config import Settings, load_settings
from app.main import create_app

VALID_DATABASE_URL = "postgresql+asyncpg://u:p@localhost:5432/db"


@pytest.fixture(autouse=True)
def clear_settings_cache() -> None:
    load_settings.cache_clear()


def test_settings_rejects_missing_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError, match="database_url"):
        Settings(app_env="test", _env_file=None)


def test_settings_rejects_sync_postgres_driver() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+asyncpg"):
        Settings(
            app_env="test",
            database_url=PostgresDsn("postgresql://u:p@localhost/db"),
            _env_file=None,
        )


def test_create_app_fails_fast_when_environment_is_incomplete(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)  # no .env file to fall back on

    with pytest.raises(ValidationError):
        create_app()


def test_settings_reads_values_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("DATABASE_URL", VALID_DATABASE_URL)
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    settings = Settings(_env_file=None)

    assert settings.app_env == "local"
    assert settings.log_level == "DEBUG"
    assert str(settings.database_url) == VALID_DATABASE_URL
