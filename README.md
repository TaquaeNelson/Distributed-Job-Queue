# Distributed Job Queue

A local Python/FastAPI job processing service with Redis-backed priority scheduling and independent asynchronous worker processes.

## Run locally

Requires Docker with Compose (or Python 3.12 and a local Redis 7 server). No paid services or credentials.

    docker compose up --build --scale worker=3

Open http://localhost:8000 for the QueueFlow dashboard, including live queue counts, job submission, status inspection and browser-session history. The original Swagger API remains at http://localhost:8000/docs. No external frontend services or build tools are required. Example POST /jobs body:

    {"task":"sum","payload":{"numbers":[2,3,5]},"priority":5,"max_attempts":3}

Use GET /jobs/{job_id} for status/results and GET /metrics for queue counts. The fail task demonstrates retries and dead-letter handling.

## Architecture

Client -> FastAPI -> Redis sorted sets and job records -> independent workers.

Atomic Lua transitions reserve jobs and update state together. Higher priority runs first, with FIFO ordering among equal priorities. Failed attempts are rescheduled with capped exponential backoff; exhausted jobs enter the dead-letter set. Expired worker leases are recovered during polling. Reservation tokens fence stale completions.

## Test

    docker compose run --rm api python -m pytest -q

The test suite exercises actual Redis operations, including concurrent claims, priority, retries, dead-letter handling and lease expiry. Test records use isolated prefixes.

## Limitations

Development implementation for a trusted local environment. At-least-once execution requires idempotent handlers. No authentication, tenant isolation, automatic retention, dead-letter replay endpoint, or Redis cluster support. Long-running CPU tasks should use a process pool or separate service so they cannot block the heartbeat. Metrics are queue counts, not a production observability stack. Strict priority may starve low-priority jobs. Redis AOF reduces but does not eliminate durability risks.

See INTERVIEW_GUIDE.md for design trade-offs.
