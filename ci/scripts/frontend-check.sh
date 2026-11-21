#!/usr/bin/env bash
# Frontend quality gate (spec 001 AC-18, design §6): install, format, lint, types, tests.
# Runs from any working directory and exits non-zero on the first failing step (NFR-3).
# The production build is not part of the gate: it runs inside `frontend/Dockerfile`, because
# the standalone trace step needs symlinks that a Windows host without Developer Mode refuses.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${repo_root}/frontend"

run_step() {
    local name="$1"
    shift
    echo
    echo "==> [frontend-check] ${name}: $*"
    "$@"
}

run_step "install" pnpm install --frozen-lockfile
run_step "format" pnpm format:check
run_step "lint" pnpm lint
run_step "types" pnpm tsc --noEmit
run_step "tests" pnpm test

echo
echo "==> [frontend-check] all steps passed"
