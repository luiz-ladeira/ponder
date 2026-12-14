# Lane: engine and application architecture
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

**Lane tag:** `CS` · **Report:** `lane_architecture.md` · **Date of evidence:** 2026-12-02
**Tree state:** `git rev-parse --short HEAD` = `ba415d1`; `git status --porcelain | wc -l` = **233**
(167 untracked, 62 modified, 4 deleted). Every line number below is from the working tree of
2026-12-02 and will move when the tree is landed.

---

## 1. Scope and method

### 1.1 What this lane covers

Application and engine architecture; engine robustness and reproducibility; readiness of the
server side for deployment as an online web application; the backend half of the Console's data
path; concurrency, cancellation and failure handling; the test and release-engineering gate.
Roadmap topics 1, 2, 16, the pinning spine of topic 3, and release gates G1, G2, G5.

### 1.2 What I ran

This is the part the 2026-10-30 screening could not do, and it is where most of this report's
new information comes from. The project virtualenv `.venv` is still unusable from a granted
path (`.venv/bin/python` symlinks to
`/home/ladeira/.local/share/uv/python/cpython-3.12-linux-x86_64-gnu/bin/python3.12`, outside
the grant, and resolves to "No such file or directory"). **`.venv-agent/bin/python` does work**:
it is a venv over a conda CPython 3.12.15 and carries every declared runtime and dev dependency
except `anthropic`, which the provider layer does not import. The backend package is installed
into it editable, so `import backend` resolves to `/home/ladeira/Ponder/backend` whatever the
working directory is. That is what made execution possible.

| Thing run | Command | Result |
|---|---|---|
| Backend unit suite, real tree | `pytest tests/unit -q` with `PONDER_DATA_DIR`, `DB_PATH`, `SETTINGS_PATH`, `LLM_LEDGER_PATH` redirected into the workspace, `-p no:cacheprovider`, `--basetemp` outside the repo | **1 failed, 866 passed, 53 errors** in 306 s |
| Backend unit suite, workspace copy | same, cwd = a copy of `backend/ tests/ scripts/ schema/`, only `PONDER_DATA_DIR` redirected | 23 failed, 843 passed, 1 skipped, 53 errors in 227 s |
| `ruff check` | `ruff 0.17.1`, config from `pyproject.toml:49-51` | **111 errors** under ruff's default rule set (`E4,E7,E9,F`); 424 under the set this ruff version enables by default for the project config |
| Python 3.11 compile sweep | `compile()` over every `backend/**/*.py` under CPython 3.11.18 | **1 file fails**: `backend/assessment/prompts.py:1033` |
| `run_topics` cancellation | live call with `cancel_check=lambda: True` | **`NameError: name '_p' is not defined`** |
| DuckDB shared-connection behaviour | 8 threads, 200 `INSERT OR REPLACE` + 200 `SELECT count(*)` each, on one connection, duckdb 1.1.3 / 1.5.6 / 2.0.0 | **segfault / serialises at 47.4 s / refuses 7 of 8 threads** |
| DuckDB cursor-per-thread baseline | same workload, `conn.cursor()` per thread, duckdb 1.5.6 | 18.0 s, 1600/1600 rows |
| Live store, read from a copy | `duckdb.connect` on a copy of `data/causality.duckdb` + its `.wal` | schema version 5; 18 tables; row counts and payload sizes in §2.5 |
| Effective log routing | `logging.config.dictConfig(uvicorn.config.LOGGING_CONFIG)` then emit from `backend.api.app` | root handlers `[]`, root level `WARNING`, `log.info` **discarded** |
| Environment-knob inventory | regex sweep of `os.getenv` / `os.environ` across `backend/` and `scripts/` | 24 direct knobs + 15 caps/flags; `.env.example` documents 15 |

I did **not** run: any pipeline run, any provider call, any network call to Europe PMC or
AOP-Wiki, any load test against a live server, the frontend build (`npm ci` would need the
network and `frontend/node_modules` is already present but the lockfile has no test runner, see
§5), or `npm run typecheck`.

### 1.3 What I read, not ran

`backend/api/app.py` (3,806 lines, read in full for the route table, the globals, the startup
hook, the job registry, the SSE transport, the export handlers and `_run_evaluation_job`),
`backend/agent/orchestrator.py`, `backend/agent/cancellation.py`,
`backend/agent/aop_orchestrator.py` (structure only), `backend/api/aop_routes.py` (job
registration only), `backend/api/auth.py` (`install_policy_middleware` only),
`backend/api/policy.py` (job routes only), `backend/api/settings_mgr.py` (cap resolution and
settings persistence), `backend/api/caller_key.py`, `backend/assessment/assessor.py` (the
`assess` spine, the thread pools, the topic invocation), `backend/assessment/topic_engine.py`
(the cancellation closure), `backend/assessment/run_provenance.py`,
`backend/assessment/failure_ledger.py`, `backend/llm_concurrency.py`,
`backend/retrieval/passage_store.py`, `backend/retrieval/epmc.py`,
`backend/retrieval/fulltext.py`, `backend/store/db.py` (DDL, migration runner, connection,
JATS cache), `.github/workflows/ci.yml`, `Makefile`, `pyproject.toml`, `start.sh`,
`.env.example`, `.gitignore`, `frontend/package.json`, `frontend/vite.config.ts`,
`ROADMAP_2026-12-01.md` lines 100-209, 374-543, 1329-1394, 1467-1606, 1795-1914, 2061-2090,
and `notes.md:40-85`.

Not assessed at this depth: `backend/assessment/verdict_engine.py`, `prompts.py` (beyond the
one failing line), `prompt_registry.py`, the synthesis renderers, `backend/benchmark/`, and the
whole frontend beyond its build and test configuration. Those belong to other lanes.

---

## 2. What exists: the architecture as built

### 2.1 Process model

One process. `start.sh:54` runs `uvicorn backend.api.app:app --reload --port "$PORT"`;
`start.sh:70` runs `npm run dev` beside it; `Makefile:5` repeats the reloading backend. There is
no second worker, no process supervisor, no container, no reverse-proxy configuration and no
service unit anywhere in the repository (searched for `Dockerfile*`, `docker-compose*`,
`*.service`, `nginx*`: none). `README.md:31` still instructs `uvicorn backend.api.app:app
--reload --port 8000` while the Vite proxy targets 8010 (`frontend/vite.config.ts:9`), so the
port disagreement R-01 reports as fixed is fixed in the Makefile and not in the README.

`frontend/dist/` exists (2.6 MB, built 2026-10-30) but nothing serves it: there is no
`StaticFiles` mount and no `app.mount(` anywhere in `backend/` (grep returns nothing). There is
therefore **no production serving path at all**, not merely a reloading one.

### 2.2 The application object and its global state

`backend/api/app.py:66` constructs the app. Three module-level globals carry the entire runtime
state (`app.py:74-77`):

| Global | Line | What it is | Behaviour under >1 worker |
|---|---|---|---|
| `_store: CausalityStore` | 75 | one DuckDB connection to `data/causality.duckdb` | **cannot be created**: DuckDB takes an exclusive file lock; a second process raises `IOException: Could not set lock on file … Conflicting lock is held in … (PID n)` (measured, §3.3) |
| `_snapshot: AopWikiSnapshot` | 76 | the 52 MB AOP-Wiki XML parsed into memory | duplicated per worker |
| `_jobs: dict[str, dict]` | 77 | every job's status, progress buffer, evaluation id, error, **and the caller's API key** | a job started on worker A is a 404 on worker B |

`@app.on_event("startup")` (`app.py:80-91`) opens the store, loads the snapshot and warns if the
sentence segmenter is absent. There is **no shutdown hook**: grep for `on_event("shutdown")`,
`lifespan` and `close()` in `app.py` returns nothing, so `_store.close()` is never called by the
server. `data/causality.duckdb.wal` is 1,285,197 bytes on disk right now, which is what an
uncheckpointed shutdown looks like. (`orchestrator.py:228` does call `store.close()`; the server
does not.)

CORS is `allow_origins=["*"]`, `allow_methods=["*"]`, `allow_headers=["*"]` (`app.py:67-72`).

### 2.3 How a run is started, streamed and cancelled

`POST /evaluate` (`app.py:609-640`) mints a uuid4 job id, writes the job dict, captures the
caller's key, model and preset out of the request context into `_jobs[job_id]`, and hands the
work to `bg.add_task(_run_evaluation_job, job_id, req)`. A Starlette background task runs **in
the same process and the same event loop**, after the response. There is no queue, no worker
pool and no admission control: `POST /evaluate` always returns `{"status": "queued"}` and always
starts immediately.

`_run_evaluation_job` (`app.py:3149-3806`) re-establishes the three context variables
(`app.py:3157-3159`), then runs the pipeline. The long synchronous stages are correctly pushed
off the loop with `asyncio.to_thread` (`app.py:3268` query builder, `3350` the search arms,
`3550` the full-text wave, `3639` bank seeding, `3671` `assessor.assess`, `3753` the PubMed
audit) and the comment at `app.py:3667-3669` states exactly why.

Progress reaches the browser through SSE at `GET /jobs/{job_id}/stream` (`app.py:852-877`). The
generator polls `_jobs[job_id]["progress"]` every 0.5 s, yields each message, and then **clears
the list** (`app.py:864`). Cancellation is a flag: `POST /jobs/{job_id}/cancel`
(`app.py:842-850`) sets `_jobs[job_id]["cancelled"] = True`, and every stage boundary polls
`_cancelled(job_id)` (`app.py:833-839`), raising `JobCancelled` from
`backend/agent/cancellation.py:26`. The guarantee, stated in that module's docstring, is "stops
before the next call", not "aborts the current one".

### 2.4 How many pipelines exist

**Two engines, one assessor.** `assessor.assess()` (`assessor.py:329-540`) is shared, and it
contains the topic engine: `run_topics` is called from inside it at `assessor.py:511` (the
descriptive phase) and `assessor.py:530` (the synthesis phase), with `derive_ratings` between
them. Both entry points therefore get extraction, the gather, the floor axes, the bank merge,
the ratings and all sixteen topics.

What differs is everything **above** the assessor: the search, the arms, the fetch and the
accounting. `backend/agent/pipeline.py` still does not exist. §4.1 quantifies the divergence.

Inside one assessment the concurrency is: `asyncio.Semaphore(FETCH_CONCURRENCY=8)` over
`asyncio.to_thread` full-text fetches (`fulltext.py:87,94`, concurrency from
`os.environ.get("FETCH_CONCURRENCY", "8")` at `app.py:3552`), plus four
`concurrent.futures.ThreadPoolExecutor` pools in the assessor (`assessor.py:1165` extraction
workers, `1298` and `1445` the per-axis sweeps at up to 8, `1512` one thread per gather shard),
plus the cross-process token gate in `llm_concurrency.py` with `_DEFAULT_MAX_CONCURRENT = 8`
(`llm_concurrency.py:105`).

### 2.5 The store, measured on a copy of the live file

`CausalityStore.__init__` (`db.py:399-462`) opens **one** `duckdb.connect(path)` with a
five-attempt retry, checks the schema version, applies the DDL and runs numbered migrations.
The migration mechanism Part II item 16 describes as "seven `ADD COLUMN` statements replayed on
open, with failures swallowed into `log.debug`" **no longer exists**: `db.py:133-292` is a
numbered, recorded, fail-loud runner with `schema_meta`, `SchemaVersionTooNew` and
`MigrationError`, and the live database records version **5**.

Read from a copy of `data/causality.duckdb` plus its `.wal` (opened in 0.18 s):

| Table | Rows | Bytes in its payload column |
|---|---|---|
| `pmcid_cache` | 962 | **185.2 MB** of `jats_xml` |
| `evaluations` | 62 | 11.0 MB of `payload` (min 4 KB, mean 178 KB, max 2,051 KB) |
| `grounded_statements` | 2,136 | 2.2 MB |
| `statement_bank` | 572 | 0.5 MB |
| `user_validations` | 556 | - |
| `corpus_manifest` | **0** | - |
| `aop_evaluations` / `aop_ker_links` | 1 / 11 | - |
| `users` / `sessions` / `projects` / `project_members` | 2 / 7 / 3 / 4 | - |

Read latency is not a problem: a single 534 KB record payload returns in 8.4 ms, a 2,046 KB one
in 10.0 ms, and all 62 payloads in 62 ms. The 413 MB file is **185 MB of re-fetchable JATS plus
about 14 MB of irreplaceable assessment**. That ratio decides the backup design (§8.2).

### 2.6 Provenance as stored, not as coded

Reading the twelve newest records:

| Records | `run_fingerprint` | `git_dirty_paths` | `retrieval_specs` | `corpus_hash` | `python_version` / `lock_hash` |
|---|---|---|---|---|---|
| 3 newest | present | **192** / 192 / 150 entries | **0** | set | absent |
| next 3 | present | 0 | **0** | not set | absent |
| 6 oldest of the twelve | **None** | - | 0 | - |, |

Every record carries `git_commit=ba415d1, git_dirty=True`.

---

## 3. Findings

Severity: **blocking** = a public instance must not ship with it; **high** = wrong results or
silent data loss; **medium** = operational risk or a defeated guarantee; **low** = hygiene.

### 3.1 The suite runs, and this is what it says, *blocking (as a gate), informative*

Executed against the real tree, every data path redirected into the workspace so the repository's
own `data/` was untouched (`git status --porcelain data/` empty afterwards):

> **1 failed, 866 passed, 53 errors.** 920 tests collected, 571 warnings, wall clock 306 s.

**All 54 non-passing tests have one cause.** Every error is `FileNotFoundError:
tests/fixtures/aop/two_ker_aop.xml` at fixture setup, and the single failure,
`test_aop_layer.py::test_a_missing_adjacency_raises_a_named_error`, is
`missing_adjacency_aop.xml`. The 53 errors fall across `test_aop_authoring.py` (24),
`test_aop_layer.py` (21) and `test_aop_cancellation.py` (8); the one failure is in
`test_aop_layer.py`.
`find tests/fixtures -type d -empty` returns exactly one directory: **`tests/fixtures/aop`**.
The AOP layer's test fixtures are referenced by path and are not in the tree. Fifty-three tests,
including **every cancellation test for the AOP path**, have never been able to run, which is
how the defect in §3.4 survived.

Everything else passes. 866 of 920 is a genuinely strong suite, and the roadmap's repeated
characterisation of it as "substantial and well-written" is now an observation instead of a
reading.

**One artefact, reported instead of hidden.** The earlier run in a workspace copy showed 23
failures, 21 of them `IndexError` in `test_evidence_anchors.py`. Those are mine: that module
reads files relative to the repository root and my copy lacked `frontend/`. At the real root it
is 58 passed, 0 failed. It is worth recording anyway, because cwd-relative reads from a unit
test are the same class of non-hermeticity R-45 names.

**Two side effects of the copy-tree run, which used only `PONDER_DATA_DIR`:**

1. `llm_token_ledger.sqlite` appeared under the resolved data directory (73,728 bytes).
   `ledger_path()` (`llm_concurrency.py:577-585`) derives the ledger from `DB_PATH`'s parent and
   defaults to `data/`, so **the normal developer invocation, `make test`, writes a SQLite file
   into the repository's data directory beside the 413 MB production database**. R-45 is now
   confirmed by observation and its writer is identified.
2. One test emitted the limiter's starvation line: `call waiting 30s on claude-haiku: in
   900/1000, out 1/400000, req 1/1000, inflight 0/8`. Observed: the suite's own stubbed calls
   saturate the 1,000-request rolling window of the cross-process ledger and a test blocks for
   30 s on it. Inferred, not observed: under the default path that window is the one a real run
   uses, so a test run can rate-limit a live assessment and a live assessment can slow the
   suite. This is R-45 with a consequence attached.

### 3.2 `backend/assessment/prompts.py:1033` does not compile on the declared minimum Python, *blocking*

`pyproject.toml:13` declares `requires-python = ">=3.11"` and `pyproject.toml:50` sets
`target-version = "py311"`. Compiling every `backend/**/*.py` under CPython 3.11.18:

```
files failing to compile: 1
   ('backend/assessment/prompts.py', 1033, 'f-string expression part cannot include a backslash')
```

The line is `f"## PAPER {pmcid}{f' \u2014 {citation}' if citation else ''} \u2014 FULL TEXT\n"`:
a nested f-string carrying a `\u2014` escape inside the outer f-string's expression part, which
is PEP 701 syntax available only from 3.12. `ruff check` flags the same line
(`backend/assessment/prompts.py:1032:31: invalid-syntax`). An installation that honours the
declared floor fails at import of `backend.assessment.prompts`, which is reached from
`backend.assessment` and therefore from the API app. Nothing in the repository constrains the
interpreter to 3.12: `.venv/pyvenv.cfg` records 3.12 but is not committed, and
`tests/unit/__pycache__` carries cpython-311, -312 **and** -313 artefacts. This is precisely
the defect a CI job pinned to the declared version would have caught on its first run.

### 3.3 One DuckDB connection, shared by every thread, with three different behaviours across the declared dependency range, *blocking*

`db.py:406` creates one connection and every caller shares it. The connection is used from:
the event loop (every route handler, e.g. `app.py:1257, 1269, 1281, 1291`), the background job's
`asyncio.to_thread` stages, the eight-way full-text fetch wave (`fulltext.py:94` →
`epmc._fetch_fulltext_xml` → `store.get_cached_jats` / `store.cache_jats`, `epmc.py:433, 479`),
and the assessor's four nested `ThreadPoolExecutor` pools. DuckDB's Python connection is not
thread-safe; the documented remedy is a `cursor()` per thread.

Measured, same workload (8 threads × 200 `INSERT OR REPLACE` + 200 `SELECT count(*)`):

| duckdb | Behaviour | Rows written (expected 1,600) | Wall clock |
|---|---|---|---|
| **1.1.3** | **segmentation fault**, process exit 139 | - |, |
| **1.5.6** (the version in `.venv`) | serialises correctly | 1,600 | **47.4 s** |
| 1.5.6, `cursor()` per thread | correct and parallel | 1,600 | **18.0 s** |
| **2.0.0** (what `duckdb>=0.10` resolves to today) | **`ResourceInUseException: connection is busy with another call; it refuses instead of waiting, so use a separate connection from cursor()`** on 7 of 8 threads | **200** | - |

`pyproject.toml:25` declares `duckdb>=0.10` and no lockfile exists. The three rows above are all
inside that constraint. The consequences are specific and ordered:

1. **Today, on 1.5.6**, the connection is a global serialisation point. Every request handler and
   every worker thread queues behind it, and the measured penalty on a trivially parallel
   workload is 2.6×. This is the mechanism behind O-04's "ceiling nobody can see".
2. **On a fresh install resolving 2.x**, the refusal lands inside `fulltext._fetch_one`'s
   `except Exception as exc` (`fulltext.py:97-104`) and is recorded as
   `res.failures[pmcid] = ("upstream_error", str(exc))` (`fulltext.py:145`), counted against
   `consecutive_unavailable`, and five in a row raise `EpmcUnavailable`, so a database defect
   is reported to the user as *"Source temporarily unavailable: Europe PMC did not respond after
   several retries"* (`app.py:3787-3796`). A failure ledger whose whole purpose is to stop a
   defect from wearing another cause's clothes would be reporting an internal lock refusal as an
   absent literature source.
3. **A second worker cannot start at all.** Measured: a second process opening the same file
   raises `IOException: Could not set lock on file … Conflicting lock is held in … (PID n)`. So
   `uvicorn --workers 2` is not a configuration choice that is merely unwise; it fails at
   startup.

I did not observe (2) in a live Ponder run: I have no provider key and no network, so the
measurement is of the library at the versions the project permits, plus a static trace of the
call path. Treat the misattribution consequence as **provisional on a live run**; the library
behaviour itself is definite.

### 3.3b D-07 reproduced: in an environment built from the declared dependencies, every timestamp read fails, *blocking*

I hit this by accident while reading the live store, which makes it the cleanest possible
demonstration. Against `duckdb 1.5.6` in an interpreter with **no `pytz`**, which is what
`pip install -e .` from `pyproject.toml` alone produces, since `pytz` is not among its fourteen
declared runtime dependencies, every `SELECT` returning a `TIMESTAMPTZ` raises:

```
InvalidInputException: Required module 'pytz' failed to import …
  SELECT created_at FROM evaluations        FAIL
  SELECT timestamp  FROM user_validations   FAIL
  SELECT fetched_at FROM pmcid_cache        FAIL
  SELECT created_at FROM sessions           FAIL
  SELECT applied_at FROM schema_meta        FAIL
  SELECT CAST(created_at AS VARCHAR) …      OK
```

D-07 describes the exposure as "`get_validations` … and the accounts/session reads are the ones
observed". It is **every `TIMESTAMPTZ` column in the schema**, on all five tables that have one,
and the consequence is worse than the item states: `sessions.created_at` is on the
authentication path, so an installation built from the declared dependency set cannot sign a
user in, and `schema_meta.applied_at` is on the migration path. `schema_version(conn)`
(`db.py:238-242`) survives only because it selects `max(version)`, an INTEGER.

The reason nobody has seen it is that `pytz` arrives transitively in every environment anyone
has used: the project `.venv` has it via other packages, and so does the interpreter I ran the
suite in (`pytz 2026.5`). This is the exact failure mode R-02 exists to prevent, and it is a
second, independent demonstration, alongside §3.2 and §3.3, that the declared dependency set
does not describe a working installation.

**D-07: 🔲 open, upgrade to P0, scope wider than the item states.** The one-line fix (declare
`pytz`) is correct and should ship today; the CAST-at-the-boundary alternative the item
mentions is the honest one and is already the pattern in `db.py:1655-1662`.

### 3.4 Cancelling during topic generation raises `NameError`, *high*

`backend/assessment/topic_engine.py:125-131`:

```python
def _stop() -> bool:
    """Cooperative cancellation: no further topic call is started."""
    if cancel_check is not None and cancel_check():
        _p("⛔ Topic generation stopped at the user's request.")   # line 128
        return True
    return False
```

The enclosing function defines `_log`, not `_p`; there is no module-level `_p` either
(`hasattr(topic_engine, "_p")` is `False`). `ruff` reports it as
`backend/assessment/topic_engine.py:128:13: F821 Undefined name '_p'`. Reproduced live:

```
run_topics(record, client=object(), api_key="x", cancel_check=lambda: True, phase="all")
→ NameError: name '_p' is not defined
```

`_stop()` is called at the head of `run_topics` and at every topic boundary, and `assess()`
passes `cancel_check` through at `assessor.py:515` and `assessor.py:534`. So a user who presses
Stop once the run has reached the topic phase, which is most of a multi-minute assessment, 
gets a `NameError` out of `assess()`, which `_run_evaluation_job` catches at `app.py:3803` as a
generic `Exception`, not at `app.py:3797` as `JobCancelled`. The job's status, already set to
`cancelled` by `cancel_job`, is overwritten to `error` with the message `name '_p' is not
defined`, and the user-facing "Stopped, no further model or retrieval calls were made" line is
never appended. None of the 53 AOP cancellation tests can run (§3.1) and no non-AOP test covers
this path.

This is the cheapest high-severity fix in the lane: one identifier.

### 3.5 The SSE progress stream is destructive and unreplayable, *high*

`app.py:852-877`. After yielding, the generator does `_jobs[job_id]["progress"] = []`
(`app.py:864`). Three consequences, all reachable by an ordinary user:

- **Two viewers split the stream.** Two browser tabs on the same job each drain the buffer, so
  each sees roughly half the lines and neither sees the whole run.
- **A reconnect loses everything.** There is no `Last-Event-ID` handling, no event ids, no
  retained log. A dropped connection on a 40-minute assessment resumes with whatever has
  arrived since.
- **There is no heartbeat.** The generator yields only when there is progress. A stage that
  takes minutes without emitting looks to any intermediary proxy like an idle connection.

The run's full progress *is* retained separately in `_progress_log` and persisted onto the
record (`app.py:3777`), so the data exists; the transport throws it away. The owner's own
backlog names "the destructive SSE drain" (`notes.md`, section B), so the defect is known; this
report adds the locator and the two-viewer case.

### 3.6 `GET /jobs/{job_id}` returns the caller's provider API key, *blocking*

`app.py:880-884` returns `_jobs[job_id]` wholesale. That dict contains `api_key`, written at
`app.py:635` and again at `aop_routes.py:305`, holding the caller's own Anthropic key in clear
text. `backend/api/policy.py:65-67` classifies all three job routes as `signed_in` with **no
owner check**, so authorisation is "any signed-in user", not "the user who started this job".
The job id is a uuid4 and so not guessable, but it is handed to the client that started the run
and appears in AOP link records, so the key is one shared id away from any other account.

This directly contradicts Part II item 8, which records that "No endpoint leaks a key to the
browser, which was checked and is genuinely good". It does not contradict the owner's own
backlog, which lists "strip api_key from the job payload" and "owner-check the three job routes"
as blockers (`notes.md`, section A). I am reporting the locator and the policy line; the
security lane owns the framing.

### 3.7 There is no application log, *high for operations*

Grep for `basicConfig`, `dictConfig`, `logging.config`, `FileHandler` and `setLevel` across
`backend/`: **no match**. The application configures no logging at all. Measured under
uvicorn's own `LOGGING_CONFIG`:

```
root handlers: []        root level: 30 (WARNING)
backend logger effective level: WARNING   handlers: []   propagate: True
log.info("…")     → discarded
log.warning("…")  → "WARNING-LINE"   (bare, via logging.lastResort, no timestamp, no logger name)
```

So every `log.info` in the engine is dropped: the store opening, the migrations applied, the
snapshot load, "Fetching full text: …", each JATS cache hit, each job cancellation
(`app.py:3800`). What survives is WARNING and above, on stderr, with no timestamp, no level, no
logger name and no request or job id. `LOG_LEVEL` is documented in `.env.example:16` and read
**nowhere** in the codebase. `start.sh` redirects nothing to a file; `data/backend.log` and
`data/frontend.log` are from 2026-08-13 and stale.

O-05 asks for monitoring, retention and a runbook. It should first ask for a log.

### 3.8 Exports and reports render synchronously on the event loop, *medium*

`app.py:1255-1298`: `GET /evaluation/{id}/report` calls `render_report(record)`,
`/report.html` calls `_build_html_report(record)` (defined at `app.py:2229`, ~340 lines of
string building), `/aopwiki.html` calls `build_aopwiki_page_html`, `/aopwiki.zip` calls
`build_aopwiki_page_zip` (which builds a ZIP in memory), and `/docs-page` calls
`_build_docs_html` (`app.py:1306-2055`, ~750 lines). All five are `async def` with no
`asyncio.to_thread`, and each begins with `_store.get_evaluation(eval_id)`, a DuckDB read on
the loop, against the one connection a running assessment's worker threads may be holding
(§3.3). Each is therefore a stall of the single event loop, which also carries the SSE streams
of every in-flight run. The record payloads reach 2 MB (§2.5), so this is not a theoretical
cost.

The contrast is instructive: the job path is careful about this and says so
(`app.py:3667-3669`); the read path is not.

### 3.9 No shutdown path; the WAL is never checkpointed by the server, *medium*

No `on_event("shutdown")`, no `lifespan`, no `_store.close()` in `app.py`. `start.sh:43-51`
sends `SIGTERM` to the uvicorn process on Ctrl-C; uvicorn shuts the loop down and the process
exits with the DuckDB connection open and the WAL unflushed, and with any in-flight background
assessment simply killed mid-run, leaving no record and no ledger entry. `--reload`
(`start.sh:54`) does this on **every file save**, which is O-03's point, stated there as
dropped assessments; the uncheckpointed WAL is the second half of it. The `.wal` beside the
413 MB database is currently 1.28 MB.

### 3.10 Configuration is 39 settings, 15 documented, five of those dead, *medium*

24 environment knobs read directly in `backend/` and `scripts/`, plus 15 caps and flags resolved
through `settings_mgr`. `.env.example` documents 15 names. Of those 15, **five are read
nowhere**: `AOP_WIKI_API_BASE`, `CACHE_DIR`, `LOG_LEVEL` have no reader at all; `GEMINI_API_KEY`
is read only by `scripts/timing_harness.py`; `GEMINI_MODEL` only by a legacy branch in
`topic_engine.py`. And `.env.example:1` still declares `LLM_PROVIDER=gemini # gemini |
anthropic` as the first line of the example configuration for a product whose Gemini provider
was removed.

Undocumented anywhere an operator reads: `PONDER_AUTH`, `PONDER_DATA_DIR`, `PONDER_ADMIN_EMAIL`,
`PONDER_ADMIN_PASSWORD`, `SETTINGS_PATH`, `LLM_LEDGER_PATH`, `FETCH_CONCURRENCY`,
`PONDER_REPLAY`, `PARTIAL_RUN_THRESHOLD`, `PONDER_NON_ADJACENT_POLICY`, `ANTHROPIC_BASE_URL`,
`LLM_EST_OUTPUT_TOKENS`, `LLM_MAX_CONCURRENT`, `ENABLE_CONCURRENT_AXES`. Two of these decide
whether the instance is authenticated and how much concurrency it attempts.

`FETCH_CONCURRENCY` deserves separate mention: it sets the width of the thread fan-out onto the
shared DuckDB connection (§3.3), it is not in `RECOMMENDED_CAPS`, and it is therefore **not in
the run fingerprint**, so the one knob that governs the pipeline's internal concurrency is not
recorded with the run.

### 3.11 Settings are process-global, so one user's save changes everyone's run, *medium*

`settings_mgr.save_settings` writes `settings.json` and then pushes keys into `os.environ`
(`settings_mgr.py:277-294`). `get_cap` resolves `os.environ` first, then the caller's preset
contextvar, then `settings.json`, then the recommended default (`settings_mgr.py:297-339`). The
per-caller half is properly request-scoped; the environment half is not. A `POST /settings` by
one user mutates the process environment for every concurrent run, including model ids and the
installation API key. The caps are also reset to recommended on every startup
(`app.py:84`), so an operator's considered cap choices do not survive a restart.

A second, narrower case: `CURRENT_PRESET` is a `ContextVar`. `asyncio.to_thread` copies the
context, so it survives into the assessor; `concurrent.futures.ThreadPoolExecutor.submit` does
not, so any cap read inside the four nested pools (`assessor.py:1165, 1298, 1445, 1512`) sees
the installation default instead of the caller's preset. I did not enumerate which cap reads
occur inside those pools, so I state the mechanism and not a count. Not assessed at this depth.

### 3.12 Health is a constant, *medium*

`GET /health` returns `{"status": "ok"}` (`app.py:255-257`). It does not check that the store is
open, that the snapshot loaded, that the segmenter is installed (the startup hook merely logs an
error if it is not, `app.py:89-91`), or that the disk has room. `start.sh:61` gates the frontend
start on this endpoint, so "API is up" currently means "the process bound a port". For a
supervised deployment there is no readiness probe and no liveness distinction.

### 3.13 `_jobs` grows without bound and dies with the process, *low*

Nothing ever removes an entry from `_jobs`. Each holds the job's progress list, its evaluation
id, its error and the caller's key. A long-lived instance accumulates one entry per assessment
for the life of the process, and a restart loses every in-flight and completed job's state,
including the only record of a cancellation.

### 3.14 A new HTTP client per Europe PMC call, *low*

`epmc.py:380` (search), `epmc.py:460` (full text) and `epmc.py:587` (metadata) each construct
`httpx.Client(timeout=…)` inside a `with` block, per call. With `FETCH_CONCURRENCY=8` over a
60-paper corpus that is 60 TCP handshakes and 60 TLS negotiations where a shared pooled client
would use a handful. It is also the pattern that caused the deleted MeSH expansion defect
(R-12), so the shape is known to the project.

### 3.15 `ruff check` is red on the unmodified tree, *medium for the gate*

R-35 proposes adding `ruff check` to CI and asserts "both are green on the unmodified tree".
They are not. Under ruff's default rule set (`E4,E7,E9,F`), `ruff 0.17.1` reports **111 errors**;
under the broader set this version enables for the project's configuration, 424. The
substantive ones are the syntax error of §3.2, `F821 Undefined name '_p'` of §3.4, and three
further `F821`s in `app.py:679, 709, 741` naming `KeyEventStructure` and `KERStructure` in
annotations, `KERStructure` is not importable from `backend.models.aop` at all (confirmed:
`ImportError: cannot import name 'KERStructure' … Did you mean: 'AopStructure'?`), which is
inert only because `from __future__ import annotations` is in force. The remainder is import
hygiene. R-35 cannot be landed as written without either a cleanup commit or an explicit
`per-file-ignores` baseline, and that choice should be made deliberately instead of discovered
when the job first goes red.

---

## 4. The four questions this lane was asked

### 4.1 Is the R-11 divergence worse or better than the roadmap records?

**Better than the roadmap's status line in three specific respects, and still large.** The
2026-12-01 implementation pass closed more of it than R-11's text admits, and R-11's status is
now wrong in detail.

The CLI path **has gained**, since the status was written: `capture_fingerprint`
(`orchestrator.py:108-111`), a resolved absolute date window (`:120-121`), a `RetrievalSpec` for
the main arm (`:129-130`), a `FetchResult` and a corpus manifest written from the same
definition as the API path (`:145, 181-185`), `record.corpus_digest` and `corpus_hash`
(`:178-180`), `detect_cap_degradations` (`:209`), and full `cancel_check` plumbing
(`:45, 63-64, 116, 150-152, 194, 200, 212`). R-11's status asserts the CLI has "no topic
engine"; that was already untrue when it was written, because `run_topics` is called from inside
`assessor.assess()` (`assessor.py:511, 530`), which both paths call.

What the API path has and the CLI path does not, capability by capability:

| # | Capability | API locator | CLI |
|---|---|---|---|
| 1 | Two-step LLM search-query builder with a mechanism rationale | `app.py:3268-3279` | `f"{up_ke.title} {dn_ke.title}"`, `orchestrator.py:118` |
| 2 | Per-axis topic queries | `app.py:3291-3292` | absent |
| 3 | Per-axis retrieval arms (one search per axis) | `app.py:3330-3339, 3357` | absent |
| 4 | Date-relaxed §3G-i biological-plausibility arm | `app.py:3330-3339` | absent |
| 5 | `article_types` / PUB_TYPE filter | `app.py:3244, 3301-3316` | no `article_types` argument at all |
| 6 | Review post-filter and the `review_excluded` PRISMA bucket | `app.py:3470-3481` | absent |
| 7 | Reserved secondary full-text slots (axis 25 %, BP-relaxed 20 %) | `app.py:3531-3533` | strict rank order, `orchestrator.py:147` |
| 8 | Concurrent full-text wave | `app.py:3550-3556` | serial per-article loop, `orchestrator.py:147-175` |
| 9 | Failure ledger: per-paper `record_failure` | `app.py:3565-3567` | absent |
| 10 | `build_unread_papers` / `RunCompleteness` | `app.py:3731` | absent |
| 11 | Grounding diagnostics session | `app.py:3627` | passes `diagnostics=None` |
| 12 | Statement-bank seeding | `app.py:3637-3641` | passes no `seed_statements` |
| 13 | PubMed coverage audit | `app.py:3753-3756` | absent |
| 14 | Full PRISMA vocabulary + `prisma_schema_version` | `app.py:3651-3654` | three counts, `orchestrator.py:203-206` |
| 15 | `progress_log` persisted on the record | `app.py:3777` | `progress_cb` only, nothing stored |
| 16 | Project scoping on save | `app.py:3780` | `save_evaluation(record)`, no project |
| 17 | `[STEP]` ladder markers for the UI | `app.py:3166` | absent |

And what the CLI has that the API does not: a Markdown report written to `output/`
(`orchestrator.py:215-218`), an XSD-validated XML export written to a file with its warnings
(`:220-226`), and `store.close()` (`:228`).

**Seventeen against three.** The divergence has narrowed on provenance and widened on evidence:
both paths now write a `RetrievalSpec` and a manifest, but the CLI's spec describes a *different
search*, one bare query, no filter, no arms, so two records that both carry
`len(retrieval_specs) == 1` are not comparable, and a reader cannot tell from the record which
engine produced it. R-11's acceptance test ("identical `spec_sha256`") is unachievable until the
extraction happens, by construction: `spec_sha256` hashes the issued query, and the two paths
issue different queries.

**Call: 🔲 open, status line stale, and the item is now more valuable than when it was written**,
because the fingerprint it would reconcile is present on both sides and only the pipeline above
it diverges.

### 4.2 Does CI gate the backend today?

**No, and the file says so itself.** `.github/workflows/ci.yml` is 31 lines and defines exactly
one job, `frontend`, on `push` and `pull_request`:

```
steps: checkout · setup-node@v4 (node 20, npm cache) · npm ci
       · npm run typecheck   (tsc --noEmit)
       · npm run build       (tsc && vite build)
       · a grep asserting VITE_PONDER_FIXTURES is not set in any committed .env*
```

Lines 3-4 of the file read: "FE-01, frontend typecheck and build on every push. The backend
half of roadmap item R-01 (ruff + pytest) is a separate job to be added with that item." There
is no `pytest`, no `ruff`, no Python setup step, and no `npm test` step. `Makefile:16` defines
`ci: typecheck test` locally but nothing in CI calls it, and `make lint` does not exist. So 84
backend modules and 33,778 lines, including the whole assessment engine, are gated by nothing, 
and the two defects in §3.2 and §3.4 are what that absence costs, measured.

**R-35: 🔲 open, confirmed, and its acceptance clause is wrong** (§3.15).

### 4.3 Is the replay path sound?

**The cache is fixed. The replay is still not wired to it.** R-07 landed properly: `pmcid_cache`
is now `PRIMARY KEY (pmcid, jats_sha256)` (`db.py:77-83`), arriving as a numbered migration, and
`cache_jats` (`db.py:1577-1593`) retains `INSERT OR REPLACE` but, as its own docstring argues
correctly, under that key it "can therefore only ever rewrite bytes identical to those already
there". The roadmap's "Current position" claim that "an ordinary refresh run silently rewrites
the corpus a later replay will read" (lines 119-124) is **no longer true**.

What is still missing is the addressing. `get_cached_jats(pmcid, sha=None)` returns the
**newest** revision when no sha is given (`db.py:1595-1613`), and `fetch_fulltext_xml` accepts
`pinned_sha` (`epmc.py:408-425`) and raises `ReplayCacheMiss` when a pinned revision is absent
(`epmc.py:438-445`). **Nothing in `backend/` ever passes `pinned_sha`**: grep returns the
definition, two internal references, and two call sites, both in
`tests/unit/test_jats_cache.py:94, 107`. So `PONDER_REPLAY=1` today replays "whatever the cache
holds now, newest revision", not "the bodies that run read". The pins exist
(`record.corpus_digest`, populated at `app.py:3561` and `orchestrator.py:178`); no replay reads
them.

There is also no `corpus_mode`, no `replay_of`, no `corpus_diff`, no `CorpusReplayError` and no
`tests/integration/test_pipeline_replay.py` (`tests/integration/` contains `__init__.py` only).

**R-07: ✅ done, confirmed. R-10: 🟡 partial, the half that remains is now exactly "pass the
recorded digest", which is a much smaller job than the status implies.**

### 4.4 Can the suite be run from a clean checkout?

**No, and the obstacle is not only the venv path.** What a new contributor finds:

- `pyproject.toml` with lower bounds only (one exact pin, `pysbd==0.3.4`, `:21`) and
  `requires-python = ">=3.11"`.
- **No lockfile of any kind.** No `uv.lock`, `poetry.lock`, `requirements.txt`,
  `requirements-dev.txt`, `Pipfile.lock` or `conda-lock.yml` at the root. The only lockfile in
  the repository is `frontend/package-lock.json` (plus a stray 85-byte root `package-lock.json`
  that `.gitignore:20` excludes).
- `Makefile:5, 11` hard-code `.venv/bin/python`, and `.venv` is gitignored. On any machine
  without that exact venv, `make test` and `make dev-backend` fail with "No such file or
  directory".
- `start.sh:23-24` names the recovery in its error message:
  `uv venv --python 3.12 .venv && uv pip install -e '.[dev]'`. That is the real instruction, and
  it lives in a `die()` string, not in the README.
- Following the **declared** floor of 3.11 produces an environment in which the package does not
  import (§3.2).
- `tests/fixtures/aop/` is empty, so 53 tests error at setup even once the environment works
  (§3.1).
- **D-07 reproduced** (§3.3b): in a pytz-free interpreter every `TIMESTAMPTZ` read on all five
  tables that have one fails, including the session read authentication depends on. An
  installation that follows the declared dependency set cannot sign a user in.

So the honest answer to R-36 is: a contributor must (a) install `uv`, (b) know to pick 3.12 and
not the declared 3.11, (c) run the command printed only in a shell script's failure branch, (d)
accept an unpinned resolution that may give them duckdb 1.1.3, 1.5.6 or 2.x with three different
concurrency behaviours (§3.3), and (e) still see 53 errors. **R-36: 🔲 open, confirmed, and
understated**, it is written as a venv-path problem and is in fact an environment-definition
problem.

### 4.5 Does the run fingerprint cover what reproducibility needs?

**It covers more than any comparable project would, and three of its fields are not what a
reader would assume.**

Present and correct (`run_provenance.py:73-151`, `models/evaluation.py:433-486`): provider,
per-role model ids, 11 caps from an explicit tuple, feature flags iterated from
`RECOMMENDED_FLAGS` so a newly registered flag is captured automatically (`:93-98`, the
comment explains the ENABLE_CONCURRENT_AXES bug this fixed), the named preset only when every
cap matches, `code_version` from `backend/version.py` (`APP_VERSION = "0.2.0"`, asserted equal
to `pyproject.toml`), git commit, dirty flag, diff sha256, prompt hashes and the bundle sha,
decoding parameters with an explicitly false `temperature_applied`, the retrieval embedding
model name, the span segmenter version, the quote window, the agent profiles, the extraction
worker count, and the corpus hash.

Gaps, in order of how much they matter:

1. **`python_version` and `lock_hash` are absent** from every stored record (confirmed on the
   twelve newest, §2.6). Given §3.2 and §3.3, the interpreter version and the resolved
   dependency set are not decoration: they decide whether the code runs at all and how the store
   behaves under concurrency. These are the two fields the item named and are the two still
   missing.
2. **`FETCH_CONCURRENCY` is not captured** (§3.10) even though it sets the fan-out width.
3. **`git_commit` is `ba415d1` on every record**, four months stale, with `git_dirty=True` and
   a diff sha that covers tracked modifications only, `_git_state` takes `git diff HEAD`
   (`run_provenance.py:65`), which does not include the 167 untracked paths that carry most of
   the provenance subsystem. The field that exists to identify the code describes the wrong
   code, and Part II item 1 says so.
4. **`retrieval_specs` is empty on every stored record and `corpus_manifest` has zero rows**
   (§2.5, §2.6), so the R-05 provenance that the 2026-12-01 pass marked done has never been
   produced by a run. Code-complete, live-unexercised.
5. `_git_state` shells out to `git status --porcelain` and `git diff HEAD` on every run start
   (`run_provenance.py:51-66`) with a 10-second timeout, caught broadly. Low cost at this tree
   size, worth knowing it is on the hot path.

**On the 197-entry dirty-path list (R-34): confirmed on live records, with a correction.** The
three newest fingerprinted records carry `git_dirty_paths` of length **192, 192 and 150**, not
197, and not a constant, which is the item's own point: the field changes whenever an unrelated
file is touched, so it cannot group runs. Today's tree would store **233**. At roughly 40 bytes
a path that is ~9 KB per record in a mean 178 KB payload, so the storage cost is about 5 %; the
real cost is that `git_diff_sha256` was added to group runs and this field defeats it.

**R-08: ✅ done, correctly. R-34: 🔲 open, confirmed, 192 measured, 233 today.**

---

## 5. Status calls on the roadmap items in scope

"Ran" means the call rests on something I executed; "read" means source inspection only.

| Item | Roadmap | My call | Basis | Ran/read |
|---|---|---|---|---|
| **R-01** Land the tree and stand up CI | 🟡 partial | 🟡 partial, **worse** | tree is 233 paths, not 197; CI still frontend-only (`ci.yml:9-31`); no `make lint`; README:31 still `--port 8000` | ran (`git status`), read |
| **R-02** Pin the environment | 🔲 open | 🔲 open, **P0 not P1** | no lockfile of any kind; `duckdb>=0.10` spans segfault / serialise / refuse (§3.3); `sentence-transformers>=3.0` unpinned by version and revision | **ran** |
| **R-03** Recorded offline fixtures | 🟡 partial | 🟡 partial | `tests/integration/` is `__init__.py` only; no socket guard; `tests/fixtures/aop/` is **empty** and 53 tests error on it | **ran** |
| **R-04** Phase-0 regression script | 🔲 open | 🔲 open | no `scripts/phase0_regression.py`, no `reports/phase0/`; `scripts/` holds four other scripts | read |
| **R-05** Retrieval spec + manifest | ✅ done | 🟡 **partial, correction** | code and DDL complete; `corpus_manifest` has **0 rows** and `retrieval_specs` is empty on all 62 stored records | **ran** |
| **R-06** Absolute date window | ✅ done | ✅ done | `resolve_date_range` is the single clock read; both entry points resolve once at job start (`app.py:3309`, `orchestrator.py:120`) | read |
| **R-07** Content-address the JATS cache | ✅ done | ✅ done | `PRIMARY KEY (pmcid, jats_sha256)` (`db.py:82`); `INSERT OR REPLACE` can only rewrite identical bytes | read |
| **R-08** Run fingerprint | ✅ done | ✅ done, two fields open | both entry points stamp it; `python_version` and `lock_hash` absent on all records; `FETCH_CONCURRENCY` uncaptured | **ran** |
| **R-10** Replay / refresh | 🟡 partial | 🟡 partial, **cheaper than stated** | cache is fixed; **nothing passes `pinned_sha`** outside tests; no `corpus_mode`/`replay_of`/`corpus_diff` | **ran** (grep) |
| **R-11** One pipeline, two entry points | 🔲 open | 🔲 open, **status stale** | 17 capabilities on the API side absent from the CLI, 3 the other way; CLI *does* have the fingerprint, the manifest and the topic engine (§4.1) | read |
| **R-13** Date-relaxed BP papers | ✅ done | ✅ done | `reserve_secondary_slots` + manifest arm tags; API path only | read |
| **R-14** Fail loud | 🟡 partial | 🟡 partial, **and contradicted** | `failure_ledger` is good and well-reasoned, but §3.3 shows a store defect classified as `upstream_error`, and §3.4 shows a cancellation classified as `error` | **ran** |
| **R-15** One shared embedding model | 🔲 open | 🔲 open | `SentenceTransformer(_MODEL_NAME)` per store (`passage_store.py:58`), per bank ranking call (`statement_bank.py:140`), one store per shard (`assessor.py:1498`); no `backend/retrieval/embeddings.py` | read |
| **R-21** Corpus drift measurement | 🔲 open | 🔲 open | no `scripts/corpus_drift.py`, no drift table in `docs/` | read |
| **R-23** Multi-source retrieval abstraction | 🔲 open | 🔲 open | `backend/retrieval/sources/` absent; no `id_map` table in the DDL | read |
| **R-24** PubMed coverage audit | ✅ done | ✅ done, test still absent | `pubmed_coverage.py` honours its constraints; no `tests/unit/test_pubmed_coverage.py` in the 59 test modules | **ran** (collection) |
| **R-30** Documentation claim audit | 🟡 partial | 🟡 partial | `.env.example:1` still `LLM_PROVIDER=gemini`; `README.md:31` still port 8000; five documented knobs read nowhere | **ran** |
| **R-32** Reference run asserts an impossible property | 🔲 open | 🔲 open | `tests/fixtures/reference_run/ker302_reference_diff.json` present; `scripts/reference_run.py` unchanged | read |
| **R-33** Unlocked counter read-modify-write | 🔲 open | 🔲 open | `EXTRACTION_WORKERS` pool at `assessor.py:1165`; a `verify_lock` exists at `:1189` for verification but not for the counters | read |
| **R-34** 197-entry dirty-path list | 🔲 open | 🔲 open, **measured** | live records carry 192/192/150; today's tree would store 233 | **ran** |
| **R-35** No backend test gate | 🔲 open | 🔲 open, **acceptance wrong** | `ci.yml` has one job; `ruff check` is **red** on the unmodified tree (111 errors, default rules) | **ran** |
| **R-36** Suite not runnable from a clean checkout | 🔲 open | 🔲 open, **understated** | no lockfile; `make test` hard-codes `.venv/bin/python`; the declared 3.11 cannot import the package (§3.2); 53 fixtures missing | **ran** |
| **R-38** Prompt-bundle hash coverage | 🔲 open | 🔲 open, not re-derived | LLM lane owns it; I confirm `prompt_hashes` is in the fingerprint and did not re-audit coverage | read |
| **R-44** Suite runs under a removed provider | 🔲 open | 🔲 open | `tests/conftest.py:25` sets `LLM_PROVIDER=gemini` autouse; the suite's 843 passes are all under that alias | **ran** |
| **R-45** Suite is not hermetic | 🔲 open | 🔲 open, **confirmed, writer identified** | the ledger appeared under the resolved data directory during my run, and `ledger_path()` defaults it to `data/`; a test blocked 30 s on the RPM window the suite itself saturated (§3.1) | **ran** |
| **R-46** A failed arm records no spec | 🔲 open | 🔲 open | unchanged; and moot today because no record has any spec at all | **ran** |
| **R-47** Read extraction counters over live runs | 🔲 open | 🔲 open | needs a key and a network; out of scope for this audit | - |
| **R-48** Sweep must cover extension prompts | 🔲 open | 🔲 open | `_EXTENSION_MODULES` present in `prompt_registry.py`; R-38's sweep does not exist | read |
| **R-49** Bank-blind extraction cost | 🔲 open | 🔲 open | needs live runs | - |
| **D-07** `TIMESTAMPTZ` reads require undeclared `pytz` | 🔲 open | 🔲 open, **P0, wider than stated** | reproduced: all five `TIMESTAMPTZ` columns fail in a pytz-free interpreter, including `sessions.created_at` on the authentication path (§3.3b) | **ran** |
| **R-50** `package-lock.json` lacks the declared test runner | 🔲 open | 🔲 open, **worse than stated** | `grep -c vitest frontend/package-lock.json` = **0**; `frontend/package.json` declares no vitest and no `test` script; `frontend/vitest.config.ts` **does not exist**; `node_modules/vitest` absent; but 11 test files and `frontend/src/test/setup.ts` are committed | **ran** |
| **O-01** No backup or restore | 🔲 open | 🔲 open, **sized** | no `scripts/backup_db.py`, no `make backup`; the file is 413 MB of which 185 MB is re-fetchable JATS and ~14 MB is irreplaceable (§2.5) | **ran** |
| **O-02** Secret beside the data; default admin password | 🔲 open | 🔲 open | `data/secret.key` 32 bytes 0600 beside the DB; `db.py:200-209` fallback `adminponder` with `must_change_password` | read |
| **O-03** Development server would serve a public instance | 🔲 open | 🔲 open, **worse** | not only `--reload`: there is **no serving path for the built frontend at all** (no `StaticFiles`, no container, no proxy config), and no shutdown handling (§3.9) | **ran** (grep) |
| **O-04** Concurrency ceiling undeclared and unenforced | 🔲 open | 🔲 open, **mechanism now identified** | the ceiling is the single DuckDB connection, measured (§3.3); `_jobs` is per-process; no cap, no queue, no refusal | **ran** |
| **O-05** No monitoring or recovery procedure | 🔲 open | 🔲 open, **and prior**: there is no log to monitor | no logging configuration anywhere; `log.info` discarded (§3.7) | **ran** |
| **O-06** Staging instance with an instance identity | 🔲 open | 🔲 open | no environment field in `app_info.py` or `appInfo.ts`; the knobs exist, the identity does not | read |
| **O-07** AOP routes not project-scoped | 🔲 open | 🔲 open, **and broader** | `policy.py:65-67` classifies the three **job** routes `signed_in` with no owner check either, and `GET /jobs/{id}` returns the API key (§3.6) | read |
| **G1** Code under control | - | **not met** | R-01, R-35, R-36 all open; §3.2 and §3.4 are what the missing gate costs | **ran** |
| **G2** Inputs pinned | - | **not met** | R-07 done, R-05 code-complete but live-unexercised, R-02 open and now P0, R-06 done | **ran** |
| **G5** Fit to be used by others | - | **not met** | O-01 and O-03 open; add §3.6 (key in the job payload) and §3.7 (no log) to the gate | **ran** |

---

## 6. Corrections to the record

1. **Verification basis, line 156**, "No test suite was executed." The suite **can** be
   executed: `.venv-agent/bin/python -m pytest tests/unit` runs it in 227-259 s. Result: 843
   passed, 23 failed, 1 skipped, 53 errors. Future screenings should not repeat the claim.
2. **R-01 status**, "git status --porcelain = 197 paths (134 '??', 59 ' M', 4 ' D')". Today it
   is **233** (167 `??`, 62 ` M`, 4 ` D`). The tree is drifting further from HEAD, not closer.
3. **R-34**, "a 197-entry dirty-path list in every evaluation record". Live records carry
   **192, 192 and 150**; the figure is not constant, which strengthens the item. A record
   written today would carry 233.
4. **R-05, status 2026-12-01 "✅ done"**, the code and the migration are there, but
   `corpus_manifest` has **0 rows** and `retrieval_specs` is empty on **all 62** stored
   evaluations. No run has exercised either. Downgrade to 🟡 partial with the note "code
   complete, never produced by a run".
5. **R-11 status**, "no topic engine", "no run_fingerprint", "no failure ledger, no
   degradations" for the CLI path. Two of those four are now false: `run_topics` runs inside
   `assessor.assess()` (`assessor.py:511, 530`) on both paths, and the CLI stamps the
   fingerprint and calls `detect_cap_degradations` (`orchestrator.py:109, 209`). The failure
   ledger and the statement bank are genuinely absent. See §4.1 for the current 17-against-3
   inventory.
6. **Current position, lines 119-124**, "`cache_jats` does `INSERT OR REPLACE`, so an ordinary
   refresh run silently rewrites the corpus a later replay will read. **Replay is unsound until
   the cache is keyed by digest.**" The cache **is** now keyed by digest
   (`db.py:77-83`); the statement is stale. Replay remains unsound for a different and smaller
   reason: no caller passes `pinned_sha`.
7. **Part II item 16**, "The whole migration mechanism is seven `ADD COLUMN` statements
   replayed on open, with failures swallowed into `log.debug`." Replaced: `db.py:133-292` is a
   numbered, recorded, fail-loud runner; the live database records schema version 5. Item 16 is
   largely done; what remains is D-01's own acceptance test.
8. **Part II item 8**, "No endpoint leaks a key to the browser, which was checked and is
   genuinely good." `GET /jobs/{job_id}` (`app.py:880-884`) returns `_jobs[job_id]`, which
   contains `api_key` (`app.py:635`, `aop_routes.py:305`). The claim is false as written. The
   owner's own backlog already names it (`notes.md`, section A).
9. **P-16 status 2026-12-01 "🟡 partial, vitest 2.1.9 with jsdom … configured in
   `frontend/vitest.config.ts` … and wired into CI … 41 tests across four files"**, the tree
   contradicts every clause of that sentence. `frontend/vitest.config.ts` does not exist;
   `frontend/package.json` declares no vitest, no jsdom, no testing-library and no `test`
   script; `grep -c vitest frontend/package-lock.json` is 0; `frontend/node_modules/vitest` is
   absent; `ci.yml` has no test step. What **is** there: `frontend/src/test/setup.ts` and
   **eleven** test files, not four. The tests were written; the runner was never declared. This
   is the FRONTEND lane's item, but it is a topic-2 release-engineering claim and it is wrong on
   disk.
10. **R-35 acceptance**, "both are green on the unmodified tree". `ruff check` is **red**: 111
    errors under the default rule set, including one genuine syntax error and four `F821`s.
11. **O-01 problem statement**, "data/causality.duckdb is 396 MB". It is now **413,413,376
    bytes (394 MiB / 413 MB)** with a 1.28 MB `.wal`. More usefully: 185 MB of that is
    `pmcid_cache.jats_xml`, which is re-fetchable, and only ~14 MB is irreplaceable.
12. **O-04 evidence**, "Not re-measured under load in this screening." It has now been measured
    at the layer that actually binds (§3.3), though still not with a live multi-user load test.
13. **`.env.example`**, line 1 declares `LLM_PROVIDER=gemini` as the default for a product
    whose Gemini provider was removed, and `AOP_WIKI_API_BASE`, `CACHE_DIR` and `LOG_LEVEL` are
    read nowhere in the codebase. R-30 names the `.env.example` provider claim; it does not name
    the three dead keys.
14. **`tests/fixtures/aop/`**, referenced by 53 tests, committed as an **empty directory**.
    Nothing in the roadmap records this.
15. **D-07**, "existing readers are exposed, `get_validations` (`user_validations.timestamp`)
    and the accounts/session reads are the ones observed". Reproduced and wider: **all five**
    `TIMESTAMPTZ` columns fail in a pytz-free interpreter (`evaluations.created_at`,
    `user_validations.timestamp`, `pmcid_cache.fetched_at`, `sessions.created_at`,
    `schema_meta.applied_at`), so an installation built from the declared dependency set cannot
    sign a user in. Raise from P1 to P0.
16. **No assessment has been run since 2026-10-26.** The newest stored evaluation is dated
    2026-10-26 12:33 UTC, which is before the 2026-12-01 implementation pass. Every "Status
    2026-12-01 (implemented)" line in the roadmap therefore rests on unit tests alone, with no
    record in the store produced by the changed code. This is not a defect; it is a fact about
    the evidence base that the roadmap's own verification-basis section should state.

---

## 7. What the roadmap does not cover

1. **No deployment target is named anywhere.** The roadmap has an O-track about running the
   current thing more safely (no reloader, a backup, a ceiling, a staging copy) and no item that
   asks *what shape the deployment is*: container or host process, who terminates TLS, where the
   data lives, what restarts it. O-03's acceptance is "a documented production command", which
   is a script, not an architecture. §8.1 proposes the decision.
2. **Nothing covers the store's concurrency contract.** O-04 names "one shared DuckDB
   connection" as a *decision to be made* and never states the invariant. The measured
   behaviour (§3.3) is a correctness issue, not a capacity one, and it is unpinned by any test.
3. **There is no item for application logging.** O-05 asks for monitoring and retention on top
   of a system that emits no application log at all (§3.7). The prerequisite is missing.
4. **No item covers the SSE transport's correctness**, the destructive drain, the absent
   replay, the absent heartbeat. P-02 covers the ladder in the interface; the server side of it
   is unowned, though the owner's backlog names it.
5. **No item covers shutdown.** Not graceful drain of in-flight jobs, not WAL checkpointing, not
   closing the store. O-03 covers "do not restart on an editor save"; it does not cover
   "restart cleanly on purpose".
6. **No item covers the configuration surface as a surface.** R-30 audits documentation claims;
   nothing enumerates the 39 settings, states which are operator-facing, or fails when a
   documented key has no reader. O-06(b) asks for an `.env.staging.example` enumerating the
   knobs, which is the right instrument aimed at the wrong instance.
7. **No item covers the resource footprint of a deployment.** `.venv` is **5.8 GB**, 
   `sentence-transformers` pulls `torch 2.14.1` and the full NVIDIA CUDA stack (fourteen
   `nvidia_*` distributions) onto a CPU-only desktop, for one 80 MB MiniLM embedding model.
   R-15 touches this from the "load it once" angle only.
8. **No item owns the per-caller configuration boundary.** `CURRENT_PRESET` and `CURRENT_API_KEY`
   are request-scoped, but caps also resolve from `os.environ`, which `POST /settings` mutates
   process-wide (§3.11). Which settings are per-caller and which are per-installation is
   undecided and undocumented.
9. **No readiness or liveness contract** (§3.12). O-05 implies monitoring; nothing defines what
   "healthy" means.
10. **No retention or growth policy for `pmcid_cache`.** 962 bodies is 185 MB; the corpus is
    append-only by design (R-07, correctly), so it grows without bound on a desktop disk, and
    the backup item inherits that growth.

---

## 8. New items

Lane prefix `CS`; renumber centrally. Effort: S ≤ half a day, M ≤ three days, L more.

- **[CS-01] `backend/assessment/prompts.py:1033` does not compile on Python 3.11, the declared minimum** · P0 · S · 🔲 open
  *Problem:* `pyproject.toml:13` declares `requires-python = ">=3.11"` and `pyproject.toml:50` sets `target-version = "py311"`, but line 1033 nests an f-string carrying a `\u2014` escape inside the outer f-string's expression part, which is PEP 701 syntax introduced in 3.12. Compiling every `backend/**/*.py` under CPython 3.11.18 fails on exactly this file with `f-string expression part cannot include a backslash`. An installation that honours the declared floor cannot import `backend.assessment.prompts`, and therefore cannot start the API. `tests/unit/__pycache__` carries 3.11, 3.12 and 3.13 artefacts, so the suite has been run under an interpreter that cannot load the package.
  *Change:* Either lift the floor to `>=3.12` in `pyproject.toml` and `target-version = "py312"`, stating 3.12 as the canonical interpreter in the README, or rewrite line 1033 to hoist the nested f-string into a local (`paper_cite = f" \u2014 {citation}" if citation else ""`). Do both if the floor stays at 3.11. Pin the CI job (R-35) to the declared floor so the two cannot disagree again.
  *Accept:* `tests/unit/test_python_floor.py`, compiles every file under `backend/` with `compile(source, path, "exec")` under the interpreter CI runs, and asserts zero `SyntaxError`; CI runs the suite on the lowest version `requires-python` permits and is red if any module fails to compile there.
  *Deps:* none · *Blocks:* R-02, R-35, R-36

- **[CS-02] Cancelling during topic generation raises `NameError` instead of stopping** · P0 · S · 🔲 open
  *Problem:* `backend/assessment/topic_engine.py:128` calls `_p(...)` inside `_stop()`; the enclosing scope defines `_log`, and no module-level `_p` exists. Reproduced live: `run_topics(record, cancel_check=lambda: True)` raises `NameError: name '_p' is not defined`. `assess()` passes `cancel_check` to `run_topics` at `assessor.py:515` and `:534`, so a Stop pressed once the run reaches the topic phase, most of a multi-minute assessment, leaves `assess()` through the generic handler at `app.py:3803` instead of the `JobCancelled` handler at `app.py:3797`. The job is recorded as `error` with the message `name '_p' is not defined`, and the "Stopped, no further model or retrieval calls were made" line is never written. Every AOP cancellation test errors at setup (CS-09), and no other test covers this path.
  *Change:* Rename the call to `_log`. Then add the missing coverage: one unit test per cancellable stage boundary asserting `JobCancelled` (or a clean cooperative return), not a generic exception.
  *Accept:* `tests/unit/test_topic_cancellation.py`, `run_topics(record, cancel_check=lambda: True)` returns without raising and appends the stop line to the progress callback; a parametrised test over the stage boundaries in `assess()` asserts that a cancel at each one surfaces as `JobCancelled` and that `_run_evaluation_job` sets `status == "cancelled"`, never `"error"`.
  *Deps:* CS-09 for the AOP half

- **[CS-03] One DuckDB connection is shared by every thread, and the declared dependency range spans a segfault, a serialisation and a refusal** · P0 · M · 🔲 open
  *Problem:* `backend/store/db.py:406` creates one `duckdb.connect(path)` and every caller shares it: the event loop (`app.py:1257, 1269, 1281, 1291` and every other handler), the background job's `asyncio.to_thread` stages, the eight-wide full-text wave (`fulltext.py:94` → `epmc.py:433, 479`), and four nested `ThreadPoolExecutor` pools in the assessor (`assessor.py:1165, 1298, 1445, 1512`). DuckDB's Python connection is not thread-safe; the documented remedy is one `cursor()` per thread. Measured on 8 threads × 200 writes + 200 reads: **duckdb 1.1.3 segfaults** (exit 139); **1.5.6, the version in `.venv`, serialises** and takes 47.4 s where a cursor per thread takes 18.0 s; **2.0.0, which `duckdb>=0.10` resolves to today, refuses 7 of 8 threads** with `ResourceInUseException: connection is busy with another call`. On 2.x the refusal lands in `fulltext.py:97`'s `except Exception`, is stored as `("upstream_error", …)` at `fulltext.py:145`, counts toward `consecutive_unavailable`, and after five raises `EpmcUnavailable`, so the user is told *"Source temporarily unavailable: Europe PMC did not respond"* for a database lock. A second process cannot open the file at all (`IOException: Could not set lock on file … Conflicting lock is held in … (PID n)`), so `--workers 2` fails at startup.
  *Change:* Give `CausalityStore` a `threading.local` cursor: `self.conn` stays the owning connection, and every read/write method goes through a `_cur()` property returning a per-thread `self.conn.cursor()`. Pin `duckdb` to an exact version in the lockfile (R-02) and add a lower bound to `pyproject.toml` that excludes the segfaulting range. Classify a `duckdb` exception in `failure_ledger.classify` as its own kind so a store defect can never be recorded as an upstream one.
  *Accept:* `tests/unit/test_store_concurrency.py`, 8 threads each performing 200 `cache_jats` + `get_cached_jats` against one `CausalityStore` complete with zero exceptions and exactly 1,600 rows, and assert that no two threads share a cursor object; `tests/unit/test_failure_ledger.py` asserts a `duckdb.Error` classifies as `store_error`, never `upstream_error`.
  *Deps:* R-02 · *Blocks:* O-04, O-03

- **[CS-04] `GET /jobs/{job_id}` returns the caller's provider API key, and the three job routes have no owner check** · P0 · S · 🔲 open
  *Problem:* `app.py:880-884` returns `_jobs[job_id]` unfiltered. That dict holds `api_key`, written at `app.py:635` and `aop_routes.py:305`, in clear text. `backend/api/policy.py:65-67` classifies `GET /jobs/{job_id}`, `GET /jobs/{job_id}/stream` and `POST /jobs/{job_id}/cancel` as `signed_in`, so authorisation is "any signed-in account", not "the account that started this job". The id is a uuid4, so this needs an id to leak instead of a guess, but the id is returned to the client, carried in AOP link records and written into progress. Part II item 8's claim that no endpoint leaks a key is false as written.
  *Change:* Return an explicit projection of the job (`status`, `progress`, `evaluation_id`, `error`, `cancelled`) and never the whole dict; keep the key out of `_jobs` entirely by holding it in a side map keyed by job id that no route reads. Add `user_id` to the job record and an owner check to all three routes, 404 for a non-owner as the rest of the policy does.
  *Accept:* `tests/unit/test_job_routes.py`, the `GET /jobs/{id}` response body contains no key material for any field (assert `api_key` absent and no value matching `sk-`), a second account receives 404 on another account's job id for all three routes, and the owner still receives 200.
  *Deps:* O-07's middleware work is adjacent but not required

- **[CS-05] The SSE progress stream is destructive, unreplayable and has no heartbeat** · P1 · M · 🔲 open
  *Problem:* `app.py:852-877` polls `_jobs[job_id]["progress"]` every 0.5 s and clears it after yielding (`app.py:864`). Two viewers on one job each drain the buffer and each see part of the run. A dropped connection resumes with no history: there are no event ids, no `Last-Event-ID` handling and no retained log on the server side of the stream. There is no keepalive, so a stage that is silent for minutes looks idle to any intermediary. The full log does exist (`_progress_log`, persisted at `app.py:3777`); the transport discards it.
  *Change:* Keep `progress` as an append-only list with a monotonic index; have the stream track a per-connection cursor and emit `id:` with each event; honour `Last-Event-ID` on reconnect by replaying from that index; emit a comment keepalive every 15 s. Clear the list when the job is reaped, not when it is read.
  *Accept:* `tests/unit/test_job_stream.py`, two concurrent consumers of one job each receive every progress line in order; a consumer that disconnects after line N and reconnects with `Last-Event-ID: N` receives lines N+1 onward and no duplicates; a job that emits nothing for 20 s still produces at least one keepalive frame.
  *Deps:* CS-15 for reaping

- **[CS-06] The application configures no logging, so every `log.info` is discarded** · P1 · S · 🔲 open
  *Problem:* There is no `logging.basicConfig`, `dictConfig` or handler configuration anywhere in `backend/` (grep over `basicConfig|dictConfig|logging.config|FileHandler|setLevel` returns nothing). Measured under uvicorn's own `LOGGING_CONFIG`: the root logger has no handlers and level WARNING, `backend.*` loggers have no handlers and propagate, so `log.info` is dropped and `log.warning` emerges only through `logging.lastResort` as a bare line with no timestamp, level or logger name. Discarded today: store open, migrations applied, snapshot load, every full-text fetch, every cache hit, every job cancellation (`app.py:3800`). `LOG_LEVEL` is documented at `.env.example:16` and read nowhere. O-05 asks for monitoring and retention on top of a system with no log.
  *Change:* Add `backend/logging_setup.py::configure_logging()` called from the startup hook: a `dictConfig` with a timestamped formatter carrying logger name and level, a stream handler, an optional rotating file handler under `PONDER_DATA_DIR`, the level read from `LOG_LEVEL` (default INFO), and `uvicorn.access` left to uvicorn. Add the job id to every line a job emits via a `LoggerAdapter` or a contextvar filter, so a run's lines can be separated from a concurrent run's.
  *Accept:* `tests/unit/test_logging_setup.py`, after `configure_logging()`, a record emitted at INFO from `backend.api.app` reaches a handler and its formatted output contains a timestamp, the level, the logger name and, inside a job context, the job id; with `LOG_LEVEL=WARNING` the INFO record does not reach a handler.
  *Deps:* none · *Blocks:* O-05

- **[CS-07] No shutdown path: in-flight jobs are killed and the WAL is never checkpointed** · P1 · S · 🔲 open
  *Problem:* `app.py` registers a startup hook (`:80-91`) and no shutdown hook (grep for `on_event("shutdown")`, `lifespan`, `close()` returns nothing). The server never calls `_store.close()`, so the process exits with the connection open and the write-ahead log unflushed: `data/causality.duckdb.wal` is 1.28 MB right now. Any background assessment in flight is terminated with no record written and no failure recorded. `--reload` (`start.sh:54`, `Makefile:5`) does this on every source save.
  *Change:* Replace the deprecated `on_event` pair with a `lifespan` context manager that opens the store and snapshot on entry and, on exit, refuses new `/evaluate` requests, waits a bounded grace period for in-flight jobs, marks any still running as `interrupted` in `_jobs`, and closes the store. Have `start.sh` refuse to start a reloading server unless an explicit development flag is passed (O-03).
  *Accept:* `tests/unit/test_lifecycle.py`, exercising the lifespan context closes the store (`store.conn` raises on use afterwards); a job still running at shutdown is marked `interrupted` instead of left `running`; after a clean shutdown of a temp database the `.wal` file is absent or zero length.
  *Deps:* O-03

- **[CS-08] Report and export endpoints render synchronously on the event loop** · P1 · S · 🔲 open
  *Problem:* `app.py:1255-1298` and `:1300-1305`, `GET /evaluation/{id}/report`, `/report.html`, `/aopwiki.html`, `/aopwiki.zip` and `/docs-page` are `async def` handlers that call `render_report`, `_build_html_report` (`app.py:2229`, ~340 lines), `build_aopwiki_page_html`, `build_aopwiki_page_zip` (ZIP construction in memory) and `_build_docs_html` (`app.py:1306-2055`, ~750 lines) directly, with no `asyncio.to_thread`. Each first does `_store.get_evaluation(eval_id)`, a DuckDB read on the loop against the connection a running assessment's threads may hold (CS-03). Record payloads reach 2,051 KB. The job path is explicitly careful about this (`app.py:3667-3669`); the read path is not, so one export request stalls the single event loop, including the SSE streams of every in-flight assessment.
  *Change:* Wrap the store read and the renderer of all five handlers in `asyncio.to_thread`. The same applies to `/evaluation/{id}/xml`, `/graph` and `/session-log`; audit the whole read path for synchronous store access in an `async def`.
  *Accept:* `tests/unit/test_event_loop_blocking.py`, an AST sweep over `backend/api/app.py` asserts that no `async def` route handler calls `_store.<method>` or a renderer from `backend.synthesis` outside `asyncio.to_thread`, with an explicit allow-list for the handlers that only read `_jobs`.
  *Deps:* none

- **[CS-09] `tests/fixtures/aop/` is an empty directory, so 53 tests error at setup** · P1 · S · 🔲 open
  *Problem:* `tests/unit/test_aop_authoring.py` (24 errors), `test_aop_layer.py` (21 errors plus the suite's one failure) and `test_aop_cancellation.py` (8 errors) all load `tests/fixtures/aop/two_ker_aop.xml` or `missing_adjacency_aop.xml` at setup. `find tests/fixtures -type d -empty` returns exactly one directory, `tests/fixtures/aop`. Measured: all 53 error with `FileNotFoundError` in both a copied tree and the real tree. The AOP layer's authoring, structure-edit, export and **cancellation** behaviour is therefore unverified by any executed test, which is how CS-02 survived.
  *Change:* Commit the two fixture files. Add a session-scoped fixture that fails the suite with a named error if any file under `tests/fixtures/` that a test references is absent, so a missing fixture is one clear failure instead of 53 setup errors.
  *Accept:* `pytest tests/unit/test_aop_authoring.py tests/unit/test_aop_layer.py tests/unit/test_aop_cancellation.py` reports zero errors; a test that references a deliberately absent fixture produces one named failure identifying the path.
  *Deps:* none · *Blocks:* CS-02's AOP coverage, R-35

- **[CS-10] The unit suite meters its fake LLM calls against the installation's rate-limit ledger** · P1 · S · 🔲 open
  *Problem:* `llm_concurrency.ledger_path()` (`llm_concurrency.py:577-585`) defaults to `data/llm_token_ledger.sqlite`, a cross-process SQLite window metering requests and tokens per minute, derived from `DB_PATH`'s parent. The suite does not redirect it: during my run a `llm_token_ledger.sqlite` appeared under the resolved data directory (73,728 bytes, R-45's observation now reproduced with its writer identified), and one test logged `call waiting 30s on claude-haiku: in 900/1000, out 1/400000, req 1/1000, inflight 0/8`, the suite's own stubbed calls saturated the 1,000-request rolling window and a test blocked 30 s on it. Under the default path that ledger is `data/llm_token_ledger.sqlite`, the one a real run uses, so `make test` and a live assessment meter against the same window. O-06(b) already states the ledger must not be shared between instances; nothing states it must not be shared between the suite and the instance.
  *Change:* Set `LLM_LEDGER_PATH=:memory:` in the autouse conftest fixture (the module already supports that value), beside the tmp settings-path isolation that fixture exists for. Add the session-scoped guard R-45 asks for: fail the suite if any file appears under `data/` during a run.
  *Accept:* `tests/conftest.py` sets `LLM_LEDGER_PATH=:memory:`; after a full `pytest tests/unit`, `git status --porcelain data/` is empty and a test that deliberately writes there fails; a test asserts `ledger_path()` under the fixture is not the default path.
  *Deps:* R-44, R-45 (fold into them if preferred)

- **[CS-11] `/health` is a constant and there is no readiness probe** · P1 · S · 🔲 open
  *Problem:* `app.py:255-257` returns `{"status": "ok"}` unconditionally. It does not report whether the store is open, whether the AOP-Wiki snapshot loaded, whether the sentence segmenter is installed (the startup hook only logs an error, `app.py:89-91`, and `_require_segmenter` refuses per request at `:94-108`), the schema version, the instance identity (O-06) or disk headroom. `start.sh:61` gates the frontend start on this endpoint, so "API is up" currently means "a port is bound". A supervised deployment has nothing to restart on and nothing to drain against.
  *Change:* Keep `/health` as a liveness constant and add `GET /ready` returning `{store_open, schema_version, snapshot_loaded, snapshot_version, segmenter_available, instance, app_version, jobs_running, disk_free_mb}` with HTTP 503 when the store is closed or the segmenter is missing. Point `start.sh` and any supervisor at `/ready`.
  *Accept:* `tests/unit/test_health.py`, `/ready` returns 503 with `segmenter_available: false` when the segmenter is patched out and 200 with the schema version and snapshot version when it is present; `/health` stays 200 in both cases.
  *Deps:* O-06 for the instance field

- **[CS-12] The configuration surface is 39 settings, 15 documented, five of those read nowhere** · P1 · S · 🔲 open
  *Problem:* A sweep of `os.getenv` / `os.environ` over `backend/` and `scripts/` finds 24 environment knobs; `settings_mgr` adds 15 caps and flags. `.env.example` documents 15 names, of which `AOP_WIKI_API_BASE`, `CACHE_DIR` and `LOG_LEVEL` have **no reader at all**, `GEMINI_API_KEY` is read only by `scripts/timing_harness.py`, and `GEMINI_MODEL` only by a legacy branch in `topic_engine.py`; line 1 still declares `LLM_PROVIDER=gemini` as the default. Undocumented anywhere an operator reads: `PONDER_AUTH` (disables authentication), `PONDER_DATA_DIR`, `PONDER_ADMIN_EMAIL`, `PONDER_ADMIN_PASSWORD`, `SETTINGS_PATH`, `LLM_LEDGER_PATH`, `FETCH_CONCURRENCY`, `PONDER_REPLAY`, `PARTIAL_RUN_THRESHOLD`, `PONDER_NON_ADJACENT_POLICY`, `ANTHROPIC_BASE_URL`, `LLM_EST_OUTPUT_TOKENS`, `LLM_MAX_CONCURRENT`, `ENABLE_CONCURRENT_AXES`. `FETCH_CONCURRENCY` governs the thread fan-out onto the shared store connection (CS-03) and is absent from the run fingerprint because it is not in `RECOMMENDED_CAPS`.
  *Change:* Add `backend/config.py` declaring every setting once: name, type, default, whether it is operator-facing or per-caller, and whether it is recorded in the fingerprint. Have `settings_mgr` and every current `os.getenv` site read from it. Regenerate `.env.example` from the declaration, with the Gemini lines deleted. Add `FETCH_CONCURRENCY` to `RECOMMENDED_CAPS` so it is capped, presettable and fingerprinted.
  *Accept:* `tests/unit/test_config_surface.py`, an AST sweep finds no `os.getenv`/`os.environ[...]` for a name outside the declaration; every name in `.env.example` has a reader; every operator-facing setting appears in `.env.example`; `FETCH_CONCURRENCY` appears in a captured `RunFingerprint.caps`.
  *Deps:* R-08 for the fingerprint clause

- **[CS-13] There is no serving path for the built frontend, and no deployment artefact of any kind** · P1 · M · 🔲 open
  *Problem:* O-03 frames the problem as `--reload`. It is larger: `grep -rn 'StaticFiles\|mount(' backend/` returns nothing, so the backend serves no assets; `frontend/dist/` exists (2.6 MB, built 2026-10-30) and nothing reads it; there is no `Dockerfile`, no compose file, no systemd unit and no reverse-proxy configuration in the repository. `README.md:31` still instructs `--reload --port 8000` while the proxy targets 8010. In production the frontend talks to `/api/*`, which only the Vite dev proxy rewrites (`vite.config.ts:9`), so a built bundle served by anything else reaches no API at all. The `.venv` a deployment would need is **5.8 GB**, because `sentence-transformers` pulls `torch 2.14.1` and fourteen `nvidia_*` CUDA distributions onto a CPU-only host for one 80 MB embedding model.
  *Change:* Decide the target (§9.1 recommends single container) and commit it: a `Dockerfile` with a node build stage and a slim Python runtime stage installing `torch` from the CPU wheel index, `app.mount("/", StaticFiles(directory="frontend/dist", html=True))` registered **after** every API route, a non-reloading uvicorn entry point, and an API base path that is the same in development and production so the dev proxy is a convenience instead of a requirement. Fix `README.md:31`.
  *Accept:* A documented production command builds and starts a container that serves the interface at `/` and the API at its own paths with no Vite process; touching a source file during a run does not interrupt it; `start.sh` without `--dev` does not start a reloading server; the runtime image is under 2 GB.
  *Deps:* O-03, CS-07 · *Blocks:* G5

- **[CS-14] Europe PMC calls construct a new HTTP client each time** · P2 · S · 🔲 open
  *Problem:* `epmc.py:380` (search), `:460` (full text) and `:587` (metadata) each open `httpx.Client(timeout=…)` inside a `with` block, per call. With `FETCH_CONCURRENCY=8` over a 60-paper corpus that is 60 TCP handshakes and 60 TLS negotiations in place of a handful on a pooled client, and no shared retry, connection limit or user-agent. The deleted MeSH expansion (R-12) failed for the mirror-image reason: a client closed before its requests ran.
  *Change:* Construct one `httpx.Client` per `EpmcClient` with explicit `limits=` and a user-agent naming the application and the contact address, close it in a `close()` the client's owner calls, and route all three call sites through it.
  *Accept:* `tests/unit/test_epmc_hardening.py`, a patched transport records exactly one client construction across a search plus twenty full-text fetches from one `EpmcClient`, and the user-agent header is present on every request.
  *Deps:* none

- **[CS-15] `_jobs` grows without bound and every job's state dies with the process** · P2 · S · 🔲 open
  *Problem:* `app.py:77` declares `_jobs` and nothing ever removes an entry. Each holds a progress list, an evaluation id, an error, a project id and the caller's API key, for the life of the process. A restart loses every in-flight and finished job, including the only record that a run was cancelled, and a job id from before the restart is a 404 on all three job routes. Under more than one worker a job started on one worker is invisible to the others.
  *Change:* Reap terminal jobs after a stated retention (say one hour) with a background task, and persist the terminal state a user may legitimately come back to, `status`, `error`, `evaluation_id`, `cancelled`, as a `jobs` table beside the evaluations, read by `GET /jobs/{id}` when the in-memory entry is gone. That table is also what makes more than one worker possible later.
  *Accept:* `tests/unit/test_job_registry.py`, a terminal job older than the retention is removed from `_jobs` and still answers `GET /jobs/{id}` from the store; `len(_jobs)` does not grow across 100 completed jobs; the reaper never removes a running job.
  *Deps:* CS-05 for the progress retention

- **[CS-16] `retrieval_specs` and `corpus_manifest` are empty on every stored record** · P1 · S · 🔲 open
  *Problem:* R-05 is marked done and the code is there, but reading the live store shows `corpus_manifest` with **0 rows** and `retrieval_specs` empty on **all 62** evaluations, including the three newest, which do carry a fingerprint and a corpus hash. The cause is measurable and simple: **the newest stored evaluation is dated 2026-10-26**, so no assessment has been run since the 2026-12-01 implementation pass that landed R-05, R-06, R-07 and the orchestrator half of R-08. None of the stored `progress_log`s (132, 134, 215, 104, 130, 147 lines on the six newest) contains the "Corpus manifest: N candidate(s) recorded" line that `app.py:3577-3581` emits on success, confirming the code never ran instead of ran and failed. So the provenance R-05 delivers is code-complete with ten passing unit tests and zero live exercise: nobody knows whether `build_manifest_rows` produces one row per candidate on a real corpus, whether `fulltext_status` distributes sensibly, or whether `save_corpus_manifest`, deliberately wrapped in `except Exception` (`app.py:3574-3583`, `orchestrator.py:181-185`), would swallow a failure on every run.
  *Change:* Run one assessment end to end and read the result. The progress line at `app.py:3577-3581` distinguishes "wrote N rows" from "raised and was swallowed"; the swallowed path logs at WARNING, which is invisible until CS-06 lands. Add a post-run assertion to `scripts/reference_run.py` that a completed evaluation has at least one `RetrievalSpec` and `len(manifest) == len(candidates)`.
  *Accept:* A dated note records, for one live run, the number of retrieval specs, the manifest row count and the `fulltext_status` distribution, with the run's fingerprint; `scripts/reference_run.py` fails if either is empty.
  *Deps:* R-05, R-04

- **[CS-17] `ruff check` is red on the unmodified tree, so R-35 cannot land as written** · P2 · S · 🔲 open
  *Problem:* R-35's acceptance says "both are green on the unmodified tree". Measured with `ruff 0.17.1` and the committed `[tool.ruff]` config: **111 errors** under ruff's default rule set (`E4,E7,E9,F`), 424 under the broader set this version enables. Substantively: the syntax error of CS-01; `F821 Undefined name '_p'` (CS-02); and three further `F821`s at `app.py:679, 709, 741` naming `KeyEventStructure` and `KERStructure` in annotations, where `KERStructure` is not importable from `backend.models.aop` at all (`ImportError … Did you mean: 'AopStructure'?`) and is inert only because `from __future__ import annotations` is in force. The rest is import hygiene (`F401`, `F811`, `E402`, `E701/E702`), mostly in tests.
  *Change:* Decide the rule set explicitly in `pyproject.toml` (`[tool.ruff.lint] select = [...]`) instead of inheriting a default that moves with the ruff version, and pin ruff itself in the lockfile. Fix the four `F821`s and the syntax error by hand; clear the import hygiene with `ruff check --fix`; record anything deliberately kept as `per-file-ignores` with a reason. Then land R-35's job.
  *Accept:* `ruff check` exits 0 on the unmodified tree with the rule set named in `pyproject.toml`; CI is red when a `F821` is introduced; `pyproject.toml` pins the ruff version the lockfile resolves.
  *Deps:* CS-01, CS-02, R-02 · *Blocks:* R-35

- **[CS-18] Process-global settings let one user's save change every concurrent run** · P2 · M · 🔲 open
  *Problem:* `settings_mgr.save_settings` writes `settings.json` and then pushes keys into `os.environ` (`settings_mgr.py:277-294`), which `get_cap` reads first (`:297-339`). The per-caller preset is a properly request-scoped `ContextVar`; the environment layer below it is not, so a `POST /settings` by one user mutates model ids, caps and the installation API key for every run already in flight. `app.py:84` then resets caps to recommended on every startup, so an operator's considered choices do not survive a restart. Separately, `ContextVar` propagates into `asyncio.to_thread` but not into `concurrent.futures.ThreadPoolExecutor.submit`, so any cap read inside the assessor's four nested pools (`assessor.py:1165, 1298, 1445, 1512`) sees the installation default instead of the caller's preset; I did not enumerate which reads those are.
  *Change:* Stop writing settings into `os.environ`. Resolve a run's complete configuration once at job start into an immutable `RunConfig` object, stamp it on the fingerprint, and pass it down instead of re-reading global state at each use. Treat the environment strictly as a boot-time operator override that `POST /settings` cannot touch. Audit the cap reads inside the four thread pools and hand them the `RunConfig` explicitly.
  *Accept:* `tests/unit/test_run_config.py`, a `POST /settings` during a running job does not change the caps the job resolves; a cap read from inside a `ThreadPoolExecutor` worker returns the caller's preset value, not the installation default; `save_settings` does not mutate `os.environ`.
  *Deps:* R-08, CS-12

---

## 9. Strategies

### 9.1 The deployment target: can DuckDB back a multi-user web application?

**Stated plainly: as used today, no; as a single-writer store behind a single application
process, yes, and that is enough for this project for the next year.** The two halves of that
sentence need separating, because they are different problems with different costs.

What is *not* true is that DuckDB is too slow or too small. Measured on the live 413 MB file: a
2 MB record payload reads in 10 ms, all 62 payloads in 62 ms, and the database opens with WAL
replay in 0.18 s. Nothing in the read path needs a different engine.

What *is* true is two constraints:

1. **One process, enforced by the file lock.** Measured: a second process opening the same file
   raises `IOException: Could not set lock on file … Conflicting lock is held in … (PID n)`. So
   horizontal scaling, rolling restarts without downtime, and `uvicorn --workers N` are all
   closed off. Any design that needs two processes needs a different store.
2. **One connection, not thread-safe, and currently shared by every thread** (§3.3, CS-03).
   This is not a DuckDB limitation: it is a usage defect, and `conn.cursor()` per thread fixes
   it. It is listed here because the roadmap repeatedly describes "the shared DuckDB connection
   decision" as if it were the same question as the single-writer file lock. It is not. One is
   a bug with a half-day fix; the other is an architectural boundary.

Three options for the target:

| | **A. Single container, DuckDB** | **B. Container plus managed Postgres** | **C. Container plus Postgres for tenancy, DuckDB for the corpus** |
|---|---|---|---|
| **Shape** | One image: node build stage, slim Python runtime, `StaticFiles` serving `frontend/dist`, non-reloading uvicorn, one worker, DuckDB on a mounted volume | Same image, `evaluations`/`grounded_statements`/`statement_bank`/`user_validations`/accounts moved to Postgres, `pmcid_cache` either moved or kept on disk | Accounts, sessions, projects, evaluations index in Postgres; record payloads and `pmcid_cache` stay in DuckDB or on object storage |
| **Cost** | CS-03 (half a day), CS-13 (two to three days), CS-07, CS-11, O-01. **~1 week** | All of A, plus: a schema in SQL instead of JSON payloads, a migration of 62 records / 2,136 statements / 962 JATS bodies, rewriting ~40 store methods, a connection pool, and a managed instance to pay for and back up. **~4-6 weeks** | All of A plus a two-store consistency boundary and two backup procedures. **~3 weeks, and the most complexity per unit of benefit** |
| **Gives** | A real production path, one worker, honest ceiling, rehearsed restore | Concurrent writers, rolling restarts, >1 worker, point-in-time recovery, a store the institution's IT already knows | Postgres only where tenancy needs it; analytical queries stay on DuckDB |
| **Gives up** | One worker, so the ceiling stays low; a restart is a visible outage; no point-in-time recovery | Four to six weeks of engine work that produces no new science, during a period when the science layer has open P0s | Both stores' operational burden, for a benefit A already provides at this scale |
| **Depends on** | CS-03, CS-13, O-01 | A, plus a decision that concurrency matters more than the other 140 roadmap items | A, plus B's schema work for the tenancy half |

**Recommended: A, with the migration trigger written down.** The reason is arithmetic, not
preference. The instance has 2 users, 3 projects and 62 evaluations; an assessment is
LLM-bound for minutes, so the realistic load is a handful of concurrent runs at a workshop, not
a web application's request rate. A single worker with a declared cap (O-04) and a queue serves
that. Option B spends four to six weeks of engine work to remove a constraint that is not
binding, while CS-01 means the declared interpreter cannot import the package and CS-02 means
Stop raises a `NameError`.

What makes A defensible instead of merely cheap is writing the trigger into the roadmap now:
**migrate to Postgres when any one of these becomes true**, more than one application process is
needed (any high-availability or zero-downtime requirement), more than roughly five concurrent
assessments must be admitted, point-in-time recovery becomes a requirement (a data protection
obligation, or the paper's dataset becoming irreplaceable), or the instance moves outside the
institution's own machine. Until then the single-writer store is a stated constraint, not a
defect, and it must appear in the operations note next to the declared ceiling.

Two things make the eventual migration cheap, and both are worth doing in A: keep the record a
JSON payload with an explicit schema version (it already is, `db.py:38`), and route every read
and write through `CausalityStore` instead of touching `conn` from callers, which
`caller_key.py:34, 50, 66-72` currently violates by executing SQL against `store.conn`
directly. Three call sites; fix them while the surface is small.

### 9.2 What breaks first under ten concurrent users

Ordered, with the evidence for each:

1. **The shared DuckDB connection**, and on a freshly resolved environment it does not degrade,
   it *lies*: a `ResourceInUseException` is recorded as a Europe PMC `upstream_error`
   (`fulltext.py:97, 145`) and five in a row abort the run as "Source temporarily unavailable"
   (`app.py:3792-3798`). On the installed 1.5.6 it degrades instead, serialising every handler
   and every worker thread behind one lock; measured 2.6× on a trivially parallel workload.
   This is reachable with **one** user, because a single assessment fans eight full-text fetches
   and up to six gather shards onto that connection.
2. **The event loop**, stalled by any report or export request (§3.8) and by every store read in
   an `async def` handler, which is all of them. The SSE streams of every in-flight assessment
   stall with it.
3. **The LLM rate limiter**, which is the one layer built for this: cross-process, token-aware,
   with a shared SQLite window and a documented safety factor (`llm_concurrency.py:1-50`). Ten
   users against an 8-wide `_DEFAULT_MAX_CONCURRENT` and an 80 %-of-quota ITPM budget produce a
   queue, correctly, but invisibly: there is no queue position in the interface and no
   refusal, so the user sees a progress stream that has stopped moving. R-42 (admission can
   block without bound and cannot be cancelled) is the sharp edge here.
4. **Memory.** Each worker holds the 52 MB snapshot parsed, up to six `PassageStore`s per run
   with their embeddings, and a `SentenceTransformer` loaded up to eight times per run (R-15).
   Ten concurrent runs is tens of gigabytes of embedding model alone.
5. **Nothing tells anyone.** No log (§3.7), no metrics, no saturation check, no queue depth
   endpoint. The first signal is a user reporting that the page is slow.

**Recommendation on O-04: declare the cap before measuring it.** The roadmap's O-04 asks for a
load script first and a declared cap second. Invert that. Set `MAX_CONCURRENT_EVALUATIONS` to 2
and a per-user limit of 1 today, refuse the third with a message naming the cap and the position
in the queue, and record both in the operations note. Then measure, and raise the number with
evidence. A cap set from the architecture (one process, one connection, one loop) is right
within a factor of two and costs an afternoon; a cap derived from a load test costs a week and
cannot be built until CS-03 and CS-13 land anyway.

### 9.3 Backup and restore, sized from the measured file

O-01 proposes `EXPORT DATABASE (FORMAT PARQUET)` over the whole database. The measurement
changes the shape of that recommendation: of 413 MB, **185 MB is `pmcid_cache.jats_xml`**, which
is re-fetchable from Europe PMC by PMCID and digest, and about **14 MB** is irreplaceable, 
62 evaluation payloads, 2,136 grounded statements with their spans, 572 bank statements, 556
human validations, and the accounts tables.

| | **A. Export everything, as O-01 proposes** | **B. Two tiers: the irreplaceable core hourly, the corpus weekly** |
|---|---|---|
| **Cost** | One script, one manifest, ~413 MB per snapshot | Two scripts or one with a `--tier` flag; a documented re-fetch path for the corpus (which `scripts/verify_corpus.py --refetch` already half is) |
| **Gives** | Simplicity; one restore path | A ~14 MB core backup that can run hourly and be kept off-machine for a year of history in under a gigabyte |
| **Gives up** | Snapshot size makes frequency expensive, so in practice it runs rarely, which is how a backup becomes a single stale copy | The corpus restore is slower and depends on Europe PMC still serving those exact digests, which R-07's content addressing makes checkable but not guaranteed |
| **Depends on** | none | `verify_corpus.py`'s re-fetch path |

**Recommended: B**, with one addition O-01 does not have, **the restore must be rehearsed and
the date recorded**, as O-05 says, and the manifest must carry the schema version
(`schema_meta` reports 5) so a restore into a newer binary is refused instead of half-applied.
`data/secret.key` must be excluded by name, as O-02 requires.

### 9.4 The release gate, sequenced

The cheapest high-value ordering, given what the suite run showed:

1. **CS-01, CS-02 and D-07**: a version decision, one identifier and one dependency line,
   together half a day. Two of them make the declared environment installable and able to sign a
   user in; the third makes Stop work.
2. **CS-09**, commit the two AOP fixtures, so the 53 tests that would have caught CS-02 can run.
3. **R-02 plus CS-17**: commit `uv.lock`, pin the ruff rule set, clear the 111 errors. This is
   the prerequisite R-35's acceptance assumes and does not have.
4. **R-35**, the backend CI job, pinned to the declared interpreter. It is now a half-day job
   that will stay green.
5. **R-36**, make `make test` work from a clean checkout via `uv run`.
6. **CS-03**, the per-thread cursor, with the `store_error` failure kind.
7. **CS-13 plus CS-07 plus CS-11**, the production serving path, clean shutdown and a readiness
   probe, as one piece of work.
8. **O-01 tier A**, the 14 MB core backup with a rehearsed restore.
9. **CS-04 and CS-06**, the key out of the job payload and a log to see it all in.

Items 1-5 are **G1**, and they are roughly three days, not the week Part II estimates, because
the expensive half (landing 233 paths) is separable and R-35 already says so. Items 6-9 are the
server half of **G5**.

**Recommendation on G2:** add **R-10's digest pinning** to the gate. The gate currently promotes
R-07 into it because a digest-keyed cache was the blocker; R-07 has landed and nothing passes
`pinned_sha`, so the gate as written is satisfiable while replay remains unsound. The gate's
contents should be R-02, R-05 (with CS-16's live confirmation), R-06, R-07 and the `pinned_sha`
wiring.

---

## 10. The limits of this verification

- **I ran the suite in the dependency environment I could reach, not the project's own.**
  `.venv-agent` resolves fastapi 0.159.1, duckdb 2.0.0, pydantic 2.14.1, sentence-transformers
  6.2.0; the project's `.venv` has fastapi 0.142.2, duckdb 1.5.6, pydantic 2.13.5,
  sentence-transformers 6.1.0. Of the 571 warnings in the run I did not triage which are
  version-skew. Any individual test result should be read as "passes under a resolution the
  declared constraints permit", not "passes under the dev box's resolution", which is itself
  R-02's point, and the reason the three-way duckdb measurement matters more than any single
  pass count.
- **The 21 `IndexError` failures in `test_evidence_anchors.py` were my artefact**, from running
  in a copied tree whose working directory lacked `frontend/`. Re-run at the real repository
  root the module is 58 passed, 0 failed. I have reported it instead of quietly dropping it,
  and the 53 errors and the one `test_a_missing_adjacency_raises_a_named_error` failure survive
  the re-run and are real.
- **No live run, no provider call, no network call.** Everything about what a real assessment
  produces, whether the manifest populates (CS-16), whether the `ResourceInUseException`
  misattribution actually occurs on a 2.x install (§3.3 consequence 2), whether the limiter
  starves under a workshop load, is traced statically or measured at the library layer, never
  observed end to end. Those specific claims are **provisional**.
- **No load test.** O-04's ceiling is now argued from a measured library property and the code
  path, not from ten concurrent users against a running instance. "What breaks first" (§9.2) is
  an ordering with evidence per item, not a measurement of the whole.
- **The frontend was read, not built.** `npm ci` needs the network. The P-16 and R-50
  corrections rest on reading `package.json`, `package-lock.json`, `ci.yml` and the file tree,
  plus the absence of `node_modules/vitest`, not on a failed `npm test`.
- **`.env` was not read.** It is masked in this sandbox. No secret value was read anywhere, and
  the API-key finding (§3.6) rests on the code path, not on an observed key.
- **The live database was read from a copy**, taken while the backend held the original. The
  copy included the `.wal` and opened cleanly with WAL replay, and the row counts and payload
  sizes are from that copy, so they are a point-in-time read of 2026-12-02 and not a live
  query.
- **Not assessed at this depth**, and said so instead of implied: `verdict_engine.py`,
  `prompts.py` beyond line 1033, `prompt_registry.py` (so R-38 and R-48 are carried on the LLM
  lane's reading), the synthesis renderers, `backend/benchmark/`, which cap reads occur inside
  the assessor's four thread pools (§3.11), and the entire frontend beyond its build and test
  configuration.
- **Two defensible readings kept, with the reconciliation stated.** On R-05: the code is
  complete and its unit tests pass, so "done" is defensible on the implementation; no run has
  produced a spec or a manifest row, so "partial" is defensible on the outcome. I call it
  partial, because the roadmap's own house rule is a falsifiable acceptance test and R-05's
  acceptance speaks about a run's record, not about a function's return value. On R-11: the
  divergence narrowed materially on provenance and the status line is stale, so "better than
  recorded" is defensible; seventeen capabilities still differ and the two paths now write
  *comparable-looking* specs describing *different searches*, which is arguably worse than two
  obviously different records. I keep both and call the item open.
