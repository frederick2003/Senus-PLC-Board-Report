import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import NoReturn

import pytest
from alembic import command
from alembic.config import Config
from docker.errors import DockerException
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import PostgresDsn
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool
from testcontainers.community.postgres import PostgresContainer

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


# --- Integration fixtures --------------------------------------------------------------------
# Only tests marked `integration` request these, so `pytest -m "not integration"` never starts
# Docker. A plain `pytest` runs everything, and a missing Docker daemon fails those tests loudly
# rather than skipping them (design §8).

BACKEND_DIR = Path(__file__).resolve().parent.parent
POSTGRES_IMAGE = "pgvector/pgvector:pg16"
DOCKER_UNAVAILABLE_MESSAGE = (
    "Integration tests need Docker (testcontainers starts {image}), but Docker is not "
    "reachable: {error}. Start Docker Desktop (or mount the Docker socket in CI), or run "
    '`uv run pytest -m "not integration"` for the unit tests only.'
)


def build_alembic_config(database_url: str) -> Config:
    """Alembic config for `alembic.ini`, pointed at `database_url` instead of DATABASE_URL."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    # Config values go through ConfigParser interpolation, so a literal % must be doubled.
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def postgres_container() -> Iterator[PostgresContainer]:
    """One throwaway pgvector Postgres for the whole session, stopped at session end."""
    try:
        # The constructor already connects to the Docker daemon, so it belongs in the try.
        container = PostgresContainer(POSTGRES_IMAGE, driver="asyncpg")
        container.start()
    except DockerException as error:
        pytest.fail(
            DOCKER_UNAVAILABLE_MESSAGE.format(image=POSTGRES_IMAGE, error=error), pytrace=False
        )
    try:
        yield container
    finally:
        container.stop()


@pytest.fixture(scope="session")
def migrated_database_url(postgres_container: PostgresContainer) -> str:
    """The container's default database, upgraded to the latest migration once per session.

    Sync on purpose: migrations/env.py calls asyncio.run(), which cannot run inside the
    event loop that async tests use.
    """
    database_url = postgres_container.get_connection_url()
    command.upgrade(build_alembic_config(database_url), "head")
    return database_url


async def run_autocommit_statement(server_url: str, statement: str) -> None:
    # CREATE/DROP DATABASE cannot run inside a transaction block.
    engine = create_async_engine(server_url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            await connection.execute(text(statement))
    finally:
        await engine.dispose()


@pytest.fixture
async def empty_database_url(postgres_container: PostgresContainer) -> AsyncIterator[str]:
    """A fresh, unmigrated database in the shared container, dropped after the test.

    Migration tests upgrade and downgrade freely here without disturbing the session's
    migrated database that other integration tests rely on.
    """
    server_url = postgres_container.get_connection_url()
    database_name = f"migrations_{uuid.uuid4().hex}"
    await run_autocommit_statement(server_url, f'CREATE DATABASE "{database_name}"')
    try:
        yield make_url(server_url).set(database=database_name).render_as_string(hide_password=False)
    finally:
        await run_autocommit_statement(server_url, f'DROP DATABASE "{database_name}" WITH (FORCE)')


@pytest.fixture
def empty_database_alembic_config(empty_database_url: str) -> Config:
    return build_alembic_config(empty_database_url)
