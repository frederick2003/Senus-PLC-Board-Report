"""Domain exceptions and the handlers that map every error to the `ErrorOut` shape."""

from collections.abc import Mapping
from http import HTTPStatus
from typing import ClassVar

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.errors import ErrorOut

VALIDATION_ERROR_CODE = "validation_error"
FALLBACK_HTTP_ERROR_CODE = "http_error"
INTERNAL_ERROR_CODE = "internal_error"
INTERNAL_ERROR_DETAIL = "Internal server error"

logger = structlog.get_logger(__name__)


class DomainError(Exception):
    """Base for errors raised by services; one handler maps them all to HTTP."""

    status_code: ClassVar[int] = 400
    code: ClassVar[str] = "domain_error"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class DatabaseUnavailable(DomainError):
    status_code = 503
    code = "database_unavailable"


class UnsupportedFormat(DomainError):
    """The file's bytes are not a PDF, whatever its extension says (spec 004 AC-2)."""

    status_code = 415
    code = "unsupported_format"


class SourceHashMismatch(DomainError):
    """A source file's SHA-256 differs from the catalogue's (spec 004 AC-1)."""

    status_code = 422
    code = "source_hash_mismatch"


class SourceFileMissing(DomainError):
    status_code = 422
    code = "source_file_missing"


class CatalogInvalid(DomainError):
    status_code = 422
    code = "catalog_invalid"


def build_error_response(
    status_code: int, code: str, detail: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    error = ErrorOut(code=code, detail=detail)
    return JSONResponse(status_code=status_code, content=error.model_dump(), headers=headers)


def summarise_validation_errors(exc: RequestValidationError) -> str:
    """Join FastAPI's error list into one line, e.g. `query.limit: Field required`."""
    messages = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", ()))
        message = str(error.get("msg", "Invalid value"))
        messages.append(f"{location}: {message}" if location else message)
    return "; ".join(messages) or "Invalid request"


def code_for_http_status(status_code: int) -> str:
    """Map `404` to `not_found`, so framework errors get a stable, readable code."""
    try:
        phrase = HTTPStatus(status_code).phrase
    except ValueError:
        return FALLBACK_HTTP_ERROR_CODE
    return phrase.lower().replace(" ", "_").replace("-", "_")


async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
    return build_error_response(exc.status_code, exc.code, exc.detail)


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return build_error_response(422, VALIDATION_ERROR_CODE, summarise_validation_errors(exc))


async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    # Routing errors (404, 405) come from Starlette; without this they would be {"detail"} only.
    return build_error_response(
        exc.status_code, code_for_http_status(exc.status_code), str(exc.detail), exc.headers
    )


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # The real error is logged, never returned: it may contain internals or document text.
    logger.error("unhandled_exception", path=request.url.path, exc_info=exc)
    return build_error_response(500, INTERNAL_ERROR_CODE, INTERNAL_ERROR_DETAIL)


def register_exception_handlers(app: FastAPI) -> None:
    app.exception_handler(DomainError)(handle_domain_error)
    app.exception_handler(RequestValidationError)(handle_validation_error)
    app.exception_handler(StarletteHTTPException)(handle_http_exception)
    app.exception_handler(Exception)(handle_unexpected_error)
