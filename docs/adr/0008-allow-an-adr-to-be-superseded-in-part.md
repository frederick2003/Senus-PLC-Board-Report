# ADR-0008: Allow an ADR to be superseded in part

| | |
| --- | --- |
| **Status** | Accepted (25 Nov 2026) |
| **Date** | 25 Nov 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-41 |
| **Supersedes** | ADR-0001, in part: the list of allowed statuses |

## Context

ADR-0001 allows four statuses: Proposed, Accepted, Deprecated and "Superseded by ADR-NNNN". It also makes accepted ADRs immutable, so changing any part of a decision means writing a new ADR that supersedes the old one.

ADR-0007 is the first ADR to change only one clause of an earlier one: it replaces ADR-0002's freeze after a bypass, and leaves the rest of ADR-0002 (Jenkins, its setup and the bypass itself) in force. None of the four statuses describes that. "Superseded by ADR-0007" would tell a reader that all of ADR-0002 no longer applies, which is wrong. CodeRabbit flagged the mismatch on PR #28.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| **Add a "Superseded in part by" status (chosen)** | The status line says what is still in force. Small change to the process | A fifth status to learn |
| Mark the old ADR "Superseded by" and explain the scope in the new ADR | No process change | The status misleads anyone who reads only the old ADR or the index |
| Re-issue the whole old ADR with the clause changed | Each ADR stays fully current | Copies a long ADR to change a few lines, and makes the history harder to follow |

## Decision

We add a fifth status, **Superseded in part by ADR-NNNN**. The other ADR-0001 rules are unchanged.

- Use it when a new ADR replaces some clauses of an accepted ADR and the rest stays in force.
- The new ADR's **Supersedes** row names the old ADR and the clauses it replaces, e.g. "ADR-0002, in part: the freeze after a bypass".
- The old ADR's status line becomes "Superseded in part by ADR-NNNN", with a link. As ADR-0001 requires, nothing else in it changes.
- **The status line keeps a link to every superseding ADR, oldest first.** If another ADR later replaces more clauses, it is added rather than swapped in: "Superseded in part by ADR-0007, ADR-0012". If a later ADR replaces the rest, the status becomes "Superseded by ADR-0015 (earlier, in part: ADR-0007, ADR-0012)". A reader of the old ADR can then always find every ADR that changed it.
- The README index shows the same status text.
- Like any status change, it is made when the superseding ADR is accepted, in the same PR.

The full list of statuses is now: **Proposed**, **Accepted**, **Deprecated**, **Superseded by ADR-NNNN** and **Superseded in part by ADR-NNNN**. Either "Superseded" status may name several ADRs, as above.

## Consequences

- **Easier:** a narrow change to one clause doesn't misstate the rest of the decision, and the index shows which ADRs are partly replaced.
- **Harder:** to know the current rule for a partly superseded ADR, a reader must read it together with the ADR that supersedes it. The status line links to it.
- **Changes elsewhere:** ADR-0001's status becomes "Superseded in part by ADR-0008". `docs/adr/README.md` lists the new status. ADR-0002 uses it for ADR-0007.
