# AI-assisted development log

How AI tools were used to build this project: what each was asked, what was kept or changed, and why. The README's "AI-assisted development workflow" section is built from this log (CLAUDE.md §9).

## Tools

| Tool | Used for |
| --- | --- |
| Claude Code (CLI) | Spec drafting, implementation, reviews, sprint housekeeping. Guided by `CLAUDE.md`, `backend/CLAUDE.md` and `frontend/CLAUDE.md`. |

## How we work with it

- **Spec first.** Claude drafts `requirements.md` and stops for review, then writes `design.md` and `tasks.md`. Code is written task by task from `tasks.md` (CLAUDE.md §7).
- **Plan mode for reviews.** Reviews run read-only in plan mode. Fixes only start after the plan is approved.
- **Evidence over claims.** A task is ticked only with the command output that proves it, recorded in `tasks.md`.

## Log

### 15 Nov 2026: Sprint 0 plan and spec 001

- **Asked:** turn the brief into a root `CLAUDE.md`, a Sprint 0 plan and spec 001 (dev environment), with requirements, design and tasks.
- **Kept:** the spec structure (ACs → tasks → tests), parallel backend and frontend tracks, and the gate scripts in `ci/scripts/` that Jenkins will call (no task runner).
- **Changed by the human:** decided to stay on Next.js 15, commit the sub-folder CLAUDE.md files, and use no task runner (requirements "Decisions").

### 15 Nov 2026: T1, T2, T7 implementation

- **Asked:** implement T1 (repo hygiene), T2 (backend scaffold + `/health`) and T7 (frontend scaffold + config) from `tasks.md`.
- **Deviations from the design, with reasons** (recorded in design §3.6, §4.1 and §7):
  - **Backend app factory** (`uvicorn --factory`) instead of a module-level `app`, so importing `app.main` never reads the environment and tests build the app with explicit settings.
  - **AC-8 test asserts on `app.openapi()`**, not on `app.routes`: FastAPI ≥0.163 includes routers lazily, so `APIRoute` objects are no longer exposed there. The published schema is also the contract the frontend generates types from.
  - **Frontend config is parsed lazily** (`getServerConfig()`), so `next build` needs no runtime env. `instrumentation-node.ts` validates config at server start and calls `process.exit(1)`, because Next.js only logs errors thrown from `register()` and keeps serving.
  - **MSW 3** renamed `onUnhandledRequest` to `onUnhandledFrame`; the test setup uses the new name.
  - The current toolchain (Next 15.5, Vitest 5, MSW 3, jsdom 31) needs **Node ≥22.12**, so Node 24 is pinned in `.nvmrc`.

### 20 Nov 2026: review of T1, T2, T7

- **Asked:** review the three merged tasks against spec 001 and suggest next steps.
- **Result:** all claimed ACs met. Eight small findings, fixed in `chore/001-review-fixes` or scheduled into later tasks:
  - `@types/node` bumped from `^20` to `^24` to match the runtime.
  - The `typescript-eslint` `strict` preset added, which design §4.4 called for but the scaffold had dropped. Lint still passes with zero warnings.
  - Design §3.1 updated to the real settings design (`load_settings` vs `get_settings(request)`).
  - `pnpm format:check` added to the planned `frontend-check.sh` (T10).
  - Host-run env loading noted for T14, and the stronger `/health` test noted for T4.
- **Verified rather than assumed:** a reviewer concern that `tsc` would fail on a fresh clone without `next-env.d.ts` was tested and found not to apply.
- **Human decision pending:** the sprint scope cut (move spec 002 and ADR-0003 to ADR-0006 to Sprint 1).
