from collections.abc import AsyncIterator

import pytest
from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient
from structlog.contextvars import merge_contextvars
from structlog.testing import capture_logs

from app.core.exceptions import DatabaseUnavailable, DomainError
from app.schemas.health import HealthOut


class ReportNotFound(DomainError):
    status_code = 404
    code = "report_not_found"


# Test-only routes: production has no route that takes input or raises yet.
error_router = APIRouter(prefix="/test-errors")


@error_router.get("/domain", response_model=HealthOut)
async def raise_domain_error() -> HealthOut:
    raise ReportNotFound("Report FY2025 does not exist")


@error_router.get("/database", response_model=HealthOut)
async def raise_database_unavailable() -> HealthOut:
    raise DatabaseUnavailable("Database did not answer within 2.0s")


@error_router.get("/validated", response_model=HealthOut)
async def read_with_required_limit(limit: int) -> HealthOut:
    return HealthOut(status="ok")


@error_router.get("/crash", response_model=HealthOut)
async def raise_unexpected_error() -> HealthOut:
    raise RuntimeError("secret internals")


@pytest.fixture
def app_with_test_routes(app: FastAPI) -> FastAPI:
    app.include_router(error_router)
    return app


@pytest.fixture
async def error_client(app_with_test_routes: FastAPI) -> AsyncIterator[AsyncClient]:
    # The app's own 500 response is under test, so don't re-raise into the test.
    transport = ASGITransport(app=app_with_test_routes, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_domain_error_maps_to_its_status_and_error_shape(error_client: AsyncClient) -> None:
    response = await error_client.get("/test-errors/domain")

    assert response.status_code == 404
    assert response.json() == {
        "code": "report_not_found",
        "detail": "Report FY2025 does not exist",
    }


async def test_database_unavailable_maps_to_503(error_client: AsyncClient) -> None:
    response = await error_client.get("/test-errors/database")

    assert response.status_code == 503
    assert response.json() == {
        "code": "database_unavailable",
        "detail": "Database did not answer within 2.0s",
    }


async def test_validation_error_uses_error_shape(error_client: AsyncClient) -> None:
    response = await error_client.get("/test-errors/validated", params={"limit": "many"})

    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"code", "detail"}
    assert body["code"] == "validation_error"
    assert body["detail"].startswith("query.limit: ")


async def test_validation_error_lists_every_invalid_field(error_client: AsyncClient) -> None:
    response = await error_client.get("/test-errors/validated")

    assert response.json() == {"code": "validation_error", "detail": "query.limit: Field required"}


async def test_unknown_route_uses_error_shape(error_client: AsyncClient) -> None:
    response = await error_client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "detail": "Not Found"}


async def test_unexpected_error_returns_500_without_internals(error_client: AsyncClient) -> None:
    response = await error_client.get("/test-errors/crash")

    assert response.status_code == 500
    assert response.json() == {"code": "internal_error", "detail": "Internal server error"}


async def test_unexpected_error_is_logged_as_500_request(error_client: AsyncClient) -> None:
    # The route raises before any response start is sent; the request line must still say 500.
    with capture_logs(processors=[merge_contextvars]) as captured:
        await error_client.get("/test-errors/crash", headers={"X-Request-ID": "crash-1"})

    request_line = next(entry for entry in captured if entry["event"] == "http_request")
    assert request_line["status"] == 500
    assert request_line["request_id"] == "crash-1"
