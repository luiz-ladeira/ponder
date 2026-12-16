# Full-text cache: many users in one worker, and the multi-worker option

Decision QL-8 (2026-12-16). Part 1 records the audit of the cache as it runs today, in one worker. Part 2 is
a design note for a deployment with several workers. **Part 2 is not built.**

## 1. One worker, many users (built and tested)

The cache lives in `backend/retrieval/fulltext_cache.py`. It holds article text in memory only, one workspace
per login session (8 hours at most, 60 minutes idle), with a cap per session, per user and for the process.

Audit, with what was found and done:

| Question | Finding | Action |
|---|---|---|
| Is text of one user ever visible to another? | A workspace is found by the session digest, so two users never share one. A digest that arrived with a different user id would have been handed the first user's workspace. | `CACHE.workspace` now raises `PermissionError` when the digest belongs to another user; `workspace_for` logs it and returns no workspace, so that job fetches without caching. The first user's text is untouched. |
| Locking | Every read and write of a workspace, and every sweep, purge and byte count, runs under one re-entrant lock. The liveness query runs outside the lock, so a slow database cannot stall other users. | None needed. |
| Do the limits hold for a job that keeps its workspace? | The 8 h and idle limits were enforced only by the sweep (every 5 minutes) and when a workspace was looked up. A job holding the object could read and write past its limits in between. | `get`, `put` and the new `licence` accessor now check the limits and purge an expired workspace themselves. |
| Can an old workspace object harm a new one? | `_purge(key)` removed whatever was registered under the key, so a stale holder could purge the fresh workspace that replaced it. | `_purge` takes the object it means to purge and leaves a replacement alone. |
| Memory bounds | Writes beyond a session, user or process cap are refused and nothing is evicted, so one user's writes never remove another's text. A workspace costs a few hundred bytes when empty, and workspaces exist only for live sessions. | None needed. The test fills the process cap from many threads at once and checks that it is never exceeded. |
| Threads | The full-text wave runs eight threads per job and several jobs run together. The database is reached through one cursor per thread. | Covered by `tests/unit/test_fulltext_cache_concurrency.py` (eight users, two threads each, one shared workspace per user). |

Not covered, by design: the size accounted for a body is the size of the string; the parsed paragraphs that a
running job holds are outside the cache and live as long as the job.

## 2. Design note: several workers (not built)

Today `CACHE` and the job registry are objects inside one process. With several workers (for example
`uvicorn --workers 4`) each worker would have its own copy, and four things would go wrong:

1. **A session's text could be in any worker.** A job started on worker B would not see text fetched on worker
   A. This is safe but wasteful: it fetches again.
2. **Ending a session would not reach every worker.** A logout, an expiry or an administrator's revocation
   empties only the worker that handles the request. Text could stay in the others for up to 8 hours, which
   breaks the promise that it ends with the session.
3. **The caps become per worker**, so the machine total is the cap times the number of workers.
4. **The job registry** (`_jobs` in `backend/api/app.py`) is also in memory. A progress poll that lands on
   another worker would not find the job. This blocks multi-worker use on its own, whatever happens to the cache.

Options considered:

| Option | Idea | Verdict |
|---|---|---|
| A. Sticky routing | The reverse proxy sends every request of one session to the same worker (hash of the session token). | Cheap and keeps text in one process. Needed in any case. Does not solve 2 for a user with sessions on several workers. |
| B. Purge broadcast | Ending a session writes a row to a small `cache_purge` table (session digest or user id, time). Each worker's sweeper reads new rows every 30 seconds or less and purges. Each workspace also checks liveness before serving a read, with a short time-to-live. | Small. Gives a bounded delay instead of 8 hours, and a worker that misses a broadcast still fails closed through the liveness check. |
| C. Shared store (for example Redis) | One cache for all workers. | Rejected. It puts article text in a second process and on a network, and a persistence setting would be one misconfiguration from writing text to disk. |

**Recommendation: A plus B**, with the caps divided by the number of workers.

Before any multi-worker deployment:

- Move the job registry out of process (or route job polling by the same stickiness) and test it.
- Add sticky routing at the proxy and a test that two requests of one session reach one worker.
- Add the purge table and its sweeper, and a test that a revocation empties a workspace held by another worker.
- Divide `PONDER_FULLTEXT_*_MB` by the number of workers and show each worker's use on the health page.
- Repeat the concurrency test against two worker processes, not only two threads.
