import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import PostgresDsn

from app.core.config import Settings
from app.main import create_app

pytestmark = pytest.mark.integration

READY_PING_BUDGET_SECONDS = 10.0


async def test_ready_returns_ready_when_database_reachable(migrated_database_url: str) -> None:
    # A real app on a real database: no dependency overrides, unlike the unit `app` fixture.
    # This test checks that a reachable database reports ready, not how fast. The app's 2 s ping
    # budget is overrun when CI shares a loaded Docker VM (SEN-44: 503 under 63% CPU stall), so
    # the test gives the ping a generous budget. The timeout path has its own tests.
    settings = Settings(
        app_env="test",
        database_url=PostgresDsn(migrated_database_url),
        db_ready_timeout_seconds=READY_PING_BUDGET_SECONDS,
        _env_file=None,
    )
    app = create_app(settings)

    # The lifespan context disposes of the app's engine, so no pooled connections outlive it.
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
