"""Readiness rules: the API is ready when the database answers in time."""

import asyncio

import structlog
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DatabaseUnavailable
from app.repositories.health_repository import ping_database
from app.schemas.health import ReadinessOut

logger = structlog.get_logger(__name__)


async def check_readiness(session: AsyncSession, timeout_seconds: float) -> ReadinessOut:
    """Ping the database within a time limit.

    Args:
        session: The request's database session.
        timeout_seconds: How long to wait before declaring the database unavailable,
            so a hung database cannot stall the probe.

    Raises:
        DatabaseUnavailable: if the ping times out or fails. The detail names only the
            failure type, because driver messages can contain the host, user or DSN.
    """
    try:
        async with asyncio.timeout(timeout_seconds):
            await ping_database(session)
    except TimeoutError as exc:
        logger.warning("database_unready", reason="timeout", timeout_seconds=timeout_seconds)
        raise DatabaseUnavailable(f"Database did not answer within {timeout_seconds}s") from exc
    except (OSError, SQLAlchemyError) as exc:
        error_type = type(exc).__name__
        logger.warning("database_unready", reason="error", error_type=error_type)
        raise DatabaseUnavailable(f"Database is unreachable ({error_type})") from exc
    return ReadinessOut(status="ready")
