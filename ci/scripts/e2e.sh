#!/usr/bin/env bash
# End-to-end gate (spec 001 AC-19, design §6): start the compose stack, run Playwright against
# it, and always tear the stack down (containers and the pgdata volume) afterwards.
# Runs from any working directory and exits non-zero on the first failing step (NFR-3).
# Needs Docker and pnpm on the host; Playwright's Chromium is installed on first run.
#
# CI mode (spec 002 design §6.3), switched on by E2E_NETWORK_ATTACH=true, for running inside a
# container (the Jenkins E2E stage) on a Docker engine it shares with others:
# - The stack runs as compose project `senus-e2e`, with ci/e2e/compose.ci.yml removing its host
#   ports, so it never touches a developer's local `senus` stack or its ports.
# - This container joins the stack's network and Playwright reaches `web` by service name.
#   Its own ID comes from $HOSTNAME, which Docker sets to the container ID.
# Unset, the script behaves exactly as before: project `senus`, Playwright on 127.0.0.1.
#
# `e2e.sh teardown` (CI mode only) removes the `senus-e2e` stack (disconnect, then `down`) and
# exits 0. The Jenkinsfile runs it from the E2E stage's `post { always }`: an aborted or timed-out
# build kills this script before its EXIT trap can run, which left the whole stack behind (found
# in T7). With nothing to remove it is a no-op. A CI run also removes any stack left by a build
# that died where `post` couldn't run (a controller or agent crash) before starting its own.
set -euo pipefail

mode="${1:-run}"
if [[ "${mode}" != run && "${mode}" != teardown ]]; then
    echo "usage: $0 [teardown]   (teardown: CI mode only, removes the senus-e2e stack)" >&2
    exit 2
fi
# Locally, a teardown would `down -v` the developer's own `senus` stack and its database.
if [[ "${mode}" == teardown && "${E2E_NETWORK_ATTACH:-false}" != true ]]; then
    echo "==> [e2e] teardown is for CI mode (E2E_NETWORK_ATTACH=true) only: locally it would delete" \
        "the 'senus' stack's database. Use 'docker compose down -v' if that is what you want." >&2
    exit 2
fi

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${repo_root}"

run_step() {
    local name="$1"
    shift
    echo
    echo "==> [e2e] ${name}: $*"
    "$@"
}

network_attach="${E2E_NETWORK_ATTACH:-false}"
project=senus
compose=(docker compose)
down_args=(down -v --remove-orphans)
stack_network=""
if [[ "${network_attach}" == true ]]; then
    project=senus-e2e
    compose=(docker compose -p "${project}" -f docker-compose.yml -f ci/e2e/compose.ci.yml)
    # Also remove the stack's own built images, or every CI build leaves the last ones dangling
    # on the shared engine. The build cache is separate, so the next build is still warm.
    down_args+=(--rmi local)
    stack_network="senus-e2e_default"
    # Fail before anything starts if this isn't a container the engine knows.
    if ! docker inspect --type container "${HOSTNAME:-}" > /dev/null 2>&1; then
        echo "==> [e2e] E2E_NETWORK_ATTACH=true, but \$HOSTNAME ('${HOSTNAME:-}') is not a container" \
            "on this Docker engine: CI mode must run inside a container that can reach the Docker socket" >&2
        exit 1
    fi
    echo "==> [e2e] CI mode: project senus-e2e, no host ports, attaching container ${HOSTNAME}"
fi

# Every compose command (`down` included) needs .env for the required POSTGRES_* variables.
# Create it from the template if missing, and remove it again on exit only if we created it.
created_env=false
if [[ ! -f .env ]]; then
    echo "==> [e2e] no .env found: copying .env.example to .env (removed again on exit)"
    cp .env.example .env
    created_env=true
fi

# Prints whatever is left of the stack (container, volume and, in CI mode, network IDs), so a
# `down` that failed is caught instead of discarded. Empty output means the stack is gone. Returns
# non-zero if Docker can't be asked (an unreachable engine would otherwise look like an empty
# stack), and callers treat that as a failed check.
stack_leftovers() {
    docker ps -aq --filter "label=com.docker.compose.project=${project}" || return 1
    docker volume ls -q --filter "label=com.docker.compose.project=${project}" || return 1
    if [[ -n "${stack_network}" ]]; then
        docker network ls -q --filter "name=^${stack_network}\$" || return 1
    fi
}

attached=false
cleanup() {
    local exit_code=$?
    cd "${repo_root}"
    # Show what the stack was doing before it is removed, so a CI failure can be diagnosed.
    if [[ ${exit_code} -ne 0 ]]; then
        echo
        echo "==> [e2e] failed (exit ${exit_code}): compose status and recent logs"
        "${compose[@]}" ps --all || true
        "${compose[@]}" logs --no-color --tail=100 || true
    fi
    # Leave the network first: `down` can't remove a network that still has this container on it.
    # Skipped when the network is already gone (teardown mode after a normal run), so the log
    # shows no misleading "network not found" error.
    if [[ "${attached}" == true ]] && docker network inspect "${stack_network}" > /dev/null 2>&1; then
        echo
        echo "==> [e2e] teardown: docker network disconnect ${stack_network} ${HOSTNAME}"
        docker network disconnect "${stack_network}" "${HOSTNAME}" || true
    fi
    echo
    echo "==> [e2e] teardown: ${compose[*]} ${down_args[*]}"
    "${compose[@]}" "${down_args[@]}" || true
    # A failed teardown must not pass: it fails a run whose tests passed, and keeps the exit code
    # of one that already failed. With no stack to remove, there is nothing left and this passes.
    local leftovers teardown_ok=true
    if ! leftovers="$(stack_leftovers)"; then
        echo "==> [e2e] teardown unverified: couldn't list project ${project}'s resources" \
            "(is Docker reachable?)" >&2
        teardown_ok=false
    elif [[ -n "${leftovers}" ]]; then
        echo "==> [e2e] teardown failed: project ${project} still has" \
            "$(echo "${leftovers}" | wc -l) container(s), volume(s) or network(s): ${leftovers//$'\n'/ }" >&2
        teardown_ok=false
    fi
    if [[ "${teardown_ok}" == false && ${exit_code} -eq 0 ]]; then
        exit_code=1
    fi
    if [[ "${created_env}" == true ]]; then
        rm -f .env
    fi
    exit "${exit_code}"
}
trap cleanup EXIT

if [[ "${mode}" == teardown ]]; then
    # The aborted run may have attached this container; `disconnect` is a no-op otherwise.
    attached="${network_attach}"
    echo "==> [e2e] teardown only"
    exit 0
fi

if [[ "${network_attach}" == true ]]; then
    # A stack left by a build that died without running `post` must not be reused: stale
    # containers and database. Tolerate failure, because of the case below.
    run_step "clean" "${compose[@]}" "${down_args[@]}" || true
    # If that build's agent died, its stage container may still be running and attached, which
    # keeps `down` (now and in every later run) from removing the network. Under the e2e-stack
    # lock only this build attaches, and the stack's own containers are gone, so anything still
    # attached is stale: disconnect it (never stop it) and remove the network.
    if docker network inspect "${stack_network}" > /dev/null 2>&1; then
        for stale in $(docker network inspect -f '{{range .Containers}}{{.Name}} {{end}}' "${stack_network}"); do
            run_step "clean" docker network disconnect --force "${stack_network}" "${stale}" || true
        done
        run_step "clean" docker network rm "${stack_network}" || true
    fi
    # Don't start on top of anything that couldn't be removed, or that couldn't be checked.
    if ! leftovers="$(stack_leftovers)"; then
        echo "==> [e2e] clean unverified: couldn't list project ${project}'s resources" \
            "(is Docker reachable?)" >&2
        exit 1
    fi
    if [[ -n "${leftovers}" ]]; then
        echo "==> [e2e] clean failed: the previous ${project} stack couldn't be removed:" \
            "${leftovers//$'\n'/ }" >&2
        exit 1
    fi
fi

run_step "stack" "${compose[@]}" up -d --build --wait

if [[ "${network_attach}" == true ]]; then
    run_step "attach" docker network connect "${stack_network}" "${HOSTNAME}"
    attached=true
    export PLAYWRIGHT_BASE_URL="http://web:3000"
else
    # Playwright's base URL follows the published web port: WEB_PORT from the environment if
    # set, otherwise from .env (as compose reads it), otherwise the compose default.
    if [[ -z "${WEB_PORT:-}" ]]; then
        WEB_PORT="$(sed -n 's/^WEB_PORT=//p' .env | tail -n 1 | tr -d '\r"'"'"' ')"
    fi
    export WEB_PORT="${WEB_PORT:-3000}"
    export PLAYWRIGHT_BASE_URL="${PLAYWRIGHT_BASE_URL:-http://127.0.0.1:${WEB_PORT}}"
fi
echo "==> [e2e] Playwright base URL: ${PLAYWRIGHT_BASE_URL}"

# Run pnpm from inside frontend/, not with `--dir`: under corepack the pnpm version is chosen
# from the working directory's package.json, and the repo root has none.
cd "${repo_root}/frontend"
run_step "install" pnpm install --frozen-lockfile
run_step "browser" pnpm exec playwright install chromium
run_step "tests" pnpm test:e2e

echo
echo "==> [e2e] all steps passed"
