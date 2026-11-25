# ADR-0001: Record architecture decisions

| | |
| --- | --- |
| **Status** | Superseded in part by [ADR-0008](0008-allow-an-adr-to-be-superseded-in-part.md) |
| **Date** | 23 Nov 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-18 |

## Context

This project makes a handful of decisions that are expensive to reverse and that later work depends on:

- CI/CD platform
- IaC tool
- auth
- background jobs
- embedding model and vector store

Until now they have lived in three places: CLAUDE.md §4 (as a list of "open decisions"), sprint logs, and Linear comments. None of these keeps the options considered or the reasons for a choice.

Three groups need those reasons, not just the outcome:

- **Agents and future sessions.** Without a record, they re-open settled questions. The Linear context document's decisions log exists because this already happened.
- **Assessors.** They read the repo and the README, which must explain the architecture and the assumptions behind it.
- **The founder.** When a choice is revisited, they need to see what was known at the time.

## Decision

We record every significant architectural decision as an **Architecture Decision Record** in `docs/adr/`, using Michael Nygard's format: Context, Decision, Consequences. We add an **Options considered** section when there was a real choice between alternatives.

- One decision per file, named `NNNN-kebab-case-title.md`, numbered in sequence and never reused. Copy `docs/adr/template.md`.
- Status is one of **Proposed**, **Accepted**, **Deprecated**, or **Superseded by ADR-NNNN**.
- An ADR is written on its own branch and reviewed in a PR into `dev`. It is **Proposed** while the PR is open, and the author sets it to **Accepted** in the PR before merging.
- **Accepted ADRs are immutable.** Only their status line and links may change. Changing a decision means writing a new ADR that supersedes the old one; the old one's status becomes "Superseded by ADR-NNNN".
- Each ADR is a standalone Linear issue in team `SEN` (`[S<n>] ADR-NNNN: …`) with `SEN-N` in the PR title (CLAUDE.md §9). A decision that spans specs also gets a one-line entry, with a link, in the decisions log of the Linear context document.
- `docs/adr/README.md` keeps an index of every ADR and its status.

**What counts as significant:** a decision that is costly to reverse, that constrains more than one spec, or that an assessor would ask "why this?" about. Examples: a platform, framework, data store, external service, security boundary, or cross-cutting pattern. A choice local to one spec stays in that spec's `design.md`. If it later turns out to matter more widely, promote it to an ADR.

## Consequences

- Settled decisions have one place to point to. Specs, CLAUDE.md and reviews cite `ADR-NNNN` instead of restating the reasoning.
- The README's architecture section and the write-up can link the ADRs directly.
- Writing an ADR adds a little time to each decision. This is offset by doing decisions first in each sprint (Sprint 0 retro).
- Decisions made before this ADR are not rewritten retroactively:
  - The choice of **Jenkins** is recorded properly in ADR-0002.
  - **CodeRabbit** as the PR reviewer stays in the Linear decisions log (SEN-1), because it is a tooling choice and not architecture.
- CodeRabbit checks ADR PRs against these rules (`.coderabbit.yaml`, path `docs/adr/**`).
