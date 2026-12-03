# ADR-0005: Run extraction in-process in the API, tracked in Postgres

| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 3 Dec 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-24 |

## Context

Extracting one document takes from seconds to minutes. The pipeline parses the document, runs vision OCR on scans, makes several Claude calls, validates the result and loads it (CLAUDE.md §4). That is far too long for a request. Runs start in two ways:

- the CLI, for loading the corpus;
- an `admin` uploading a document in the app. The founder kept upload-triggered extraction on 3 Dec.

The architecture sketch had an SQS queue and a separate worker. On 3 Dec the founder chose one EC2 instance with no queue service (ADR-0009) and an in-process runner. Runs must be reproducible and logged (CLAUDE.md §2.6), and a failure must be visible, not lost.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| **In-process runner in the API, run state in Postgres (chosen)** | No new service or infrastructure. Same code path for the CLI and uploads. Run state is queryable by the UI | Shares a process with request handling. A restart interrupts a running extraction |
| Worker container polling an `extraction_runs` table (`FOR UPDATE SKIP LOCKED`) | Isolates the long work from requests. Survives API restarts | One more service in compose, its health check and its deploy, for a single-user demo |
| SQS + worker | The original target. Durable queue, scales out | An AWS dependency in local dev, more IAM and Terraform, all for one instance and a handful of runs |
| FastAPI `BackgroundTasks` | Built in | Tied to the request's lifetime, with no visibility, concurrency control or recovery |

## Decision

We will run extraction **in the API process**, through a small runner owned by the app's lifespan, with every run recorded in Postgres.

- **Run record:** an `extraction_runs` table records:
  - `id` and `document_id`;
  - `status`: `queued` → `running` → `succeeded` / `failed` / `interrupted`;
  - `trigger` (`cli` or `upload`);
  - `started_at`, `finished_at` and `heartbeat_at`;
  - `error` (a message, never document text);
  - reproducibility fields: the input SHA-256, prompt and schema versions, model IDs, and token and cost totals.
- **Runner:** an `ExtractionRunner` started in the FastAPI lifespan holds an `asyncio.Queue` and **one worker task (concurrency 1)**. This bounds API spend and rate-limit pressure, and keeps CPU contention with requests low.
  - `POST /documents` (admin) stores the file, creates a `queued` run, enqueues it and returns `202` with the run ID. The UI polls `GET /runs/{id}`.
  - CPU-heavy parsing (`pypdf`, rasterising pages) runs in a thread (`asyncio.to_thread`) so the event loop keeps serving requests.
  - Each stage updates `heartbeat_at`.
- **CLI:** `python -m app.cli extract …` calls the **same service function** directly, in its own process (locally, or `docker compose exec api` on EC2), creating a run row with `trigger = cli`. There is no second code path.
- **Recovery:** on start-up, runs left `queued` or `running` from a previous process are marked `interrupted`. They are re-run explicitly (CLI or UI); they are not retried automatically, so a crash loop can't keep spending tokens.
- **Idempotency:** re-running a document creates a new run. `load` replaces that document's facts and findings in one transaction, keyed by document and run, so a re-run never duplicates facts. Each fact keeps the run ID that produced it (CLAUDE.md §2.1).
- **Retries:** API calls retry through the SDK's bounded retries (ADR-0010). A run that still fails is marked `failed` with its error stored and shown, never dropped.

## Consequences

- **Easier:**
  - Nothing new to deploy or monitor.
  - Local, CI and prod behave the same.
  - The run table doubles as the extraction audit log the README and the validation write-up need.
- **Accepted risks:**
  - **A deploy or crash interrupts an in-flight run.** It is marked `interrupted` and re-run by hand. Deploys are rare and manual (ADR-0009).
  - **A heavy run can slow API responses.** This is mitigated by concurrency 1 and running parsing in threads.
- **Follow-up:** spec 004 implements the table and migration, the runner, the upload endpoint, the CLI command and the start-up recovery, with integration tests on real Postgres.
- **Revisit** if API latency suffers during runs, or if there is more than one API process. Then move the same runner into a `worker` compose service that claims queued runs with `SKIP LOCKED`. The run table and service function stay as they are.
