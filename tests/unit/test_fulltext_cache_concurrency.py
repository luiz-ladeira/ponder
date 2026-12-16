"""QL-8: one worker serves many users at once, safely.

Several users, each with their own session workspace, read and write the cache
from many threads (the full-text wave runs eight wide). Text must never cross
users, the caps must hold under contention, and a job holding an old workspace
object must not be able to outlive its limits or purge a newer workspace.
"""
from __future__ import annotations

import sys
import threading

import pytest

from backend.retrieval import fulltext_cache as fc
from backend.retrieval.fulltext_cache import FulltextCache
from backend.retrieval.licence import Licence

USERS = 8
PAPERS = 20


def _body(user: int, paper: int) -> str:
    return f"<article>user{user:02d}-paper{paper:03d}-" + "x" * 500 + "</article>"


def test_many_users_in_one_worker_never_see_each_others_text():
    size = sys.getsizeof(_body(0, 0))
    cache = FulltextCache(session_cap=size * PAPERS, user_cap=size * PAPERS,
                          process_cap=size * PAPERS * USERS)
    errors: list[str] = []
    start = threading.Barrier(USERS * 2)

    def work(user: int, half: int) -> None:
        ws = cache.workspace(f"session-{user}", f"user-{user}")
        start.wait()
        try:
            for paper in range(half * PAPERS // 2, (half + 1) * PAPERS // 2):
                assert ws.put(f"PMC{paper + 1}", _body(user, paper), Licence.CC_BY)
                got = ws.get(f"PMC{paper + 1}")
                if got != _body(user, paper):
                    errors.append(f"user {user} read {got!r}")
        except Exception as exc:    # noqa: BLE001 - reported by the assertion below
            errors.append(repr(exc))

    # Two threads per user share one workspace, as the fetch wave does.
    threads = [threading.Thread(target=work, args=(u, h))
               for u in range(USERS) for h in (0, 1)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    for user in range(USERS):
        ws = cache.workspace(f"session-{user}", f"user-{user}")
        for paper in range(PAPERS):
            assert ws.get(f"PMC{paper + 1}") == _body(user, paper)
    assert cache._total_bytes() == size * PAPERS * USERS


def test_the_caps_hold_when_users_write_at_the_same_time():
    size = sys.getsizeof(_body(0, 0))
    process_cap = size * 10
    cache = FulltextCache(session_cap=size * 10, user_cap=size * 10,
                          process_cap=process_cap)
    accepted: list[int] = []
    lock = threading.Lock()
    start = threading.Barrier(USERS)

    def work(user: int) -> None:
        ws = cache.workspace(f"s{user}", f"u{user}")
        start.wait()
        for paper in range(PAPERS):
            if ws.put(f"PMC{paper + 1}", _body(user, paper), Licence.CC_BY):
                with lock:
                    accepted.append(1)

    threads = [threading.Thread(target=work, args=(u,)) for u in range(USERS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(accepted) == 10                    # never more than the process cap allows
    assert cache._total_bytes() <= process_cap


def test_a_session_digest_belongs_to_one_user():
    cache = FulltextCache()
    ws = cache.workspace("digest", "alice")
    ws.put("PMC1", _body(1, 1), Licence.CC_BY)
    with pytest.raises(PermissionError):
        cache.workspace("digest", "mallory")
    assert ws.get("PMC1") == _body(1, 1)          # and alice's text is untouched


def test_workspace_for_refuses_instead_of_sharing(monkeypatch):
    cache = FulltextCache()
    monkeypatch.setattr(fc, "CACHE", cache)
    monkeypatch.setattr(fc, "_is_live", None)
    assert fc.workspace_for("digest", "alice") is not None
    assert fc.workspace_for("digest", "mallory") is None


class _Clock:
    t = 0.0

    def __call__(self):
        return self.t


def test_a_held_workspace_stops_at_its_limits_without_a_sweep():
    clock = _Clock()
    cache = FulltextCache(max_age=100, idle=50, clock=clock)
    held = cache.workspace("s", "u")
    held.put("PMC1", _body(1, 1), Licence.CC_BY)
    clock.t = 40
    assert held.get("PMC1")                        # active use keeps it idle-fresh
    clock.t = 85
    assert held.get("PMC1")
    clock.t = 101                                  # past the 8 h equivalent
    assert held.get("PMC1") is None
    assert held.put("PMC2", _body(1, 2), Licence.CC_BY) is None
    assert cache._total_bytes() == 0


def test_an_old_workspace_object_cannot_purge_its_replacement():
    clock = _Clock()
    cache = FulltextCache(max_age=100, idle=50, clock=clock)
    old = cache.workspace("s", "u")
    clock.t = 200
    fresh = cache.workspace("s", "u")              # replaces the expired one
    assert fresh is not old
    fresh.put("PMC1", _body(1, 1), Licence.CC_BY)
    assert old.get("PMC1") is None                 # the stale holder is refused
    assert fresh.get("PMC1") == _body(1, 1)        # and the new workspace survives
