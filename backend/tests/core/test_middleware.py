import json
import re

import pytest
from httpx import AsyncClient
from structlog.contextvars import get_contextvars, merge_contextvars
from structlog.testing import capture_logs

REQUEST_ID_HEADER = "X-Request-ID"
GENERATED_REQUEST_ID = re.compile(r"[0-9a-f]{32}")


async def test_request_id_is_echoed_when_provided(client: AsyncClient) -> None:
    response = await client.get("/health", headers={REQUEST_ID_HEADER: "board-report-123"})

    assert response.headers[REQUEST_ID_HEADER] == "board-report-123"


async def test_request_id_is_generated_when_absent(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert GENERATED_REQUEST_ID.fullmatch(response.headers[REQUEST_ID_HEADER])


@pytest.mark.parametrize(
    "invalid_request_id",
    ["has spaces", "semi;colon", "x" * 129],
    ids=["spaces", "punctuation", "too-long"],
)
async def test_invalid_request_id_is_replaced_with_generated_one(
    client: AsyncClient, invalid_request_id: str
) -> None:
    response = await client.get("/health", headers={REQUEST_ID_HEADER: invalid_request_id})

    assert GENERATED_REQUEST_ID.fullmatch(response.headers[REQUEST_ID_HEADER])


async def test_error_response_also_echoes_request_id(client: AsyncClient) -> None:
    response = await client.get("/does-not-exist", headers={REQUEST_ID_HEADER: "abc-1"})

    assert response.status_code == 404
    assert response.headers[REQUEST_ID_HEADER] == "abc-1"


async def test_request_log_line_has_request_context(client: AsyncClient) -> None:
    with capture_logs(processors=[merge_contextvars]) as captured:
        await client.get("/health", headers={REQUEST_ID_HEADER: "abc-123"})

    request_lines = [entry for entry in captured if entry["event"] == "http_request"]
    assert len(request_lines) == 1
    line = request_lines[0]
    assert line["request_id"] == "abc-123"
    assert line["path"] == "/health"
    assert line["method"] == "GET"
    assert line["status"] == 200
    assert line["duration_ms"] >= 0


async def test_request_id_is_unbound_after_the_request(client: AsyncClient) -> None:
    await client.get("/health", headers={REQUEST_ID_HEADER: "abc-123"})

    assert "request_id" not in get_contextvars()


async def test_request_log_line_is_rendered_as_json(
    client: AsyncClient, capsys: pytest.CaptureFixture[str]
) -> None:
    await client.get("/health", headers={REQUEST_ID_HEADER: "abc-123"})

    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    request_line = next(line for line in lines if line["event"] == "http_request")
    assert request_line["request_id"] == "abc-123"
    assert request_line["status"] == 200
    assert request_line["level"] == "info"
