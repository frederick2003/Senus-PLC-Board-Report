#!/usr/bin/env bash
# Applies ci/github/ruleset.json to the GitHub repository (spec 002 AC-17, design §8). On dev and
# main it:
#   - requires the `Jenkins` check, posted by our GitHub App only (integration_id);
#   - requires every change to come through a pull request (no approvals needed);
#   - blocks deletion and force-pushes.
# Only the Repository admin role (actor_id 5) may bypass it, and only when merging a pull request
# (ADR-0002, ADR-0007).
#
#   bash ci/scripts/apply-ruleset.sh --dry-run   # report drift; changes nothing
#   bash ci/scripts/apply-ruleset.sh             # create or update the ruleset
#
# Exit codes: 0 up to date (or applied and verified), 1 error, 2 usage, 3 dry run found drift
# (the ruleset is missing or differs), so a scheduled check can tell drift from up to date.
#
# It changes the live repository, so run it without --dry-run only after the founder confirms.
# Idempotent: it finds the ruleset by name and compares it with the file first, ignoring array
# order (GitHub may reorder lists). If they already match, it sends nothing. After a change it
# reads the ruleset back and fails if GitHub stored something different.
#
# Needs `gh`, logged in as a repository admin: GitHub hides `bypass_actors` from anyone else, so
# a non-admin would always see drift. No `jq`: everything runs in gh's built-in jq, with the
# file's JSON pasted in as a jq literal. GITHUB_REPOSITORY (owner/name) overrides the repository;
# it defaults to the current checkout's.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ruleset_file="${repo_root}/ci/github/ruleset.json"

dry_run=false
case "${1:-}" in
    "") ;;
    --dry-run) dry_run=true ;;
    *)
        echo "usage: $0 [--dry-run]" >&2
        exit 2
        ;;
esac

repo="${GITHUB_REPOSITORY:-$(cd "${repo_root}" && gh repo view --json nameWithOwner --jq .nameWithOwner)}"
desired="$(cat "${ruleset_file}")"

if [[ "$(gh api "repos/${repo}" --jq .permissions.admin)" != true ]]; then
    echo "==> [ruleset] ${repo}: the gh user isn't a repository admin, so it can't read" \
        "bypass_actors or change rulesets. Log in as an admin (gh auth login)." >&2
    exit 1
fi

# The file's name, read through gh's jq: any endpoint works, because the file is pasted in as a
# jq literal. Kept as a JSON string too, to match on it safely.
name_json="$(gh api rate_limit --jq "(${desired}).name | tojson")"
name="$(gh api rate_limit --jq "${name_json}")"
if [[ -z "${name}" || "${name_json}" == null ]]; then
    echo "==> [ruleset] ${ruleset_file} has no top-level \"name\"" >&2
    exit 1
fi

# The fields the file sets (GitHub adds id, source, _links, timestamps...), with every array
# sorted, so that a reordered list doesn't count as drift.
compare="def norm: walk(if type == \"array\" then sort else . end);
    ((${desired}) | norm) == ({name, target, enforcement, conditions, rules, bypass_actors} | norm)"
show='{name, target, enforcement, conditions, rules, bypass_actors}'

ruleset_id="$(gh api --paginate "repos/${repo}/rulesets?includes_parents=false" \
    --jq ".[] | select(.name == ${name_json}) | .id")"
echo "==> [ruleset] ${repo}: \"${name}\" ($(if [[ -n "${ruleset_id}" ]]; then echo "id ${ruleset_id}"; else echo "not present"; fi))"

if [[ -z "${ruleset_id}" ]]; then
    if [[ "${dry_run}" == true ]]; then
        echo "==> [ruleset] dry run: would create it from ci/github/ruleset.json"
        exit 3
    fi
    ruleset_id="$(gh api -X POST "repos/${repo}/rulesets" --input "${ruleset_file}" --jq .id)"
    echo "==> [ruleset] created: id ${ruleset_id}"
else
    if [[ "$(gh api "repos/${repo}/rulesets/${ruleset_id}" --jq "${compare}")" == true ]]; then
        echo "==> [ruleset] up to date: nothing to change"
        exit 0
    fi
    echo "==> [ruleset] differs from the file. Live:"
    gh api "repos/${repo}/rulesets/${ruleset_id}" --jq "${show}"
    if [[ "${dry_run}" == true ]]; then
        echo "==> [ruleset] dry run: would update it to ci/github/ruleset.json"
        exit 3
    fi
    gh api -X PUT "repos/${repo}/rulesets/${ruleset_id}" --input "${ruleset_file}" --jq .id > /dev/null
    echo "==> [ruleset] updated: id ${ruleset_id}"
fi

# Check what GitHub stored, so a field it rejected or rewrote doesn't pass silently.
if [[ "$(gh api "repos/${repo}/rulesets/${ruleset_id}" --jq "${compare}")" != true ]]; then
    echo "==> [ruleset] applied, but GitHub's stored ruleset still differs from the file:" >&2
    gh api "repos/${repo}/rulesets/${ruleset_id}" --jq "${show}" >&2
    exit 1
fi
echo "==> [ruleset] verified: the live ruleset matches ci/github/ruleset.json"
