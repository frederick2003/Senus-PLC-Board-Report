from collections.abc import AsyncIterator
from typing import NoReturn

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import PostgresDsn

from app.core.config import Settings
from app.core.db import get_db_session
from app.main import create_app

# Deliberately unreachable: unit tests must not depend on a running database.
UNREACHABLE_DATABASE_URL = PostgresDsn("postgresql+asyncpg://test:test@127.0.0.1:1/unreachable")


async def fail_if_database_used() -> NoReturn:
    pytest.fail("unit test opened a database session; override get_db_session with a fake")


@pytest.fixture
def test_settings() -> Settings:
    return Settings(app_env="test", database_url=UNREACHABLE_DATABASE_URL, _env_file=None)


@pytest.fixture
def app(test_settings: Settings) -> FastAPI:
    app = create_app(test_settings)
    # Any route that asks for a session fails the test unless the test supplies its own fake.
    app.dependency_overrides[get_db_session] = fail_if_database_used
    return app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
