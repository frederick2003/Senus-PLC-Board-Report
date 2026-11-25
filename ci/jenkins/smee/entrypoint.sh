#!/bin/sh
# Starts the smee relay (spec 002 design §3) if ci/jenkins/.env sets SMEE_URL.
# Without it the relay stays idle instead of failing, so the stack still comes up without a
# smee channel (docs/runbooks/jenkins-github-app.md). Builds are then found only by the
# periodic scan or Scan Now, never by webhook (design §9). Since T4 the controller needs the
# GitHub App itself, so this no longer lets Jenkins start before the App exists.
set -eu

# The trailing "/?" is deliberate. smee-client 5 strips a trailing "/" from --target, and
# Jenkins answers /github-webhook with a redirect to /github-webhook/, which turns the POST
# into a GET that the GitHub plugin rejects ("Method POST required"). An empty query keeps the
# slash: the URL is no longer slash-terminated, and Jenkins still routes it to /github-webhook/.
target="http://controller:8080/github-webhook/?"

case "${SMEE_URL:-}" in
    "")
        echo "[smee] SMEE_URL is not set in ci/jenkins/.env: relay idle, no webhooks will reach Jenkins." >&2
        echo "[smee] Follow docs/runbooks/jenkins-github-app.md step 1, then: docker compose -f ci/jenkins/docker-compose.yml up -d smee" >&2
        exec sleep infinity
        ;;
    https://smee.io/*) ;;
    *)
        # Never echo the value: the channel URL is treated as a secret (ADR-0002).
        echo "[smee] SMEE_URL must start with https://smee.io/ (check ci/jenkins/.env)." >&2
        exit 1
        ;;
esac

# relay.mjs starts the client with a logger that redacts the channel URL (CWE-532).
export SMEE_TARGET="${target}"
exec node /app/relay.mjs
