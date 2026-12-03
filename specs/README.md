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

From spec 003 on, a spec is **one file** (lean specs, decided 3 Dec for the 21 Dec deadline, SEN-45):

```
specs/NNN-slug/
  spec.md
    ## Requirements   status header, user stories, numbered ACs (AC-1, AC-2, …),
                      out of scope, and what is cut first if time runs short
    ## Design         data model + ERD, API contracts, UI sketch, flow, errors, test plan
    ## Tasks          ordered checklist grouped into task groups; each task names its ACs
                      and tests, one PR each
```

Specs 001 and 002 keep their original three files (`requirements.md`, `design.md`, `tasks.md`).

## Lifecycle

```
Draft ──► In review ──► Approved ──► In progress ──► Shipped
                                                (or) Superseded by NNN
```

| Spec status (header of `spec.md`, or `requirements.md` for 001–002) | Meaning | Linear Project status |
| --- | --- | --- |
| **Draft** | Being written. Open questions allowed | Backlog |
| **In review** | Complete enough to criticise | Planned |
| **Approved** | Open questions resolved **and the Project's review notes cleared**. Task issues are created now | Planned |
| **In progress** | At least one task issue is In Progress | In Progress |
| **Shipped** | Every AC verified, with evidence, in the spec | Completed |
| **Superseded** | Replaced by a later spec, linked from the header | Canceled |

**Task issues are created when a spec is Approved, never while it is a Draft.** That way, reshaping a draft never leaves orphaned issues to clean up. From spec 003 on there is **one issue per task group** (about 3–6 per spec), not one per task.

**Review findings that are too detailed for a draft are parked, not dropped.** They go in a *Review notes* document on the spec's Linear Project, each with its source (e.g. a CodeRabbit comment link). Before the spec moves to Approved, each item is either folded into the spec or closed with a reason.

## Writing one

1. Create a Linear Project in team `SEN` named `NNN Title` when drafting starts, so review findings have somewhere to be parked. Put the spec's GitHub links in the Project description.
2. Create `specs/NNN-slug/spec.md` with the next free number, with a `Linear` row in its header linking back to the Project. Draft all three sections, then stop **once** for the founder's review (CLAUDE.md §7). Review comments are folded in, or parked in the Project's *Review notes* and closed, in the same pass, and the spec moves to Approved.
3. Once the spec is Approved, create one issue per task group in the Tasks section:
   - **Title:** `[S<n>] NNN G<k>: <group title>` (or `T<k>` for a single task), where `S<n>` is the sprint the group is planned for.
   - **Milestone:** the Project's `Sprint <n>` milestone, with its target date set to the sprint's end.
   - **Labels:** a type label (`Feature` / `Improvement` / `Bug`) and Area labels (`backend`, `frontend`, `database`, `infra`, `ai`, `docs`, `design`).
   - **Description:** "Covers **AC-x**" and a "Done when" list, taken from the task's tests and checks.
   - **Relations:** blocker relations that match the task order in the spec.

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
- When a task merges, tick it in the spec's Tasks section (`tasks.md` for 001–002) with its evidence.
- End every session with a hand-off comment on the issue: **Done / Left / Decisions / Gotchas**.
