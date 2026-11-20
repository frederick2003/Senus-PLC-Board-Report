from fastapi import APIRouter

from app.core.deps import AppSettings, DbSession
from app.schemas.errors import ErrorOut
from app.schemas.health import HealthOut, ReadinessOut
from app.services.health_service import check_readiness

router = APIRouter(prefix="/health", tags=["health"])


@router.get(
    "",
    summary="Liveness probe",
    description="Reports that the process is up. Never touches the database.",
    response_model=HealthOut,
)
async def read_liveness() -> HealthOut:
    return HealthOut(status="ok")


@router.get(
    "/ready",
    summary="Readiness probe",
    description="Reports that the database answers `SELECT 1` within the configured timeout.",
    response_model=ReadinessOut,
    responses={503: {"model": ErrorOut, "description": "Database unavailable"}},
)
async def read_readiness(session: DbSession, settings: AppSettings) -> ReadinessOut:
    return await check_readiness(session, settings.db_ready_timeout_seconds)
