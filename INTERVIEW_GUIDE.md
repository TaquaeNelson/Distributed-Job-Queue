# Technical interview guide

## Why Redis?
Sorted sets support ordered scheduling and delayed retries; Lua permits atomic multi-key transitions on a single server. Trade-offs include memory overhead, persistence configuration, and a single broker failure domain.

## How do workers avoid races?
The claim script removes the next ready entry and records its reservation in one atomic operation. A reservation token fences stale completions. This is not exactly-once delivery: a worker may perform a side effect before losing its lease.

## Why exponential backoff?
A delay of 2^(attempts-1), capped at 60 seconds, reduces pressure during transient failures. A production system should add jitter to avoid synchronized retries.

## What happens on a crash?
A later claim detects an expired lease and reschedules the job or marks it dead if attempts are exhausted. The worker heartbeat renews valid leases. Idempotent handlers are needed for externally visible side effects.

## How does priority work?
The sorted set score is negative priority, so the highest priority sorts first. A zero-padded sequence in the member provides FIFO tie-breaking. Strict priority can starve lower priorities.

## How do you scale?
Run additional worker processes independently. Observe backlog and processing rates. Redis and task-specific dependencies can become bottlenecks; sharding requires careful redesign of atomic operations.

## What did you test?
The repository includes integration tests for ordering, concurrent claims, successful processing, retries, dead-letter handling and stale reservations. Run the tests before discussing their results. No throughput or production deployment claims are made.
