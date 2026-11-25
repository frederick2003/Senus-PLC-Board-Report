# ADR-0007: Recover from a red post-bypass build with a fix PR that has a green check

| | |
| --- | --- |
| **Status** | Accepted (25 Nov 2026) |
| **Date** | 24 Nov 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-29 |
| **Supersedes** | ADR-0002, in part: the "Freeze until verified" clause, for a red build only |

## Context

ADR-0002 lets the founder bypass the required `Jenkins` check while Jenkins runs locally and can't be started. After a bypass, the PR's target branch is frozen: nothing else merges into it until Jenkins has built the bypassed merge commit green. If that build is red, ADR-0002 says a `Bug` issue is opened and "fixed first", and the freeze stays until a green build.

That deadlocks. The fix has to merge into the frozen branch, and the freeze forbids every merge, "whether by bypass or with a green check". The bypassed commit can never turn green on its own, so the branch stays frozen for good. Accepted ADRs are immutable (ADR-0001), so this ADR replaces that part of the clause. Spec 002 needs the recovery path settled before the CI runbook is written (requirements AC-18 and decision 5).

## Options considered

| Option | For | Against |
| --- | --- | --- |
| **Fix PR with a green check, freeze lifts on a green head (chosen)** | Every commit after the bypass is checked by Jenkins. Uses the normal merge path | The bypassed commit itself is never shown green; only a later head is |
| Fix PR by bypass, after local gates pass | Fastest | A second unchecked commit on a branch already known to be red. Compounds the risk the freeze exists to contain |
| Revert the bypassed merge commit directly on the branch | Restores the last green state | A direct push skips the ruleset and review. A revert is still possible, as a fix PR |

## Decision

We will recover from a red post-bypass build with a **fix PR** that merges only with a green `Jenkins` check. The freeze stays in force for everything else.

1. **Only fix PRs may merge while the branch is frozen.** A fix PR is linked to the `Bug` issue for the red build. It may change code, or revert the bypassed PR. No other PR merges into the frozen branch.
   - **A fix branch is cut from the frozen branch itself**, not from `dev` as other branches are (CLAUDE.md §9). So when `main` is frozen after a release, the fix starts from `main` and carries nothing that has since landed on `dev`.
   - When the frozen branch is `main`, the fix is then brought back into `dev` through a PR, so the two don't diverge. That PR follows `dev`'s own state:
     - if `dev` isn't frozen, it follows the usual rules;
     - if `dev` is frozen after its own bypass, it waits until `dev`'s freeze lifts, unless it also qualifies as a fix PR for `dev`'s red build under these rules.
2. **A fix PR merges only with a green `Jenkins` check, never by bypass.** This holds even if Jenkins goes down again; the branch then stays frozen until Jenkins is restored.
3. **The freeze lifts when Jenkins builds the resulting head of the target branch green.** After the fix PR merges, the hourly scan or **Build Now** on the branch job builds the new head, as ADR-0002 describes.
4. **If that head is red too, repeat** with another fix PR under the same rules, until a head builds green.
5. **The founder records the recovery** in the bypassed PR's **CI bypass** section: the red build, the `Bug` issue, each fix PR, and the green build that lifted the freeze.

The rest of ADR-0002's bypass rules are unchanged: when a bypass is allowed, who may use it, the local-gate precondition, and the freeze after a bypass (which still lifts at once if the bypassed merge commit builds green).

## Consequences

- **Easier:** a red post-bypass build has an exit, and it uses the normal PR path, so agents can open and land fix PRs without any special permission.
- **Accepted:** the bypassed commit is verified only indirectly, by a green build of a later head that contains it. Every commit merged after the bypass has its own green check.
- **Harder:** other work on the target branch waits until the fix lands and the head is green, possibly through several fix PRs.
- **Changes elsewhere:** ADR-0002's status becomes "Superseded in part by ADR-0007". CLAUDE.md §9 cites this ADR for the recovery path. The CI runbook (spec 002, AC-18) describes the steps.
- **Revisit** when Jenkins runs on EC2 (spec 003): the bypass, and with it this recovery path, ends there.
