import asyncio

import pytest
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration


async def upgrade_database(config: Config, revision: str) -> None:
    # env.py calls asyncio.run(), which cannot nest in the test's running loop: use a thread.
    await asyncio.to_thread(command.upgrade, config, revision)


async def downgrade_database(config: Config, revision: str) -> None:
    await asyncio.to_thread(command.downgrade, config, revision)


def read_head_revision(config: Config) -> str | None:
    return ScriptDirectory.from_config(config).get_current_head()


def read_applied_revisions_sync(connection: Connection) -> tuple[str, ...]:
    return MigrationContext.configure(connection).get_current_heads()


async def read_applied_revisions(connection: AsyncConnection) -> tuple[str, ...]:
    return await connection.run_sync(read_applied_revisions_sync)


async def is_vector_extension_installed(connection: AsyncConnection) -> bool:
    installed = await connection.scalar(
        text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
    )
    return bool(installed)


async def fetch_applied_revisions(database_url: str) -> tuple[str, ...]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            return await read_applied_revisions(connection)
    finally:
        await engine.dispose()


async def fetch_is_vector_extension_installed(database_url: str) -> bool:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            return await is_vector_extension_installed(connection)
    finally:
        await engine.dispose()


async def test_migrations_upgrade_and_downgrade_cleanly(
    empty_database_url: str, empty_database_alembic_config: Config
) -> None:
    head_revision = read_head_revision(empty_database_alembic_config)
    assert head_revision is not None
    assert await fetch_applied_revisions(empty_database_url) == ()

    await upgrade_database(empty_database_alembic_config, "head")
    assert await fetch_applied_revisions(empty_database_url) == (head_revision,)

    await downgrade_database(empty_database_alembic_config, "base")
    assert await fetch_applied_revisions(empty_database_url) == ()

    # A second upgrade proves the downgrade left nothing behind that blocks re-applying.
    await upgrade_database(empty_database_alembic_config, "head")
    assert await fetch_applied_revisions(empty_database_url) == (head_revision,)


async def test_vector_extension_enabled_after_upgrade(
    empty_database_url: str, empty_database_alembic_config: Config
) -> None:
    assert not await fetch_is_vector_extension_installed(empty_database_url)

    await upgrade_database(empty_database_alembic_config, "head")
    assert await fetch_is_vector_extension_installed(empty_database_url)

    await downgrade_database(empty_database_alembic_config, "base")
    assert not await fetch_is_vector_extension_installed(empty_database_url)
