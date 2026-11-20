"""Async SQLAlchemy engine, session factory and the per-request session dependency."""

from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings


def build_engine(settings: Settings) -> AsyncEngine:
    # Creating the engine does not connect, so building an app never needs a live database.
    # pool_pre_ping replaces connections dropped while idle (e.g. after a Postgres restart).
    return create_async_engine(str(settings.database_url), pool_pre_ping=True)


def attach_database(app: FastAPI, settings: Settings) -> None:
    """Keep one engine and session factory per app on `app.state`, so test apps never share."""
    engine = build_engine(settings)
    app.state.db_engine = engine
    # expire_on_commit=False keeps loaded attributes usable after commit: in async code a
    # lazy refresh on attribute access would need an await the caller cannot make.
    app.state.db_sessionmaker = async_sessionmaker(engine, expire_on_commit=False)


async def dispose_database(app: FastAPI) -> None:
    """Close the app's pooled connections; called on shutdown."""
    engine: AsyncEngine = app.state.db_engine
    await engine.dispose()


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Dependency: one session per request, closed when the request is done."""
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.db_sessionmaker
    async with session_factory() as session:
        yield session
