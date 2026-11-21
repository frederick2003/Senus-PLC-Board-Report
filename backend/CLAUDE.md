# Backend conventions (FastAPI)

These rules apply to code you write or change in this directory. Don't refactor untouched code unless asked. Where existing code conflicts with a rule, follow the local convention and mention the conflict in your reply. When writing, follow the rules without commentary.

## Project facts

- Python 3.12, managed with `uv`. Async SQLAlchemy 2.0 with `asyncpg`; migrations with Alembic.
- Work is not done until this passes cleanly:
  ```
  uv run ruff format . && uv run ruff check --fix . && uv run mypy --strict src tests && uv run pytest
  ```
  `pytest` includes the testcontainers integration tests, so Docker must be running; `-m "not integration"` skips them. CI runs `bash ci/scripts/backend-check.sh` (the same checks, with `ruff format --check`).
- Any change to an ORM model needs a migration: `uv run alembic revision --autogenerate -m "<what changed>"`. Review the generated file before keeping it.
- Layout:
  ```
  src/app/
    api/routes/     HTTP only: parse, call one service, return
    services/       business rules and orchestration
    repositories/   DB and external API access
    schemas/        Pydantic request/response models
    models/         SQLAlchemy ORM classes
    core/           settings, logging, security, exceptions
    llm/            provider interfaces, pipelines, prompts/
  tests/            mirrors src/app/
  ```

## 1. Layers

Handlers parse the request, call one service function and return the result. Business rules, queries and retries live in services and repositories, so they can be tested without HTTP and reused by background jobs.

## 2. Types and schemas

- Annotate every signature and return type. Mypy strict enforces this.
- Request and response shapes are separate Pydantic schemas (`UserCreate`, `UserOut`). The DB shape is the ORM class in `models/`, never a Pydantic schema. This stops internal fields such as password hashes from leaking into responses.
- Never pass `dict[str, Any]` between layers. Use a schema, dataclass or `TypedDict`.
- Use `Literal` or `StrEnum` for fixed sets of values. Use `NewType` only for IDs that are easy to mix up (`UserId`, `OrgId`), not for every string.
- Shared dependencies get `Annotated` aliases in `core/deps.py`:
  ```python
  DbSession = Annotated[AsyncSession, Depends(get_db_session)]
  CurrentUser = Annotated[User, Depends(get_current_user)]
  ```

## 3. Naming

- Functions are verbs (`fetch_user_by_email`). Booleans read as questions (`is_expired`, `has_access`).
- No `data`, `result`, `handle`, `process` or catch-all `utils.py`. Name things by what they hold.
- Magic values become enums or constants in the module that owns them.

## 4. Function shape

Keep functions small and single-purpose. If a function needs section comments, split it. Use guard clauses and early returns instead of nesting.

## 5. Dependency injection

DB sessions, auth, settings and service clients come in through `Depends`, so tests can swap them with `app.dependency_overrides` instead of patching.

## 6. Errors

Services raise domain exceptions from `core/exceptions.py`. One handler maps them to HTTP, so services stay transport-agnostic and the error shape stays the same everywhere:

```python
class DomainError(Exception):
    status_code: ClassVar[int] = 400
    code: ClassVar[str] = "domain_error"

class UserNotFound(DomainError):
    status_code = 404
    code = "user_not_found"

@app.exception_handler(DomainError)
async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "detail": str(exc)})
```

Don't raise `HTTPException` outside `api/`. Every error response has the shape `{"code", "detail"}`, which the frontend relies on.

## 7. Async

No blocking calls inside `async def`: no `requests`, no sync drivers, no heavy CPU work. Use `httpx.AsyncClient`, or `run_in_threadpool` for unavoidable blocking work. One blocking call stalls every request on the worker.

## 8. Database

- One session per request via `DbSession`. Repositories never commit. The service owns the transaction (`async with session.begin():`), so a multi-step operation succeeds or fails as a whole.
- List endpoints are paginated (`limit` capped, plus `cursor` or `offset`). No unbounded queries.

## 9. Security

- Every non-public route depends on `CurrentUser`. Check authorisation, not only authentication, in the service: "can this user touch this resource".
- Never log secrets, tokens or full LLM prompts that contain user data.

## 10. Docs and comments

- Comment why, not what, e.g. why a retry or a workaround exists.
- Google-style docstrings on public service functions whose behaviour isn't obvious from the name.
- Routes set `summary=`, `response_model=` and `responses=` for documented error codes. The frontend generates its types from this OpenAPI schema, so accuracy matters.

## 11. Config and logging

- One typed `Settings` class (`pydantic-settings`) in `core/config.py`, injected via `Depends(get_settings)`. No `os.getenv`.
- Structured logging (`structlog`) with consistent keys: `event`, `user_id`, `request_id`, `duration_ms`. No `print`.

## 12. Tests

- Names describe behaviour: `test_create_summary_rejects_empty_text`.
- Fixtures for setup, Arrange / Act / Assert layout.
- Override dependencies instead of patching internals. Tests never call a real LLM provider; use the fake provider (see 13).

## 13. LLM and agent code

- Prompts live in `llm/prompts/` as files or module constants, never as f-strings inside logic, so they can be reviewed and versioned on their own.
- Structured outputs are parsed into Pydantic models. Treat a validation failure as a normal, handled error.
- Each provider sits behind a `Protocol`, so pipelines read as named stages and tests can use a deterministic fake:
  ```python
  class LLMClient(Protocol):
      async def complete(self, prompt: str, *, schema: type[T]) -> T: ...
  ```
- Every provider call sets a timeout, uses bounded retries with backoff on rate limits and 5xx errors only, and logs `model`, `input_tokens`, `output_tokens` and `duration_ms`.

## Review mode

When asked to review:

- Review only the changed code unless told otherwise.
- Order findings by severity: bugs and security first, then correctness risks, then readability.
- For each finding, cite file and line, name the rule section, and give a short before/after.
- Say plainly if there is nothing significant to fix.
