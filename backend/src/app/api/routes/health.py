from fastapi import APIRouter

from app.schemas.health import HealthOut

router = APIRouter(prefix="/health", tags=["health"])


@router.get(
    "",
    summary="Liveness probe",
    description="Reports that the process is up. Never touches the database.",
    response_model=HealthOut,
)
async def read_liveness() -> HealthOut:
    return HealthOut(status="ok")
