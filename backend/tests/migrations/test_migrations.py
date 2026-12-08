import asyncio

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

from app.models import Base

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


EXTRACTION_TABLES = frozenset(
    {
        "entities",
        "periods",
        "documents",
        "document_pages",
        "extraction_runs",
        "facts",
        "findings",
    }
)
# The constraints spec 004 Design §2 names, by the naming convention in app.models.base.
EXTRACTION_CONSTRAINTS = frozenset(
    {
        "pk_document_pages",
        "ck_extraction_runs_status",
        "ck_facts_line_item_not_other",
        "ck_facts_unit",
        "ck_facts_basis",
        "uq_extraction_runs_id_document_id",
        "fk_facts_document_page_document_pages",
        "fk_facts_run_document_extraction_runs",
        "fk_findings_run_document_extraction_runs",
        "fk_document_pages_ocr_run_document_extraction_runs",
        "ck_document_pages_ocr_provenance",
        "ck_findings_status",
        "ck_findings_severity",
    }
)


async def fetch_public_tables(database_url: str) -> frozenset[str]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            rows = await connection.scalars(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            )
            return frozenset(rows)
    finally:
        await engine.dispose()


async def fetch_constraint_names(database_url: str) -> frozenset[str]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            rows = await connection.scalars(
                text(
                    "SELECT conname FROM pg_constraint c "
                    "JOIN pg_namespace n ON n.oid = c.connamespace WHERE n.nspname = 'public'"
                )
            )
            return frozenset(rows)
    finally:
        await engine.dispose()


async def fetch_preferred_fact_index_definition(database_url: str) -> str | None:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            definition = await connection.scalar(
                text("SELECT indexdef FROM pg_indexes WHERE indexname = 'uq_facts_preferred_key'")
            )
            return None if definition is None else str(definition)
    finally:
        await engine.dispose()


def diff_models_against_schema_sync(connection: Connection) -> list[object]:
    migration_context = MigrationContext.configure(connection)
    return list(compare_metadata(migration_context, Base.metadata))


async def diff_models_against_schema(database_url: str) -> list[object]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            return await connection.run_sync(diff_models_against_schema_sync)
    finally:
        await engine.dispose()


async def test_extraction_model_upgrade_creates_tables_and_constraints(
    empty_database_url: str, empty_database_alembic_config: Config
) -> None:
    await upgrade_database(empty_database_alembic_config, "head")

    assert await fetch_public_tables(empty_database_url) >= EXTRACTION_TABLES
    assert await fetch_constraint_names(empty_database_url) >= EXTRACTION_CONSTRAINTS
    index_definition = await fetch_preferred_fact_index_definition(empty_database_url)
    assert index_definition is not None
    assert "UNIQUE INDEX" in index_definition
    assert "(line_item, period_id, entity_id, basis) WHERE is_preferred" in index_definition


async def test_extraction_model_downgrade_to_0001_removes_tables(
    empty_database_url: str, empty_database_alembic_config: Config
) -> None:
    await upgrade_database(empty_database_alembic_config, "head")

    await downgrade_database(empty_database_alembic_config, "0001")

    assert await fetch_applied_revisions(empty_database_url) == ("0001",)
    assert not EXTRACTION_TABLES & await fetch_public_tables(empty_database_url)
    assert await fetch_is_vector_extension_installed(empty_database_url)


async def test_orm_models_match_migrated_schema(
    empty_database_url: str, empty_database_alembic_config: Config
) -> None:
    await upgrade_database(empty_database_alembic_config, "head")

    # An empty diff means the migrations and the ORM models describe the same schema.
    assert await diff_models_against_schema(empty_database_url) == []
