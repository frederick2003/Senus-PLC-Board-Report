# Frontend gate stage image (spec 002 design §6.2). The Jenkinsfile's Frontend stage runs
# `ci/scripts/frontend-check.sh` in it. It has the same Node as `frontend/Dockerfile` (spec 001).
# Every tag is exact (NFR-2).
#
# docker-workflow starts stage containers as the agent's user (uid 1000), not as root, so pnpm
# is prepared here, at build time, into a world-readable COREPACK_HOME. PNPM_VERSION must match
# `packageManager` in frontend/package.json: on a mismatch corepack tries to download the other
# version at run time into a folder it can't write, and the gate fails at its first pnpm call.
# The pnpm store is set by the Jenkinsfile, on the agent_work volume, so it survives builds.
ARG NODE_IMAGE=node:24.22.3-trixie-slim

FROM ${NODE_IMAGE}

ARG PNPM_VERSION=10.10.0

ENV COREPACK_HOME=/opt/corepack \
    COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    NEXT_TELEMETRY_DISABLED=1

RUN set -eux; \
    corepack enable; \
    corepack prepare "pnpm@${PNPM_VERSION}" --activate; \
    test "$(pnpm --version)" = "${PNPM_VERSION}"; \
    chmod -R a+rX "${COREPACK_HOME}"

# Set after the build step, so `corepack prepare` above still runs with root's HOME.
ENV HOME=/tmp
