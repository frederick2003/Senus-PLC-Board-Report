"""Database access for reference data: entities and periods."""

from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Entity, Period


async def upsert_entity(
    session: AsyncSession, entity_id: str, legal_name: str, registered_number: str | None
) -> bool:
    """Insert the entity, or update it if it differs. Returns whether anything changed."""
    entity = await session.get(Entity, entity_id)
    if entity is None:
        session.add(
            Entity(id=entity_id, legal_name=legal_name, registered_number=registered_number)
        )
        return True
    if (entity.legal_name, entity.registered_number) == (legal_name, registered_number):
        return False
    entity.legal_name = legal_name
    entity.registered_number = registered_number
    return True


async def upsert_period(
    session: AsyncSession, period_id: str, start_date: date, end_date: date
) -> bool:
    """Insert the period, or update its dates if they differ. Returns whether anything changed."""
    period = await session.get(Period, period_id)
    if period is None:
        session.add(Period(id=period_id, start_date=start_date, end_date=end_date))
        return True
    if (period.start_date, period.end_date) == (start_date, end_date):
        return False
    period.start_date = start_date
    period.end_date = end_date
    return True
