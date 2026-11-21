#!/usr/bin/env bash
# End-to-end gate (spec 001 AC-19, design §6): start the compose stack, run Playwright against
# it, and always tear the stack down (containers and the pgdata volume) afterwards.
# Runs from any working directory and exits non-zero on the first failing step (NFR-3).
# Needs Docker and pnpm on the host; Playwright's Chromium is installed on first run.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${repo_root}"

run_step() {
    local name="$1"
    shift
    echo
    echo "==> [e2e] ${name}: $*"
    "$@"
}

# Every compose command (`down` included) needs .env for the required POSTGRES_* variables.
# Create it from the template if missing, and remove it again on exit only if we created it.
created_env=false
if [[ ! -f .env ]]; then
    echo "==> [e2e] no .env found: copying .env.example to .env (removed again on exit)"
    cp .env.example .env
    created_env=true
fi

cleanup() {
    local exit_code=$?
    cd "${repo_root}"
    # Show what the stack was doing before it is removed, so a CI failure can be diagnosed.
    if [[ ${exit_code} -ne 0 ]]; then
        echo
        echo "==> [e2e] failed (exit ${exit_code}): compose status and recent logs"
        docker compose ps --all || true
        docker compose logs --no-color --tail=100 || true
    fi
    echo
    echo "==> [e2e] teardown: docker compose down -v --remove-orphans"
    docker compose down -v --remove-orphans || true
    if [[ "${created_env}" == true ]]; then
        rm -f .env
    fi
    exit "${exit_code}"
}
trap cleanup EXIT

# Playwright's base URL follows the published web port: WEB_PORT from the environment if set,
# otherwise from .env (as compose reads it), otherwise the compose default.
if [[ -z "${WEB_PORT:-}" ]]; then
    WEB_PORT="$(sed -n 's/^WEB_PORT=//p' .env | tail -n 1 | tr -d '\r"'"'"' ')"
fi
export WEB_PORT="${WEB_PORT:-3000}"
echo "==> [e2e] web port: ${WEB_PORT}"

run_step "stack" docker compose up -d --build --wait

# Run pnpm from inside frontend/, not with `--dir`: under corepack the pnpm version is chosen
# from the working directory's package.json, and the repo root has none.
cd "${repo_root}/frontend"
run_step "install" pnpm install --frozen-lockfile
run_step "browser" pnpm exec playwright install chromium
run_step "tests" pnpm test:e2e

echo
echo "==> [e2e] all steps passed"
