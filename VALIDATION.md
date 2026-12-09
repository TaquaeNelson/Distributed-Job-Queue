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

## Dashboard validation — December 9, 2026

Browser screenshots from the local Docker environment confirmed the dashboard introduced in commit `b8097d1` loaded and displayed live queue counts. Three manual scenarios were successful:

- Sum: `[2, 3, 5]` returned `10`, status succeeded, attempt 1 of 3.
- Echo: the submitted message `Hello, queue!` was returned unchanged, status succeeded, attempt 1 of 3.
- Intentional failure: status dead after 3 of 3 attempts, with the error `Demonstration failure`. The dead-letter metric increased to 1.

The recent-submissions table displayed all three jobs. These manual checks supplement the four automated backend tests reported above. Automated tests have not been rerun on the dashboard revision; mobile layout and browser compatibility have not been independently tested.
