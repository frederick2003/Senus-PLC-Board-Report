from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings
from app.main import create_app


def test_create_app_builds_engine_from_settings_without_connecting(
    test_settings: Settings,
) -> None:
    app = create_app(test_settings)

    engine: AsyncEngine = app.state.db_engine
    assert engine.url.render_as_string(hide_password=False) == str(test_settings.database_url)


def test_each_app_gets_its_own_engine(test_settings: Settings) -> None:
    first_app = create_app(test_settings)
    second_app = create_app(test_settings)

    assert first_app.state.db_engine is not second_app.state.db_engine


async def test_lifespan_starts_and_stops_without_database(app: FastAPI) -> None:
    # The URL is unreachable: startup and shutdown (engine disposal) must not need a live DB.
    async with app.router.lifespan_context(app):
        pass
