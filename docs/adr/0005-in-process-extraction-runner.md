# ADR-0005: Run extraction in-process in the API, tracked in Postgres

| | |
| --- | --- |
| **Status** | Accepted (3 Dec 2026) |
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
  - `owner` (`<hostname>:<pid>` of the process running it), `started_at`, `finished_at` and `heartbeat_at`;
  - `error` (a message, never document text);
  - reproducibility fields: the input SHA-256, prompt and schema versions, model IDs, and token and cost totals.
- **One run at a time, across every process.** Before a run starts, its process takes a Postgres **session-level advisory lock** (`pg_try_advisory_lock` on one fixed key) on a dedicated connection held for the whole run. The lock lives in Postgres, so it covers the API and CLI processes alike. Postgres releases it automatically when that connection closes, so a crashed process can't leave it stuck. This bounds API spend and rate-limit pressure, and keeps CPU contention with requests low.
  - **A second API (upload) run waits.** It stays `queued`, and the runner retries the lock every few seconds.
  - **A second CLI run is refused.** It exits non-zero with "another extraction run is active (run `<id>`, owner `<owner>`)" and creates no run row.
- **Runner:** an `ExtractionRunner` started in the FastAPI lifespan holds an `asyncio.Queue` and one worker task.
  - `POST /documents` (admin) stores the file, creates a `queued` run, enqueues it and returns `202` with the run ID. The UI polls `GET /runs/{id}`.
  - CPU-heavy parsing (`pypdf`, rasterising pages) runs in a thread (`asyncio.to_thread`) so the event loop keeps serving requests.
  - Each stage updates `heartbeat_at`.
- **CLI:** `python -m app.cli extract …` calls the **same service function** directly, in its own process (locally, or `docker compose exec api` on EC2), creating a run row with `trigger = cli`. There is no second code path.
- **Recovery happens every time the lock is taken, not only at start-up.** Whichever process takes the lock (the API runner before each run, the CLI before its run, and the API once at start-up) first marks every *other* `running` row `interrupted`, in a transaction, while still holding the lock. Only one process can hold the lock, so any other row still `running` must belong to a process that has died. Because the sweep happens under the lock, no concurrent run can race it. A crashed API run is therefore cleaned up by the next run from either entry point, and a crashed CLI run by the next run or the next API start-up. At start-up only, the API also marks `queued` rows from a previous API process `interrupted`, since their in-memory queue is gone. A CLI sweep never touches `queued` rows, because they may belong to the live API. Interrupted runs are re-run explicitly (CLI or UI); they are not retried automatically, so a crash loop can't keep spending tokens. `owner` and `heartbeat_at` are for diagnosis, not for deciding liveness.
- **Fencing, if the lock is lost mid-run:** Postgres releases the advisory lock if the run's lock connection drops, even while the process lives on, and another process may then mark the run `interrupted`. So the run's status is the fence. `load` opens its transaction by locking the run's row (`SELECT … FOR UPDATE`) and aborts, writing nothing, unless the status is still `running` and `owner` is this process. The same transaction that writes the facts also sets the run to `succeeded`, so a run's facts and its success are committed together, and recovery can never mark a committed run `interrupted`. The runner also checks its lock connection before each stage, and stops the run as `failed` if the connection is gone. A run that lost its lock can therefore never load results beside a newer run.
- **Idempotency:** re-running a document creates a new run. `load` replaces that document's facts and findings in one transaction, keyed by document and run, so a re-run never duplicates facts. Each fact keeps the run ID that produced it (CLAUDE.md §2.1).
- **Retries:** API calls retry through the SDK's bounded retries (ADR-0010). A run that still fails is marked `failed` with its error stored and shown, never dropped.

## Consequences

- **Easier:**
  - Nothing new to deploy or monitor.
  - Local, CI and prod behave the same.
  - The run table doubles as the extraction audit log the README and the validation write-up need.
- **Accepted risks:**
  - **A deploy or crash interrupts an in-flight run.** It is marked `interrupted` and re-run by hand. Deploys are rare and manual (ADR-0009).
  - **A heavy run can slow API responses.** This is mitigated by running one extraction at a time and parsing in threads.
  - **Only one extraction runs at a time**, so an upload during a long CLI run waits. With 18 documents this is minutes, not hours.
- **Follow-up:** spec 004 implements the table and migration, the advisory lock, the runner, the upload endpoint, the CLI command and the start-up recovery, with integration tests on real Postgres. These include: a CLI run while an upload run holds the lock is refused; recovery leaves a row alone while another connection holds the lock; and a run whose row was marked `interrupted` writes nothing at `load`.
- **Revisit** if API latency suffers during runs, or if there is more than one API process. Then move the same runner into a `worker` compose service that claims queued runs with `SKIP LOCKED`. The run table and service function stay as they are.
