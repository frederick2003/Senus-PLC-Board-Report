"""Database access for health checks."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

PING_STATEMENT = text("SELECT 1")


async def ping_database(session: AsyncSession) -> None:
    """Run a trivial query; raises if the database cannot be reached."""
    await session.execute(PING_STATEMENT)
