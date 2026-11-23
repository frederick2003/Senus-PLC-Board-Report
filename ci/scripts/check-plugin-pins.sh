#!/usr/bin/env bash
# Fails if any Jenkins plugin is not pinned to an exact version (spec 002 AC-1, NFR-2).
# Every non-comment, non-blank line of plugins.txt must be `name:version`, where the version
# is a concrete release (not `latest`, `experimental` or an `incrementals` / URL source).
# Usage: bash ci/scripts/check-plugin-pins.sh [path/to/plugins.txt]
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
plugins_file="${1:-${repo_root}/ci/jenkins/controller/plugins.txt}"

if [[ ! -f "${plugins_file}" ]]; then
    echo "==> [check-plugin-pins] not found: ${plugins_file}" >&2
    exit 1
fi

bad=0
count=0
line_no=0
while IFS= read -r line || [[ -n "${line}" ]]; do
    line_no=$((line_no + 1))
    line="${line%$'\r'}"
    [[ -z "${line// /}" || "${line}" =~ ^[[:space:]]*# ]] && continue
    count=$((count + 1))
    if [[ ! "${line}" =~ ^[a-z0-9][a-z0-9._-]*:[0-9][A-Za-z0-9._-]*$ ]]; then
        echo "==> [check-plugin-pins] line ${line_no}: not pinned to an exact version: ${line}" >&2
        bad=$((bad + 1))
    fi
done < "${plugins_file}"

if [[ ${count} -eq 0 ]]; then
    echo "==> [check-plugin-pins] no plugins listed in ${plugins_file}" >&2
    exit 1
fi
if [[ ${bad} -gt 0 ]]; then
    echo "==> [check-plugin-pins] ${bad} of ${count} plugins are not pinned" >&2
    exit 1
fi
echo "==> [check-plugin-pins] all ${count} plugins pinned"
