# Backend gate stage image (spec 002 design §6.2). The Jenkinsfile's Backend stage runs
# `ci/scripts/backend-check.sh` in it. It has the same Python and uv as `backend/Dockerfile`
# (spec 001), so the gate runs on the interpreter the API ships with. Every tag is exact (NFR-2).
#
# docker-workflow starts stage containers as the agent's user (uid 1000), which has no passwd
# entry here, so HOME points somewhere writable. The uv cache is set by the Jenkinsfile, on
# the agent_work volume, so it survives between builds.
ARG PYTHON_IMAGE=python:3.12.16-slim-trixie
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.7

FROM ${UV_IMAGE} AS uv

FROM ${PYTHON_IMAGE}

COPY --from=uv /uv /usr/local/bin/uv

# UV_LINK_MODE=copy: the cache (agent_work volume) and the venv (workspace) may not support
# hardlinks between them, and uv would warn on every install.
ENV HOME=/tmp \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1
