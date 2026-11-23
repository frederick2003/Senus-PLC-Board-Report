# Jenkins build agent for spec 002 (design §3): the official SSH agent plus the Docker CLI.
# Builds run in stage containers on the HOST's Docker engine via the mounted socket
# (ADR-0002 §3); this image only needs the client side. Every version is exact (NFR-2).
FROM jenkins/ssh-agent:9.8.0-jdk21

# Docker client packages from Docker's apt repo, pinned. The CLI matches the host engine's
# minor version (28.4); buildx is needed by `agent { dockerfile }` image builds and compose by
# the e2e tooling (T7).
ARG DOCKER_CE_CLI_VERSION=5:28.4.0-1~debian.13~trixie
ARG DOCKER_BUILDX_VERSION=0.39.1-1~debian.13~trixie
ARG DOCKER_COMPOSE_VERSION=5.8.0-1~debian.13~trixie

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
    rm -rf /var/lib/apt/lists/*

COPY --chmod=0755 entrypoint.sh /usr/local/bin/senus-agent-entrypoint.sh
ENTRYPOINT ["/usr/local/bin/senus-agent-entrypoint.sh"]
