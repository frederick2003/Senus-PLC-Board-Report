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

# uv's default link mode (hardlinks) is kept: the cache and the workspace's venv are both on
# the agent_work volume, so installs from a warm cache link rather than copy.
ENV HOME=/tmp \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONDONTWRITEBYTECODE=1
