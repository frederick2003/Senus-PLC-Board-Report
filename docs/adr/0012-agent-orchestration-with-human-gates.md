# ADR-0012: Orchestrate the plan as gated stages of hand-written tool-use agents, with numbers computed by deterministic engines

| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 9 Dec 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-58 |

## Context

On 9 Dec the brief changed to an **agentic 5-year financial plan** (CLAUDE.md §1). The system must "orchestrate AI agents" through six stages:

1. ingestion;
2. drivers and assumptions;
3. historical statements;
4. the 5-year forecast;
5. scenarios;
6. the AI report.

A person must be able to "review and adjust the output of each stage". The assessors want to see four things:

- how the agents are orchestrated;
- which tools they call;
- how outputs are checked (the balance sheet balances, cash reconciles, every assumption cites a source);
- where a person approves before the next stage runs.

The constraints:

- **Time.** About 9 build days to submission on Tue 22 Dec.
- **One process.** One EC2 instance, with an in-process runner (ADR-0005, ADR-0009).
- **Our provider.** The Anthropic API with structured outputs (ADR-0010).
- **Our principles.**
  - LLMs never do arithmetic (CLAUDE.md §2.3).
  - Every driver cites a source (§2.2).
  - A person approves each stage (§2.5).

## Options considered

| Option | For | Against |
| --- | --- | --- |
| **Hand-written tool-use loop on the Anthropic Messages API, with stages persisted in Postgres (chosen)** | Every step is ours to log, test and explain. No new dependency. It fits the ADR-0005 runner and the fake `LLMClient` in tests. Gates are plain database states | We write the loop, retries and event logging ourselves (about 150 lines) |
| An agent framework (LangGraph, CrewAI, or a Claude Agent SDK runtime) | Graph, checkpoint and interrupt primitives come built in | A new runtime, its learning curve and its persistence model, which overlaps with ours. It is harder to show exactly what each agent did, and harder to test without the network |
| A single long-running agent with every tool | Least code | No natural review points. Approval in the middle of a run is awkward. The output is less predictable, and a failure is hard to localise |
| A fixed pipeline with no agents (LLM calls only for extraction) | Most predictable | It doesn't meet the brief's "agentic" requirement, and drivers and scenarios need judgement backed by sources |

## Decision

We will run a plan as an ordered list of **stages**, each a row in `stage_runs`. A stage moves through these states:

`pending → running → awaiting_review → approved`, or `failed`.

The stage runner rules:

1. **One stage at a time.** A stage runs on the ADR-0005 in-process runner, one at a time across the API, under the advisory lock.
2. **It stops for review.** When a stage finishes, it stops at `awaiting_review`.
3. **Only an approval moves the plan on.** Nothing starts the next stage except an authenticated **approve** call. Approval records who approved and when.
4. **Overrides.** Before approving, the user may override any output field. Each override is a row in `overrides`: the field, the old value, the new value, the user and a reason.
5. **Re-running.** Re-running a stage resets every later stage to `pending`.

**Agents** are hand-written tool-use loops on the Messages API:

- **Agents choose and justify; code computes and checks.**
- **The loop:** send the system prompt, the tool schemas and the history; execute every `tool_use` block in code; append its `tool_result`; repeat until `end_turn`. A hard step cap per stage comes from settings.
- **Logging:** every model turn and every tool call is written to `agent_events`. Each event holds the stage, step, tool, a short argument and result summary, tokens and duration. Events never contain document text (CLAUDE.md §12). The UI polls these events to show the live trace.
- **Validation:** tools validate their inputs with Pydantic. A rejected call goes back to the agent as an error `tool_result`, so the agent can correct itself, and the rejection is logged.

| Stage | Agent | Tools | Checked in code |
| --- | --- | --- | --- |
| 1 Ingestion | Ingestion agent (the spec 004 pipeline as tools) | `list_documents`, `read_page`, `ocr_page`, `record_figure`, `record_narrative` | The snippet occurs on the page; the value is a complete token in the snippet; parse, scale and sign are done by code; the accounting and cross-document checks |
| 2 Drivers | Drivers agent | `query_facts`, `search_narrative`, `propose_driver` | Each driver cites at least one fact ID or page snippet, or is marked `management_judgement`; units and plausible ranges are checked |
| 3 Historicals | Deterministic builder; the agent only explains failed checks | `build_statements`, `explain_gap` | The balance sheet balances; cash-flow closing cash equals balance-sheet cash; the retained-earnings roll-forward |
| 4 Forecast | None: the engine runs from the approved drivers | n/a | 3-way integrity in every period |
| 5 Scenarios | Scenario agent proposes upside and downside driver changes | `run_scenario`, `compare_scenarios` | The same integrity checks; runway and funding need are computed in code |
| 6 Report | Report agent | `get_model_summary`, `render_report` | Every number in the deck's text must equal a model value, and the deck has at most 4 slides |

The **engines** (historical builder, forecast, scenarios, runway, Excel and PPTX rendering) are pure Python on `Decimal`, with golden-value tests (spec 006). Agents reach them only through tools.

**Models** come from settings (ADR-0010):

- `LLM_EXTRACTION_MODEL` for ingestion;
- `LLM_REASONING_MODEL` for the drivers, scenario and report agents.

## Consequences

- **What becomes easier:**
  - The agent architecture can be shown and explained step by step, in the UI, in the README and in the interview.
  - Every agent is testable offline: the fake `LLMClient` replays recorded `tool_use` turns.
  - Gates and overrides are ordinary rows, so they are auditable and exportable.
- **What becomes harder:**
  - We maintain the loop: step caps, errors and retries through the SDK's `max_retries`.
  - Long stages run in the API process, so a restart interrupts them. ADR-0005's recovery marks them `interrupted`, and the user re-runs the stage.
- **Risks we accept:**
  - The agent loop is synchronous per stage, so there is no parallel tool execution.
  - Polling rather than SSE adds up to about 2 seconds of lag to the trace.
- **Follow-up:** specs 005 (orchestration, agents, UI) and 006 (engines, exports).
- **Revisit if:** stages need to branch or run in parallel, or several users run plans at once. A worker process or a framework with durable checkpoints would then earn its cost.
