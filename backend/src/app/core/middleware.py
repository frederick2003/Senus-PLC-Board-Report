"""Pure ASGI request-context middleware: request IDs and one structured log line per request."""

import re
import time
import uuid

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER = "X-Request-ID"
# Client-supplied IDs end up in logs and headers, so only short, plain values are trusted.
VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9-]{1,128}")
# Logged when the app raises before sending a response; ServerErrorMiddleware then sends 500.
UNHANDLED_ERROR_STATUS = 500

logger = structlog.get_logger(__name__)


def resolve_request_id(candidate: str | None) -> str:
    if candidate is not None and VALID_REQUEST_ID.fullmatch(candidate):
        return candidate
    return uuid.uuid4().hex


class RequestContextMiddleware:
    """Binds `request_id` for the request's logs, echoes it, and logs one `http_request` line.

    Pure ASGI rather than `BaseHTTPMiddleware`, which runs the app in a separate task
    (so contextvars bound here can leak or go missing) and buffers streaming responses.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = resolve_request_id(Headers(scope=scope).get(REQUEST_ID_HEADER))
        response_status = UNHANDLED_ERROR_STATUS
        started_at = time.perf_counter()

        async def send_with_request_id(message: Message) -> None:
            nonlocal response_status
            if message["type"] == "http.response.start":
                response_status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        with structlog.contextvars.bound_contextvars(request_id=request_id):
            try:
                await self.app(scope, receive, send_with_request_id)
            finally:
                logger.info(
                    "http_request",
                    path=scope["path"],
                    method=scope["method"],
                    status=response_status,
                    duration_ms=round((time.perf_counter() - started_at) * 1000, 2),
                )
