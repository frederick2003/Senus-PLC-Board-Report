# E2E stage image (spec 002 design §6.2). The Jenkinsfile's E2E stage runs `ci/scripts/e2e.sh`
# in it: the script starts the compose stack through the host's Docker engine, then runs
# Playwright from this container against it. The base image and every tool are pinned exactly
# (NFR-2). Debian's own packages (ca-certificates, curl and the Chromium libraries that
# Playwright's install-deps picks) follow the pinned base's apt repo, as in the agent image.
#
# - Node and pnpm: the same as the frontend stage image (and frontend/Dockerfile).
# - The Docker CLI with buildx and compose: the same packages as the Jenkins agent image, so the
#   client matches the host engine (28.4).
# - Chromium's system libraries, from Playwright's own list for PLAYWRIGHT_VERSION. The browser
#   binary isn't baked in: e2e.sh installs it into PLAYWRIGHT_BROWSERS_PATH, a cache on the
#   agent_work volume, so a fresh agent works with no extra step (AC-14).
#
# PNPM_VERSION and PLAYWRIGHT_VERSION must match frontend/package.json (`packageManager` and
# `@playwright/test`). A pnpm mismatch fails at the first pnpm call; a Playwright mismatch can
# leave a system library missing, and Chromium then fails to launch.
ARG NODE_IMAGE=node:24.22.3-trixie-slim

FROM ${NODE_IMAGE}

ARG PNPM_VERSION=10.10.0
ARG PLAYWRIGHT_VERSION=1.65.1
ARG DOCKER_CE_CLI_VERSION=5:28.4.0-1~debian.13~trixie
ARG DOCKER_BUILDX_VERSION=0.39.1-1~debian.13~trixie
ARG DOCKER_COMPOSE_VERSION=5.8.0-1~debian.13~trixie

ENV COREPACK_HOME=/opt/corepack \
    COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    NEXT_TELEMETRY_DISABLED=1

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates curl; \
    install -m 0755 -d /etc/apt/keyrings; \
    curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc; \
    chmod a+r /etc/apt/keyrings/docker.asc; \
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian trixie stable" \
        > /etc/apt/sources.list.d/docker.list; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        "docker-ce-cli=${DOCKER_CE_CLI_VERSION}" \
        "docker-buildx-plugin=${DOCKER_BUILDX_VERSION}" \
        "docker-compose-plugin=${DOCKER_COMPOSE_VERSION}"; \
    npm exec --yes "playwright@${PLAYWRIGHT_VERSION}" -- install-deps chromium; \
    rm -rf /var/lib/apt/lists/* /root/.npm

RUN set -eux; \
    corepack enable; \
    corepack prepare "pnpm@${PNPM_VERSION}" --activate; \
    test "$(pnpm --version)" = "${PNPM_VERSION}"; \
    chmod -R a+rX "${COREPACK_HOME}"

# Stage containers run as the agent's uid 1000, which has no writable HOME here (design §6.2).
ENV HOME=/tmp
