"""Token spend, cost inputs and timing per run (platform performance).

Two tables in the assessments file. A row holds counts and times only: dollars
are computed when read, from the price table in ``backend/run_usage.py``. The
user is an id, never an address, and erasing the user sets it to NULL.
"""
from __future__ import annotations

DDL = """
-- One row per run (assessment, re-assessment, AOP derivation, methods extraction, query preview). Owning file: assessments.
CREATE TABLE IF NOT EXISTS run_usage (
    run_id        VARCHAR PRIMARY KEY,   -- the run's own id
    kind          VARCHAR,               -- ker_evaluation, aop_derive, ke_evaluation, reassess, catalogue_extract or query_preview
    user_id       VARCHAR,               -- who started it; NULL once that user is erased
    evaluation_id VARCHAR,               -- the assessment it produced or re-assessed, when there is one
    aop_eval_id   VARCHAR,               -- the AOP assessment it belongs to, when there is one
    ker_id        VARCHAR,               -- the relationship it assessed, when there is one
    status        VARCHAR,               -- running, done, failed, cancelled or interrupted (the process stopped mid-run)
    started_at    TIMESTAMPTZ,           -- when the run began
    ended_at      TIMESTAMPTZ,           -- when it ended; NULL while running
    duration_s    DOUBLE,                -- seconds from start to end
    queue_wait_s  DOUBLE,                -- seconds between the request and the start
    stage_seconds JSON,                  -- seconds spent in each progress stage, as a JSON object
    model         VARCHAR                -- the model that used most tokens in the run
);

-- Tokens and calls per run, model and stage. Owning file: assessments.
CREATE TABLE IF NOT EXISTS run_llm_usage (
    run_id             VARCHAR,          -- the run in run_usage
    model              VARCHAR,          -- the model that answered
    stage              VARCHAR,          -- the pipeline stage that made the calls
    calls              BIGINT,           -- answered calls, including ones whose answer was later rejected
    input_tokens       BIGINT,           -- input tokens, not counting cache tokens
    output_tokens      BIGINT,           -- output tokens, thinking included
    cache_read_tokens  BIGINT,           -- input tokens served from the prompt cache
    cache_write_tokens BIGINT,           -- input tokens written to the prompt cache
    retries            BIGINT,           -- attempts repeated after a transient failure
    errors             BIGINT,           -- calls that failed for good
    PRIMARY KEY (run_id, model, stage)
);
"""


def register_store_migrations() -> None:
    from backend.store import catalogue_map as cmap
    from backend.store.db import register_migration

    def _apply(conn) -> None:
        conn.execute(DDL)

    register_migration(
        49, "run_usage, run_llm_usage: tokens, calls and timing per run",
        _apply, dbs=(cmap.ASSESSMENTS,))


register_store_migrations()
