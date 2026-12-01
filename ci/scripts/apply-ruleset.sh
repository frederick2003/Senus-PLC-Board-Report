#!/usr/bin/env bash
# Applies ci/github/ruleset.json to the GitHub repository (spec 002 AC-17, design §8): the
# `Jenkins` check is required on dev and main, and only the Repository admin role (actor_id 5)
# may bypass it, and only when merging a pull request (ADR-0002, ADR-0007).
#
#   bash ci/scripts/apply-ruleset.sh --dry-run   # show what would change; changes nothing
#   bash ci/scripts/apply-ruleset.sh             # create or update the ruleset
#
# It changes the live repository, so run it without --dry-run only after the founder confirms.
# Idempotent: it finds the ruleset by name and compares it with the file first. If they already
# match, it sends nothing. Needs `gh`, logged in as a repository admin. No `jq`: the comparison
# runs in gh's built-in jq, with the file's JSON pasted in as a jq literal. GITHUB_REPOSITORY
# (owner/name) overrides the repository; it defaults to the current checkout's.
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
# The fields the file sets. GitHub's response adds others (id, source, _links, timestamps...).
fields='{name, target, enforcement, conditions, rules, bypass_actors}'

# The file's top-level name (2-space indent, first key), read without jq.
name="$(printf '%s' "${desired}" | sed -n 's/^  "name": "\(.*\)",$/\1/p')"
if [[ -z "${name}" ]]; then
    echo "==> [ruleset] can't read the top-level \"name\" from ${ruleset_file}" >&2
    exit 1
fi

ruleset_id="$(gh api --paginate "repos/${repo}/rulesets?includes_parents=false" \
    --jq ".[] | select(.name == \"${name}\") | .id")"
echo "==> [ruleset] ${repo}: \"${name}\" ($(if [[ -n "${ruleset_id}" ]]; then echo "id ${ruleset_id}"; else echo "not present"; fi))"

if [[ -z "${ruleset_id}" ]]; then
    if [[ "${dry_run}" == true ]]; then
        echo "==> [ruleset] dry run: would create it from ci/github/ruleset.json"
        exit 0
    fi
    created_id="$(gh api -X POST "repos/${repo}/rulesets" --input "${ruleset_file}" --jq .id)"
    echo "==> [ruleset] created: id ${created_id}"
    ruleset_id="${created_id}"
else
    matches="$(gh api "repos/${repo}/rulesets/${ruleset_id}" --jq "(${desired}) as \$d | ${fields} == \$d")"
    if [[ "${matches}" == true ]]; then
        echo "==> [ruleset] up to date: nothing to change"
        exit 0
    fi
    echo "==> [ruleset] differs from the file. Live:"
    gh api "repos/${repo}/rulesets/${ruleset_id}" --jq "${fields}"
    if [[ "${dry_run}" == true ]]; then
        echo "==> [ruleset] dry run: would update it to ci/github/ruleset.json"
        exit 0
    fi
    gh api -X PUT "repos/${repo}/rulesets/${ruleset_id}" --input "${ruleset_file}" --jq .id > /dev/null
    echo "==> [ruleset] updated: id ${ruleset_id}"
fi

# Check what GitHub stored, so a field it rejected or rewrote doesn't pass silently.
matches="$(gh api "repos/${repo}/rulesets/${ruleset_id}" --jq "(${desired}) as \$d | ${fields} == \$d")"
if [[ "${matches}" != true ]]; then
    echo "==> [ruleset] applied, but GitHub's stored ruleset still differs from the file:" >&2
    gh api "repos/${repo}/rulesets/${ruleset_id}" --jq "${fields}" >&2
    exit 1
fi
echo "==> [ruleset] verified: the live ruleset matches ci/github/ruleset.json"
