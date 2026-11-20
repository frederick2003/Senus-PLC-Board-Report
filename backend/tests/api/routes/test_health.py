import asyncio
import time

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import PostgresDsn
from sqlalchemy.exc import OperationalError
from sqlalchemy.sql import Executable

from app.core.config import Settings
from app.core.db import get_db_session

# A DSN with a recognisable password, so a leak into the response body is easy to spot.
LEAKY_DATABASE_URL = "postgresql+asyncpg://senus:s3cret-pw@db.internal:5432/senus"
TINY_READY_TIMEOUT_SECONDS = 0.05
HUNG_QUERY_SECONDS = 30.0
MAX_TIMEOUT_RESPONSE_SECONDS = 2.0


class FakeSession:
    """Stands in for `AsyncSession`: the readiness probe only calls `execute`."""

    def __init__(self, execute_error: BaseException | None = None, delay_seconds: float = 0.0):
        self.execute_error = execute_error
        self.delay_seconds = delay_seconds
        self.executed: list[Executable] = []

    async def execute(self, statement: Executable) -> None:
        self.executed.append(statement)
        await asyncio.sleep(self.delay_seconds)
        if self.execute_error is not None:
            raise self.execute_error


def use_fake_session(app: FastAPI, session: FakeSession) -> None:
    def provide_fake_session() -> FakeSession:
        return session

    app.dependency_overrides[get_db_session] = provide_fake_session


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        database_url=PostgresDsn(LEAKY_DATABASE_URL),
        db_ready_timeout_seconds=TINY_READY_TIMEOUT_SECONDS,
        _env_file=None,
    )


async def test_health_returns_ok_without_database(client: AsyncClient) -> None:
    # The app fixture fails any request that opens a session, so this proves liveness is DB-free.
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_ready_returns_ready_when_database_answers(app: FastAPI, client: AsyncClient) -> None:
    session = FakeSession()
    use_fake_session(app, session)

    response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    assert len(session.executed) == 1


@pytest.mark.parametrize(
    "execute_error",
    [
        OSError(f"connect to {LEAKY_DATABASE_URL} refused"),
        OperationalError("SELECT 1", {}, OSError(f"could not connect: {LEAKY_DATABASE_URL}")),
    ],
    ids=["os-error", "sqlalchemy-error"],
)
async def test_ready_returns_503_with_error_shape_when_database_unreachable(
    app: FastAPI, client: AsyncClient, execute_error: BaseException
) -> None:
    use_fake_session(app, FakeSession(execute_error=execute_error))

    response = await client.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body == {
        "code": "database_unavailable",
        "detail": f"Database is unreachable ({type(execute_error).__name__})",
    }
    assert "s3cret-pw" not in response.text
    assert "db.internal" not in response.text


async def test_ready_returns_503_when_database_does_not_answer_in_time(
    app: FastAPI, client: AsyncClient
) -> None:
    use_fake_session(app, FakeSession(delay_seconds=HUNG_QUERY_SECONDS))

    started_at = time.perf_counter()
    response = await client.get("/health/ready")
    elapsed_seconds = time.perf_counter() - started_at

    assert response.status_code == 503
    assert response.json() == {
        "code": "database_unavailable",
        "detail": f"Database did not answer within {TINY_READY_TIMEOUT_SECONDS}s",
    }
    assert elapsed_seconds < MAX_TIMEOUT_RESPONSE_SECONDS
