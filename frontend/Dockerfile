# syntax=docker/dockerfile:1
# Frontend image: multi-stage, non-root, no dev dependencies (spec 001 AC-15, design §5).
# Base images are pinned to exact tags (NFR-2). Digests are not pinned yet: an exact tag is
# reproducible enough for local and CI use, and digest pinning (with automated bumps) is
# left to spec 002.
#
# The runtime stage only gets Next's standalone output: a traced server bundle with just the
# node_modules files the server imports, so no pnpm, corepack store or dev tooling ships.

ARG NODE_IMAGE=node:24.22.3-trixie-slim

# --- deps: install the locked dependencies (dev included, the build needs them) ------------
FROM ${NODE_IMAGE} AS deps

# Corepack ships with Node 24 and installs the pnpm version pinned in `packageManager`.
ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    PNPM_HOME=/pnpm \
    NEXT_TELEMETRY_DISABLED=1

RUN corepack enable

WORKDIR /app

# Dependencies first (only the manifest and lockfile), so source edits reuse this layer.
COPY package.json pnpm-lock.yaml ./
RUN --mount=type=cache,id=pnpm-store,target=/pnpm/store \
    pnpm install --frozen-lockfile --store-dir /pnpm/store

# --- build: compile the standalone server bundle (needs no runtime env, design §4.1) -------
FROM deps AS build

COPY . .
RUN pnpm build

# --- runtime: node + standalone bundle + static assets only ---------------------------------
FROM ${NODE_IMAGE} AS runtime

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000

# A dedicated system user, matching the backend (uid/gid 10001): no home directory and no
# login shell, unlike the base image's `node` user (uid 1000, /bin/bash, writable home), and
# a uid that cannot collide with a typical first host user on bind mounts.
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --home-dir /nonexistent \
        --shell /usr/sbin/nologin app

WORKDIR /app

# Owned by root and read-only to the app user: the server never needs to write here.
# There is no public/ directory yet; copy it here when one is added.
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static

USER app

EXPOSE 3000

# Same probe as the compose healthcheck (design §5); compose may override it. `/` checks the
# API but still returns 200 when it is unavailable, so this tracks the web server only.
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD ["node", "-e", "fetch('http://localhost:3000').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]

CMD ["node", "server.js"]
