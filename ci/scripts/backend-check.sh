#!/usr/bin/env bash
# Backend quality gate (spec 001 AC-16, design §6): format, lint, types, tests.
# Runs from any working directory and exits non-zero on the first failing step (NFR-3).
# Plain `pytest` includes the integration tests, so Docker must be reachable (design §8).
# The test step writes backend/test-results/{junit,coverage}.xml for Jenkins (spec 002 design §7).
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${repo_root}/backend"

run_step() {
    local name="$1"
    shift
    echo
    echo "==> [backend-check] ${name}: $*"
    "$@"
}

run_step "sync" uv sync --frozen
run_step "format" uv run ruff format --check .
run_step "lint" uv run ruff check .
run_step "types" uv run mypy --strict src tests
run_step "tests" uv run pytest --junitxml=test-results/junit.xml --cov=app --cov-report=xml:test-results/coverage.xml --cov-report=term

echo
echo "==> [backend-check] all steps passed"
