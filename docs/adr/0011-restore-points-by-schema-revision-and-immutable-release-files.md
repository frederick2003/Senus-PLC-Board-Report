# ADR-0011: Key restore points by schema revision, and keep release files immutable per SHA

| | |
| --- | --- |
| **Status** | Accepted (3 Dec 2026) |
| **Date** | 3 Dec 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-46 |
| **Supersedes** | ADR-0009, in part: the pre-deploy dump's key and write rule (`backups/pre-deploy/<sha>.dump` with a conditional put), and the instance role's S3 prefixes (adds read-only `releases/`) |

## Context

ADR-0009 gave releases a pre-deploy `pg_dump` at `backups/pre-deploy/<sha>.dump`, written once with a conditional put. Rollback restores it. Writing spec 003 against that rule, and CodeRabbit's review of the spec (PR #41), showed that keying the restore point by SHA breaks in four cases:

- **Re-release after a rollback.** Release B, roll back to A, write data, release B again: the second B keeps the first B's dump, so a later rollback loses the data written on A in between.
- **A start that migrated but then failed.** The last *deployed* SHA still names A while the database is at B's schema, so the rollback can't find the right dump.
- **Rolling back across a non-migrating release.** From C back to A, where only B migrated: `C.dump` doesn't exist.
- **Restoring into the existing database.** `pg_restore --clean` leaves B's new tables in place, which breaks re-releasing B.

Separately, `deploy.sh` ships the compose files and scripts to the instance through S3. ADR-0009's role list has no prefix for them. A rollback must also use the target SHA's own files, not the current checkout's.

Accepted ADRs are immutable (ADR-0001), so this ADR replaces those details. ADR-0009's decision stands: one EC2 instance, compose, ECR images, a founder-run deploy, and a rollback that never builds.

## Decision

1. **Restore points follow the database's schema, not the SHA.**
   - Before a start that will migrate, the instance does the following. It reads the database's `alembic_version` and the target image's `alembic heads`, which need no database. It stops the writers (`api`, `web`). It writes a **new, uniquely named** dump, `backups/pre-deploy/<utc-timestamp>-<db-revision>.dump`, tagged with `alembic-revision`, `from-sha` and `to-sha` metadata. The dump goes to a local file first and is uploaded only after `pg_dump` succeeds.
   - Every attempt gets its own dump, and none is overwritten, so no conditional put is needed. Dumps under `backups/pre-deploy/` never expire.
2. **A rollback restores by revision.**
   - `--rollback <sha> --restore` restores the **newest dump tagged with that SHA's revision** into a **recreated** database (`DROP DATABASE` and `CREATE DATABASE`, then `pg_restore`). It does this whenever `--restore` is given, and fails before any change if no such dump exists.
   - A rollback across a migration without `--restore` stops before any change.
3. **Release files are immutable per SHA.** At release, `deploy.sh` uploads the compose files, the Caddyfile and the scripts from a clean checkout at that SHA to `releases/<sha>/`, only if absent. A rollback reads `releases/<sha>/` and stops if it's missing. `releases/` never expires.
4. **Release attempts are serialised on the instance.** The whole of an attempt (dump, migration, restore, start) runs under an exclusive `flock` on `/opt/senus/deploy.lock`. A second attempt that finds it held stops before touching any container. A timed-out deploy is never retried automatically. So no other attempt can restart writers between a dump and its migration. If the dump or its upload fails, the previous release is restarted before the attempt exits.
5. **The instance role** gains read-only `s3:GetObject` on `releases/*` (and the matching `s3:ListBucket` prefix). The other ADR-0009 permissions are unchanged.

## Consequences

- **Easier:** every rollback case above restores the right state, and a re-release after a rollback keeps the data written in between. Rollbacks use the exact configuration their images shipped with.
- **Accepted:**
  - A migrating start now has a short outage while the writers are stopped and the database is dumped (seconds at this data size).
  - Pre-deploy dumps and release files accumulate. They're small, and the founder deletes old ones by hand.
- **Changes elsewhere:**
  - ADR-0009's status becomes "Superseded in part by ADR-0011".
  - Spec 003 (Design §2–§4, AC-12) implements this, and its drill covers each case.
- **Revisit** with ADR-0009: if the app moves to RDS, point-in-time recovery replaces dump-based restore points.
