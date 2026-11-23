# Specs

No feature code is written without a spec (CLAUDE.md §7). A spec says what is being built and how we will know it works, before any code is written.

Each source has one job, so nothing is recorded twice:

| Where | Holds | Changes when |
| --- | --- | --- |
| `specs/NNN-slug/` | **Intent**: user stories, acceptance criteria, design, task list | The plan changes. In the same PR as the code, if the code is why |
| Linear (team `SEN`) | **State**: which spec is active, its task issues, hand-off comments | Every working session |
| `sprints/sprint-N.md` | **Plan and log** for the week: goal, committed items, daily log, review, retro | Daily during the sprint |
| `CLAUDE.md` / code | **Facts**: how the system works today | The code changes |

A shipped spec is not the documentation for its feature. Once code merges, `CLAUDE.md` and the code describe the system, and the spec records why it was built that way.

Agents start from the Linear team document **"Senus: agent context (read first)"**.

## When you need a spec

- **Yes:** a new feature or user-facing flow, a new table or endpoint family, any change to the extraction pipeline or a metric definition, or more than about a day of work.
- **No:** a bug fix, a chore, a dependency bump, or a doc fix. Those are standalone Linear issues with a type label and an Area label, and no project. An Architecture Decision Record (`docs/adr/`) is a standalone issue too.

## Layout

```
specs/NNN-slug/
  requirements.md   user stories, numbered ACs (AC-1, AC-2, …), out of scope
  design.md         data model + ERD, API contracts, UI sketch, sequence, errors, test plan
  tasks.md          ordered checklist; each task names its ACs and tests, one PR each
```

## Lifecycle

```
Draft ──► In review ──► Approved ──► In progress ──► Shipped
                                                (or) Superseded by NNN
```

| Spec status (header of `requirements.md`) | Meaning | Linear Project status |
| --- | --- | --- |
| **Draft** | Being written. Open questions allowed | Backlog |
| **In review** | Complete enough to criticise | Planned |
| **Approved** | Open questions resolved **and the Project's review notes cleared**. Task issues are created now | Planned |
| **In progress** | At least one task issue is In Progress | In Progress |
| **Shipped** | Every AC verified, with evidence, in `requirements.md` | Completed |
| **Superseded** | Replaced by a later spec, linked from the header | Canceled |

**Task issues are created when a spec is Approved, never while it is a Draft.** That way, reshaping a draft never leaves orphaned issues to clean up.

**Review findings that are too detailed for a draft are parked, not dropped.** They go in a *Review notes* document on the spec's Linear Project, each with its source (e.g. a CodeRabbit comment link). Before the spec moves to Approved, each item is either folded into the spec or closed with a reason.

## Writing one

1. Create `specs/NNN-slug/` with the next free number. Start with `requirements.md` and stop for review before writing `design.md` (CLAUDE.md §7).
2. Create a Linear Project in team `SEN` named `NNN Title`. Put the spec's GitHub links in the Project description, and add a `Linear` row to the spec header linking back to the Project.
3. Once the spec is Approved, create one issue per task in `tasks.md`:
   - **Title:** `[S<n>] NNN T<k>: <task title>`, where `S<n>` is the sprint the task is planned for.
   - **Milestone:** the Project's `Sprint <n>` milestone, with its target date set to the sprint's end.
   - **Labels:** a type label (`Feature` / `Improvement` / `Bug`) and Area labels (`backend`, `frontend`, `database`, `infra`, `ai`, `docs`, `design`).
   - **Description:** "Covers **AC-x**" and a "Done when" list, taken from the task's tests and checks.
   - **Relations:** blocker relations that match the task order in `tasks.md`.

## Sprints and Linear

Sprints stay weekly and are planned in `sprints/sprint-N.md`. In Linear they appear as follows, never as Linear cycles:

- the `[S<n>]` prefix on issue titles;
- a `Sprint <n>` milestone in each spec Project that has work that week;
- a due date on the sprint's last day for standalone issues (ADRs, chores).

When an item slips, change its prefix and milestone at sprint review, and note it in the sprint file.

Each sprint file is mirrored by a Linear team document, `Sprint N: <title>`. The end-of-sprint routine (closing the file, updating Linear, mirroring the document, opening the next sprint) is in CLAUDE.md §8.

## How agents use this

- Before starting a task issue, read its spec (linked from the Linear Project), then the Project's latest comments, then the issue's comments.
- Branch `feat/NNN-short-name` (or `fix/…`, `chore/…`) from `dev`. Put the `SEN-N` ID in the PR title, so Linear links the PR and moves the issue.
- Name every AC a PR closes in its description (`AC-3`). If implementation shows the spec is wrong, **change the spec in the same PR** and say so.
- When a task merges, tick it in `tasks.md` with its evidence.
- End every session with a hand-off comment on the issue: **Done / Left / Decisions / Gotchas**.
