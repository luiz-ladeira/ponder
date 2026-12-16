"""The session full-text cache: caps, expiry, purge, and its single choke point."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

from backend.retrieval.fulltext_cache import FulltextCache
from backend.retrieval.licence import Licence

ROOT = Path(__file__).resolve().parents[2]
BODY = "<article>" + "x" * 1000 + "</article>"


class _Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_a_licence_off_the_allow_list_is_refused():
    ws = FulltextCache().workspace("s", "u")
    with pytest.raises(ValueError):
        ws.put("PMC1", BODY, Licence.CC_BY_ND)
    with pytest.raises(ValueError):
        ws.put("PMC1", BODY, Licence.UNKNOWN)


def test_sessions_and_users_are_isolated():
    c = FulltextCache()
    a, b = c.workspace("s1", "u1"), c.workspace("s2", "u1")
    other = c.workspace("s3", "u2")
    a.put("PMC1", BODY, Licence.CC_BY)
    assert a.get("PMC1") == BODY
    assert b.get("PMC1") is None and other.get("PMC1") is None


def test_caps_refuse_the_write_and_never_evict_another_user():
    def body(n):
        return BODY[:-10] + f"{n:010d}"      # same size, different content
    size = sys.getsizeof(body(0))
    c = FulltextCache(session_cap=size, user_cap=size * 2, process_cap=size * 3)
    a1, a2, a3 = (c.workspace(f"s{i}", "u1") for i in (1, 2, 3))
    other = c.workspace("s9", "u2")
    assert a1.put("PMC1", body(1), Licence.CC_BY)
    assert a1.put("PMC2", body(2), Licence.CC_BY) is None      # session cap
    assert a2.put("PMC3", body(3), Licence.CC_BY)
    assert a3.put("PMC4", body(4), Licence.CC_BY) is None      # user cap
    assert other.put("PMC5", body(5), Licence.CC_BY)           # process total reached
    assert c.workspace("s8", "u3").put("PMC6", body(6), Licence.CC_BY) is None
    assert a1.get("PMC1") == body(1) and a2.get("PMC3") == body(3)   # nothing evicted


def test_idle_and_max_age_expire_a_workspace():
    clock = _Clock()
    c = FulltextCache(clock=clock, idle=60, max_age=100)
    ws = c.workspace("s", "u")
    ws.put("PMC1", BODY, Licence.CC_BY)
    clock.t = 50
    assert ws.get("PMC1") == BODY          # access resets idle
    clock.t = 90
    assert c.sweep(lambda k: True) == 0
    clock.t = 105                          # past max age although just used
    assert c.sweep(lambda k: True) == 1
    assert ws.get("PMC1") is None


def test_sweep_purges_a_dead_session_and_a_closed_workspace_refuses_writes():
    c = FulltextCache()
    ws = c.workspace("s", "u")
    ws.put("PMC1", BODY, Licence.CC_BY)
    assert c.sweep(lambda k: False) == 1
    assert ws.get("PMC1") is None
    assert ws.put("PMC2", BODY, Licence.CC_BY) is None     # a late fetch cannot repopulate
    assert c.last_sweep is not None


def test_purge_user_empties_every_session_of_that_user():
    c = FulltextCache()
    a, b = c.workspace("s1", "u1"), c.workspace("s2", "u2")
    a.put("PMC1", BODY, Licence.CC_BY)
    b.put("PMC2", BODY, Licence.CC_BY)
    c.purge_user("u1")
    assert a.get("PMC1") is None and b.get("PMC2") == BODY


def test_nothing_is_written_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = FulltextCache()
    c.workspace("s", "u").put("PMC1", BODY, Licence.CC_BY)
    assert list(tmp_path.iterdir()) == []


# ── the choke point ──────────────────────────────────────────────────────────

def test_only_the_choke_point_deletes_from_sessions():
    """Every raw DELETE FROM sessions lives in accounts.end_sessions."""
    import re
    pattern = re.compile(r"DELETE\s+FROM\s+sessions", re.I)
    allowed = {ROOT / "backend" / "store" / "accounts.py"}
    offenders = []
    for path in ROOT.joinpath("backend").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and pattern.search(node.value) and path not in allowed):
                offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert offenders == []


@pytest.fixture()
def store(tmp_path):
    from backend.store.db import CausalityStore
    s = CausalityStore(str(tmp_path / "a.duckdb"))
    yield s
    s.close()


def _user(store, email="a@example.org"):
    return store.create_user(email=email, name="A", password="correct horse battery")["id"] \
        if hasattr(store, "create_user") else None


def test_close_and_revoke_delete_first_then_call_the_callback(store):
    from backend.store import accounts as acc
    uid = _user(store)
    assert uid
    calls = []

    def cb(digests, user_id, revoked):
        # the rows are still there when the callback runs
        calls.append((list(digests), user_id, revoked,
                      store.conn.execute("SELECT count(*) FROM sessions").fetchone()[0]))

    store.on_session_ended = cb
    t1 = store.open_session(uid)
    store.close_session(t1)
    assert calls == [([acc.token_digest(t1)], uid, False, 0)]
    t2 = store.open_session(uid)
    store.open_session(uid)
    store.revoke_user_sessions(uid)
    assert calls[1][1:3] == (uid, True) and len(calls[1][0]) == 2 and calls[1][3] == 0
    assert store.get_session(t2) is None


def test_logout_clears_the_cache_but_revoke_also_cancels_jobs():
    from backend.api import app as app_mod
    from backend.retrieval import fulltext_cache as fc

    ws = fc.CACHE.workspace("dig-1", "u-job")
    ws.put("PMC1", BODY, Licence.CC_BY)
    app_mod._jobs["j1"] = {"status": "running", "progress": [], "owner_id": "u-job",
                           "cancelled": False}
    app_mod._jobs["j2"] = {"status": "running", "progress": [], "owner_id": "someone",
                           "cancelled": False}
    try:
        app_mod._on_session_ended(["dig-1"], "u-job", False)         # logout
        assert ws.get("PMC1") is None
        assert app_mod._jobs["j1"]["status"] == "running"
        other = fc.CACHE.workspace("dig-2", "u-job")
        other.put("PMC2", BODY, Licence.CC_BY)
        app_mod._on_session_ended([], "u-job", True)                  # admin revoke
        assert other.get("PMC2") is None
        assert app_mod._jobs["j1"]["status"] == "cancelled"
        assert app_mod._jobs["j2"]["status"] == "running"
    finally:
        app_mod._jobs.pop("j1", None)
        app_mod._jobs.pop("j2", None)


def test_a_failing_callback_still_ends_the_session_and_runs_after_the_delete(store):
    uid = _user(store)
    seen = []

    def boom(digests, user_id, revoked):
        seen.append(store.conn.execute("SELECT count(*) FROM sessions").fetchone()[0])
        raise RuntimeError("cache purge failed")

    store.on_session_ended = boom
    t = store.open_session(uid)
    store.close_session(t)
    assert seen == [0] and store.get_session(t) is None


def test_a_dead_session_gets_no_workspace(monkeypatch):
    from backend.retrieval import fulltext_cache as fc
    monkeypatch.setattr(fc, "_is_live", lambda d: d == "alive")
    monkeypatch.setattr(fc, "CACHE", FulltextCache())
    assert fc.workspace_for("dead", "u") is None
    assert fc.workspace_for("alive", "u") is not None
    assert list(fc.CACHE._spaces) == ["alive"]


def test_sweep_asks_about_liveness_outside_the_lock():
    c = FulltextCache()
    c.workspace("a", "u")
    c.workspace("b", "u")
    held = []

    def is_live(key):
        # another thread can take the lock while the database is being asked
        import threading
        got = []

        def probe():
            got.append(c._lock.acquire(timeout=1))
            c._lock.release()

        t = threading.Thread(target=probe)
        t.start()
        t.join()
        held.append(got[0])
        return key == "a"

    assert c.sweep(is_live) == 1
    assert held == [True, True] and list(c._spaces) == ["a"]


def test_the_sweeper_does_not_block_the_event_loop():
    import asyncio
    import threading
    from backend.retrieval import fulltext_cache as fc

    async def run():
        loop_thread = threading.get_ident()
        seen = []
        orig = fc.CACHE.sweep

        def spy(is_live):
            seen.append(threading.get_ident())
            raise asyncio.CancelledError  # stop the loop after one pass

        fc.CACHE.sweep = spy
        try:
            with pytest.raises(asyncio.CancelledError):
                await fc.sweeper(lambda k: True, interval=0)
        finally:
            fc.CACHE.sweep = orig
        return loop_thread, seen

    loop_thread, seen = asyncio.run(run())
    assert seen and seen[0] != loop_thread
