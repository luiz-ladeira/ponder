"""
CS-03: every thread gets its own DuckDB cursor, never the shared connection.

DuckDB's Python connection is not thread-safe, and the three releases in the
declared range fail three different ways under the fan-out this application
creates (the eight-wide full-text wave and four nested thread pools in the
assessor): 1.1.3 segfaults, 1.5.x serialises, 2.0.x refuses with
``ResourceInUseException: connection is busy with another call``. On 2.x the
refusal used to land in ``fulltext.py``'s ``except Exception`` and be recorded
as an upstream error, so a store defect was reported to the user as "Europe PMC
did not respond".

The documented remedy is one ``cursor()`` per thread off the owning connection.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pytest

from backend.store.db import CausalityStore

THREADS = 8
OPS = 200


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "concurrency.duckdb"))
    yield s
    s.close()


def test_eight_threads_write_and_read_without_exceptions(store):
    """8 threads x 200 save_corpus_manifest + 200 get_corpus_manifest, zero exceptions, 1,600 rows."""
    now = datetime.now(timezone.utc)
    errors: list[BaseException] = []
    cursors: dict[int, object] = {}
    lock = threading.Lock()

    def worker(t: int) -> None:
        try:
            with lock:
                cursors[t] = store.conn          # the cursor this thread is handed
            for i in range(OPS):
                eid = f"E{t:02d}{i:04d}"
                store.save_corpus_manifest(eid, [{"rank": 1, "source": "epmc-search", "fulltext_status": "retrieved", "pmcid": f"PMC{t}{i}"}])
                assert store.get_corpus_manifest(eid)[0]["pmcid"] == f"PMC{t}{i}"
        except BaseException as exc:             # noqa: BLE001 — the point of the test
            with lock:
                errors.append(exc)

    with ThreadPoolExecutor(max_workers=THREADS) as pool:
        list(pool.map(worker, range(THREADS)))

    assert errors == [], f"{len(errors)} thread(s) raised; first: {errors[0]!r}"

    rows = store.conn.execute("SELECT COUNT(*) FROM corpus_manifest").fetchone()[0]
    assert rows == THREADS * OPS, f"expected {THREADS * OPS} rows, found {rows}"

    # No two threads share a cursor object, and none of them is the owning
    # connection: a shared cursor is the defect, not a slower one.
    assert len(cursors) == THREADS
    identities = {id(c) for c in cursors.values()}
    assert len(identities) == THREADS, "two threads were handed the same cursor"
    assert id(store._conn) not in identities, "a thread was handed the owning connection"


def test_cursor_is_stable_within_a_thread(store):
    """The same thread is handed the same cursor every time, not a new one per call."""
    assert store.conn is store.conn


def test_each_thread_sees_rows_written_by_another(store):
    """Cursors share one database: a write on one is visible on the others."""
    store.save_corpus_manifest("E1", [{"rank": 1, "source": "epmc-search", "fulltext_status": "retrieved", "pmcid": "PMC999001"}])
    seen: list[str | None] = []

    def reader() -> None:
        seen.append(store.get_corpus_manifest("E1")[0]["pmcid"])

    t = threading.Thread(target=reader)
    t.start()
    t.join()
    assert seen == ["PMC999001"]


def test_duckdb_error_classifies_as_store_error():
    """A store defect is never recorded as an upstream one (CS-03's user-visible half)."""
    from backend.assessment.failure_ledger import classify

    assert classify(duckdb.Error("connection is busy with another call")) == "store_error"
    assert classify(
        duckdb.InvalidInputException("connection is busy with another call")
    ) == "store_error"
