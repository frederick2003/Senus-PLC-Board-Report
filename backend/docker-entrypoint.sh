#!/bin/sh
# Container entrypoint for the API (design §3.6).
# RUN_MIGRATIONS=false skips the migration step (prod runs migrations as a one-off ECS task).
set -eu

if [ "${RUN_MIGRATIONS:-true}" != "false" ]; then
    echo "docker-entrypoint: running alembic upgrade head" >&2
    alembic upgrade head
fi

# exec replaces the shell, so uvicorn is PID 1 and receives SIGTERM from `docker stop` directly.
# The access log is off because RequestContextMiddleware already logs one http_request line.
exec uvicorn --factory app.main:create_app \
    --host 0.0.0.0 \
    --port 8000 \
    --no-access-log
