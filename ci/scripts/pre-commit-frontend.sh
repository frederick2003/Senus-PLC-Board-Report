#!/usr/bin/env bash
# pre-commit hook: ESLint and Prettier on the staged frontend files (spec 001 AC-20).
# pre-commit passes repo-relative paths (frontend/...). The tools run from inside frontend/,
# not via `pnpm --dir frontend`: under corepack the pnpm version comes from the working
# directory's package.json, and at the repo root a different global pnpm runs (design §6).
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repo_root/frontend"

all_files=()
lint_files=()
for path in "$@"; do
  relative="${path#frontend/}"
  all_files+=("$relative")
  case "$relative" in
    *.js | *.jsx | *.mjs | *.cjs | *.ts | *.tsx | *.mts | *.cts) lint_files+=("$relative") ;;
  esac
done

if [ "${#all_files[@]}" -eq 0 ]; then
  exit 0
fi

# Both tools always run, so one commit attempt reports every problem.
# Paths that .prettierignore or the ESLint config ignore are skipped, not reported as errors.
status=0
pnpm exec prettier --check --ignore-unknown "${all_files[@]}" || status=1

if [ "${#lint_files[@]}" -gt 0 ]; then
  pnpm exec eslint --max-warnings=0 --no-warn-ignored "${lint_files[@]}" || status=1
fi

exit "$status"
