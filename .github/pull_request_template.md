## Why

<!-- What this changes and why. Link the Linear issue: the PR title must contain SEN-N. -->

## Spec and acceptance criteria

<!-- Spec: specs/NNN-slug/ (or "chore, no spec"). List each AC this PR satisfies (AC-n). If the
     implementation showed the spec was wrong, say what changed in the spec in this PR. -->

## Checks

- [ ] `bash ci/scripts/backend-check.sh`, if the backend changed
- [ ] `bash ci/scripts/frontend-check.sh`, if the frontend changed
- [ ] `bash ci/scripts/e2e.sh`, if a user-facing flow changed
- [ ] Extraction changes: eval accuracy reported (CLAUDE.md §10)
- [ ] Schema change: Alembic migration and updated ERD; API change: regenerated `schema.d.ts`
- [ ] `docs/assumptions.md` / `docs/validation.md` updated if affected

<!-- CI bypass (founder only). To use it, DELETE the two comment markers (the `<!--` line above
     and the `-->` line at the end) so the record shows on the PR. Otherwise delete the section. -->
<!--
## CI bypass

Founder only, and only when Jenkins can't be started (CLAUDE.md §9, docs/runbooks/ci.md §5).
Delete this section otherwise.

- **Reason:**
- **Head SHA:**
- **Gates at that SHA** (exit code, test counts):
  - backend-check.sh:
  - frontend-check.sh:
  - e2e.sh:
- **Freeze:** the Jenkins build of the merge commit:
- **Recovery** (if that build was red; ADR-0007): Bug issue, fix PRs, green build:
-->
