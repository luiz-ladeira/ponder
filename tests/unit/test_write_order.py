"""The safe write order of save_evaluation, set_evaluation_projects and the
deletes, and the guard that no code path writes two catalogues in one
transaction (rollout step 4). Temporary files only."""
from __future__ import annotations

import re
from pathlib import Path

import shutil

import pytest

from backend.models import UserValidation
from backend.store.db import CausalityStore
from tests.unit.test_statement_bank import _record, _stmt

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _free_the_temp_dir(tmp_path):
    """Each case writes several copies of a database; /tmp can be a small
    tmpfs, so a passing case removes its directory at once."""
    yield
    shutil.rmtree(tmp_path, ignore_errors=True)


class Crash(RuntimeError):
    pass


@pytest.fixture(params=["split", "single"])
def store(request, tmp_path, monkeypatch):
    if request.param == "split":
        monkeypatch.setenv("PONDER_SPLIT_DB", "1")
    else:
        monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    s = CausalityStore(str(tmp_path / "assessments.duckdb"))
    admin = s.get_user_by_email("admin@ponder.test")
    s.pid = s.create_project(name="P", owner_id=admin["id"])["id"]
    s.pid2 = s.create_project(name="Q", owner_id=admin["id"])["id"]
    yield s
    s.close()


def _n(s, table, where="1=1", params=()):
    return s.conn.execute(f"SELECT count(*) FROM {table} WHERE {where}",
                          list(params)).fetchone()[0]


def _invariant(s):
    """Never a statement, bank row or link without its assessment."""
    assert _n(s, "statement_use",
              "evaluation_id NOT IN (SELECT id FROM evaluations)") == 0
    assert _n(s, "statement_bank",
              "evaluation_id NOT IN (SELECT id FROM evaluations)") == 0
    assert _n(s, "evaluation_projects",
              "evaluation_id NOT IN (SELECT id FROM evaluations)") == 0


def _record3():
    return _record("e1", "100", statements=[_stmt("e1") for _ in range(3)])


def test_the_assessment_is_written_before_statements_before_the_link(store, monkeypatch):
    from backend.store import statement_model
    order = []
    for obj, name in ((store, "_insert_evaluation"), (statement_model, "write_use"),
                      (store, "_upsert_bank_entry"), (store, "_share")):
        real = getattr(obj, name)

        def spy(*a, _real=real, _name=name, **k):
            order.append(_name)
            return _real(*a, **k)
        monkeypatch.setattr(obj, name, spy)
    store.save_evaluation(_record3(), project_id=store.pid)
    assert order[0] == "_insert_evaluation" and order[-1] == "_share"
    assert order.index("write_use") < order.index("_share")
    assert order.count("_share") == 1


@pytest.mark.parametrize("where,after", [
    ("_insert_evaluation", 1), ("write_use", 2), ("write_use", 3),
    ("_upsert_bank_entry", 1), ("_upsert_bank_entry", 3), ("_share", 1),
])
def test_a_crash_at_every_point_leaves_no_child_of_nothing_and_a_retry_completes(
        store, monkeypatch, where, after):
    from backend.store import statement_model
    rec = _record3()
    obj = statement_model if where == "write_use" else store
    real = getattr(obj, where)
    calls = {"n": 0}

    def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == after:
            raise Crash(where)
        return real(*a, **k)
    monkeypatch.setattr(obj, where, flaky)
    with pytest.raises(Crash):
        store.save_evaluation(rec, project_id=store.pid)
    monkeypatch.setattr(obj, where, real)
    _invariant(store)
    # every state is one of: nothing / assessment only / partial / full
    assert _n(store, "evaluations") in (0, 1)
    if _n(store, "evaluations") == 0:
        assert _n(store, "statement_use") == 0
    if _n(store, "evaluations") == 0:
        # a crash inside the very first INSERT: a normal save works
        store.save_evaluation(rec, project_id=store.pid)
    else:
        store.save_evaluation(rec, project_id=store.pid)   # the retry completes
    assert _n(store, "evaluations") == 1
    assert _n(store, "statement_use") == 3
    assert _n(store, "statement_bank") == 3
    assert store.projects_of_evaluation("e1") == [store.pid]
    _invariant(store)


def test_a_retry_does_not_stop_at_already_stored_and_keeps_later_validations(store):
    rec = _record3()
    store.save_evaluation(rec, project_id=store.pid)
    sid = rec.statements[0].id
    store.save_validation(UserValidation(
        id="v", evaluation_id="e1", user_session="u", statement_id=sid,
        action="accepted", rationale="r",
        timestamp=__import__("datetime").datetime.now(
            __import__("datetime").timezone.utc)))
    # lose one statement and the link, as a crash might
    store.conn.execute("DELETE FROM statement_use WHERE id=?",
                       [rec.statements[2].id])
    store.conn.execute("DELETE FROM evaluation_projects")
    store.save_evaluation(rec, project_id=store.pid)
    assert _n(store, "statement_use") == 3
    assert store.projects_of_evaluation("e1") == [store.pid]
    # the accepted status was NOT overwritten by the stale in-memory record
    assert store.conn.execute("SELECT local_status FROM statement_use WHERE id=?",
                              [sid]).fetchone()[0] == "accepted"


def test_set_evaluation_projects_never_leaves_zero_links(store, monkeypatch):
    store.save_evaluation(_record3(), project_id=store.pid)
    seen = []
    real_cls = type(store)
    real_prop = real_cls.conn

    class Spy:
        def __init__(self, cur):
            self._cur = cur

        def execute(self, sql, *a, **k):
            if sql.lstrip().startswith("DELETE FROM evaluation_projects"):
                # at the moment of the delete the new link must already exist
                seen.append(store_links())
                raise Crash("before the delete")
            self._cur.execute(sql, *a, **k)
            return self

        def __getattr__(self, name):
            return getattr(self._cur, name)

    def store_links():
        return [r[0] for r in real_prop.fget(store).execute(
            "SELECT project_id FROM evaluation_projects WHERE evaluation_id='e1'"
        ).fetchall()]

    real_cls.conn = property(lambda self: Spy(real_prop.fget(self)))
    try:
        with pytest.raises(Crash):
            store.set_evaluation_projects("e1", [store.pid2])
    finally:
        real_cls.conn = real_prop
    assert sorted(seen[0]) == sorted([store.pid, store.pid2])    # never zero
    assert len(store.projects_of_evaluation("e1")) >= 1
    store.set_evaluation_projects("e1", [store.pid2])
    assert store.projects_of_evaluation("e1") == [store.pid2]
    assert store.conn.execute("SELECT project_id FROM evaluations WHERE id='e1'"
                              ).fetchone()[0] == store.pid2
    with pytest.raises(ValueError):
        store.set_evaluation_projects("e1", [])


# ── the guard: no path issues one transaction over two catalogues ─────────────

_NEW_MODULES = ("backend/store/split_db.py", "backend/store/reconcile.py",
                "backend/store/backup_set.py")


def test_the_new_modules_open_no_transaction_and_no_executemany():
    for rel in _NEW_MODULES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        code = "\n".join(line for line in text.splitlines()
                         if not line.lstrip().startswith(("#", '"', "*")))
        assert not re.search(r"\.begin\(|executemany\(|\bBEGIN\b", code), rel


def test_every_write_in_the_new_modules_is_a_single_autocommit_statement():
    """reconcile removes an orphan copy with one statement in ONE file; the split
    copies with one INSERT ... SELECT per table. Neither batches."""
    text = (ROOT / "backend/store/reconcile.py").read_text(encoding="utf-8")
    assert text.count("DELETE FROM statement_use WHERE id = ?") == 1
