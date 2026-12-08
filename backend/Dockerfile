# syntax=docker/dockerfile:1
# Backend image: multi-stage, non-root, no dev dependencies (spec 001 AC-15, design §5).
# Base images are pinned to exact tags (NFR-2). Digests are not pinned yet: an exact tag is
# reproducible enough for local and CI use, and digest pinning (with automated bumps) is
# left to spec 002.
#
# Both stages use the same Python base, so the venv's interpreter symlinks
# (/usr/local/bin/python3.12) resolve identically when the venv is copied across.

ARG PYTHON_IMAGE=python:3.12.16-slim-trixie
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.7

FROM ${UV_IMAGE} AS uv

# --- builder: resolve and install the locked runtime dependencies into /app/.venv ----------
FROM ${PYTHON_IMAGE} AS builder

COPY --from=uv /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app

# Dependencies first (only the lockfile and project metadata), so source edits reuse this layer.
COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# Then the project itself. It is installed in editable mode, so the venv points at /app/src,
# which the runtime stage copies to the same path.
COPY README.md alembic.ini ./
COPY src ./src
COPY migrations ./migrations
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# --- runtime: interpreter + venv + app code only (no uv, no dev tools) ----------------------
FROM ${PYTHON_IMAGE} AS runtime

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --home-dir /app app

WORKDIR /app

# Owned by root and read-only to the app user: the process never needs to write here.
COPY --from=builder /app/.venv ./.venv
COPY --from=builder /app/src ./src
COPY alembic.ini ./
COPY migrations ./migrations
COPY --chmod=0755 docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

# The one writable path: the local document store (DOCUMENT_STORE=local, spec 004 AC-1).
# Compose mounts a named volume here; an empty named volume copies this directory's owner,
# so the app user can write to it.
RUN mkdir -p /app/var/documents && chown app:app /app/var/documents

USER app

EXPOSE 8000

# Same probe as the compose healthcheck (design §5); compose may override it.
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)"]

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
