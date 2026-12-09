# Validation record

## December 9, 2026

The initial implementation (commit `8565cb9`) was built and run with Docker Compose, Redis 7.4.12, Python 3.12.16, and three worker containers on a Windows development machine.

Integration test results reported from the running API container:

| Test | Result |
| --- | --- |
| Priority, FIFO, concurrent claims | Passed |
| Successful execution | Passed |
| Retry and dead-letter handling | Passed |
| Expired lease and stale token protection | Passed |

Total: 4 passed in 2.37 seconds.

A manual HTTP POST to `/jobs` submitted a sum task with numbers `[2, 3, 5]`, priority 5, and maximum attempts 3. A subsequent GET returned status `succeeded`, result `10`, and attempts `1`.

A pytest fixture-scope deprecation warning was observed. A subsequent configuration-only change sets function scope explicitly; rerun the tests after rebuilding to confirm the warning is resolved.

This is a local validation record, not a production benchmark, load test, or security audit.
