from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import PostgresDsn

from app.core.config import Settings
from app.main import create_app

# Deliberately unreachable: unit tests must not depend on a running database.
UNREACHABLE_DATABASE_URL = PostgresDsn("postgresql+asyncpg://test:test@127.0.0.1:1/unreachable")


@pytest.fixture
def test_settings() -> Settings:
    return Settings(app_env="test", database_url=UNREACHABLE_DATABASE_URL, _env_file=None)


@pytest.fixture
def app(test_settings: Settings) -> FastAPI:
    return create_app(test_settings)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
