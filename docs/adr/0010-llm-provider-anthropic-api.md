# ADR-0010: Call Claude through the Anthropic API

| | |
| --- | --- |
| **Status** | Accepted (3 Dec 2026) |
| **Date** | 3 Dec 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-47 |

## Context

Extraction, commentary and Q&A all use Claude (CLAUDE.md §2 and §4). The stack in CLAUDE.md §5 named AWS Bedrock, but Bedrock access was never requested: it has been an open item since Sprint 0 (SEN-28). New AWS accounts can also start with low default Bedrock quotas that take days to raise. With extraction starting on Mon 7 Dec and a 21 Dec deadline (SEN-45), the founder chose on 3 Dec to call Claude directly.

What the provider has to support:

- **Schema-constrained output** for extraction (CLAUDE.md §2.1).
- **PDF and image input.** Four key PDFs, including the FY2026 annual report, are scans with no text layer (`data-catalog.yaml`).
- **Model IDs kept in settings**, not code.
- **Per-call logging** of model, tokens and duration (backend/CLAUDE.md §13).
- **Predictable cost** for a corpus of 18 documents that will be re-extracted several times while prompts are tuned.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| **Anthropic API, official Python SDK (chosen)** | Available today with an API key. New models and features on day one. Structured outputs, PDF and vision input, batches and prompt caching all on one endpoint | Data leaves AWS. A second vendor account and bill. The key is a long-lived secret we must guard |
| AWS Bedrock | Stays in AWS. IAM-role auth, no API key | Access not yet requested; quota increases can take days; region and model availability to check. The deadline can't absorb that risk |

## Decision

We will call Claude through the **Anthropic API** using the official **`anthropic` Python SDK** (`AsyncAnthropic`), wrapped in an `AnthropicLLMClient` that implements the `LLMClient` Protocol (backend/CLAUDE.md §13). Tests keep using the fake client and never call the API.

- **Models**, set in `Settings` and `.env`, never in code:
  - `LLM_EXTRACTION_MODEL = claude-sonnet-5-5` ($2 / $10 per million input / output tokens): classification and statement extraction.
  - `LLM_REASONING_MODEL = claude-opus-5-5` ($4 / $20): hard pages (vision OCR of scans, if the eval shows Sonnet falls short), commentary and Q&A.
  - Spec 004's eval set confirms or changes the split; any change is a settings change. Prices are from the Anthropic pricing page as of Nov 2026.
- **Structured output:** extraction calls use **structured outputs**, through the SDK's `messages.parse()` with the Pydantic model as `output_format` (the SDK sends the generated schema as `output_config.format`). The response is validated against the same Pydantic model before use. A validation failure is a handled, stored error (CLAUDE.md §2.3).
- **Provenance comes from our schema, not from API citations.** The API's citations feature can't be combined with structured outputs. So each extracted figure carries the **page number** and the **verbatim snippet** it was read from as schema fields. Code then checks that the snippet occurs on that page of the parsed text. For scans, it checks the page's OCR text, which is also stored. A figure that fails the check is flagged as a validation finding, not loaded silently.
- **Documents:** text-layer PDFs are sent as extracted page text, to keep tokens and cost down. The four scans are sent as **PDF document blocks** (base64, within the API's 32 MB and 600-page limits) or as page images, so Claude's vision reads them. Spec 004 picks per document. The model is never asked to compute anything (CLAUDE.md §2.2).
- **Thinking and effort:** both models run adaptive thinking (Opus 5.5 can't disable it). Effort is set explicitly per call in settings, starting at `medium` for extraction and `high` for commentary. The eval tunes it.
- **Reliability:**
  - SDK retries: `max_retries = 3` (the SDK retries 408, 409, 429, 5xx and connection errors).
  - A per-call timeout from settings.
  - Long or large calls use streaming with the SDK's final-message helper, so they don't hit HTTP timeouts.
  - `stop_reason` is checked before content is read. A `refusal` or `max_tokens` stop is a **handled failure**: stored on the run and shown, never dropped.
  - **No server-side refusal fallback.** `fallbacks` is not sent, so a refusal never routes to a model that wasn't evaluated. Every stored output (facts, commentary, answers) records the model that **actually served it**, taken from the response's `model` field, not from settings.
- **Cost controls:**
  - The system prompt and schemas are stable and come first, so prompt caching applies on repeated runs.
  - Full-corpus re-runs that don't need an answer straight away may use the **Message Batches API** (50% cheaper). Batch items are the same requests, without streaming (batches don't allow it, nor `fallbacks`, which we don't send anyway). Refused or errored batch items are handled like any other failed call.
  - The API key has a **monthly spend limit** in the Anthropic Console (SEN-28).
  - Every call logs `model`, `input_tokens`, `output_tokens`, the cache-read tokens and `duration_ms`. Prompts and document text are never logged (CLAUDE.md §12).
- **Key handling:** `ANTHROPIC_API_KEY` comes from `.env` locally and from SSM Parameter Store (`/senus/prod/anthropic-api-key`) on EC2 (ADR-0009). It is never committed, logged, echoed or put in Linear.
- **Embeddings are out of scope.** The Anthropic API has no embedding model. ADR-0006 chooses one when spec 006 starts.

## Consequences

- **Easier:**
  - Extraction can start on Mon 7 Dec with no AWS access dependency.
  - Structured outputs and vision cover the scanned PDFs without a separate OCR service.
  - Cost is visible per call.
- **Harder:**
  - Source documents are sent to Anthropic's API, outside AWS. They are Senus's published investor documents, so this is acceptable, and the README's assumptions say so.
  - Another vendor bill and secret to manage.
- **Accepted risk:**
  - Model behaviour can change when model IDs change. The IDs are pinned in settings and only changed after re-running the eval.
- **Changes elsewhere:**
  - CLAUDE.md §5 and `.env.example` already name the Anthropic API (SEN-45). `.coderabbit.yaml` already flags model IDs in code.
  - SEN-28 becomes "API key, spend limit, smoke call".
- **Follow-up:**
  - Spec 004: the `anthropic` dependency, the `Settings` fields, `AnthropicLLMClient` with structured outputs and logging, the snippet-on-page check, and the eval that settles the model and effort split.
- **Revisit** if data must stay within AWS, or if Bedrock access and quotas become available and an assessor values IAM-only auth. Bedrock would then be a second implementation of the same `LLMClient` Protocol, chosen in settings.
