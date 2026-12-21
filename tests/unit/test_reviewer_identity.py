"""The reviewer id on validations and overrides comes from the session.

A client that still posts ``user_session`` is not refused, but the value is
ignored: the id recorded is the authenticated caller's users.id. Step 1 of the
database separation plan. Everything goes through HTTP.
"""
from __future__ import annotations

import logging
import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc
from tests.unit.test_accounts_e2e import (
    _a_project, _admin, _login, _make_user)
from tests.unit.test_statement_bank import _record, _stmt


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            c.store = app_mod._store        # type: ignore[attr-defined]
            c.app_mod = app_mod             # type: ignore[attr-defined]
            yield c


def _eval_with_statement(c, project_id):
    stmt = _stmt("e-rev")
    c.store.save_evaluation(_record("e-rev", "302", statements=[stmt]))
    c.store.conn.execute("UPDATE evaluations SET project_id=? WHERE id='e-rev'",
                         [project_id])
    c.store.conn.execute(
        "INSERT INTO evaluation_projects (evaluation_id,project_id,added_at,"
        "added_by) VALUES ('e-rev',?,?,NULL)",
        [project_id, datetime.now(timezone.utc)])
    return "e-rev", stmt.id


def _rows(c, sid):
    return [r[0] for r in c.store.conn.execute(
        "SELECT user_session FROM user_validations WHERE statement_id=?", [sid]
    ).fetchall()]


def test_validate_records_the_caller_and_ignores_a_spoofed_field(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    uid, cur = _make_user(client, admin, "cur@x.org", "Cura",
                          rights=acc.CURATOR, project_id=pid)
    eid, sid = _eval_with_statement(client, pid)
    r = client.post(f"/evaluation/{eid}/validate", headers=cur, json={
        "statement_id": sid, "action": "accepted",
        "user_session": "someone-else"})
    assert r.status_code == 200, r.text
    assert _rows(client, sid) == [uid]


def test_old_client_body_without_the_field_works_and_tally_names_the_user(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    uid, cur = _make_user(client, admin, "cur@x.org", "Cura",
                          rights=acc.CURATOR, project_id=pid)
    eid, sid = _eval_with_statement(client, pid)
    for action in ("accepted", "accepted"):
        assert client.post(f"/evaluation/{eid}/validate", headers=cur,
                           json={"statement_id": sid, "action": action}
                           ).status_code == 200
    # a legacy row from before the change still counts as its own voter
    client.store.conn.execute(
        "INSERT INTO user_validations (id,evaluation_id,user_session,"
        "statement_id,action,timestamp) VALUES "
        "('legacy',?,?,?,'rejected',?)",
        [eid, "ui-user", sid, datetime.now(timezone.utc)])
    tally = client.app_mod._vote_summary(sid, named=True)
    assert tally["accepted"] == 1 and tally["rejected"] == 1
    names = [v["by"] for v in tally["votes"]]
    assert sorted(names) == ["Cura", "a reader"]


def test_bank_validate_records_the_caller(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    uid, cur = _make_user(client, admin, "cur@x.org", "Cura",
                          rights=acc.CURATOR, project_id=pid)
    _eid, sid = _eval_with_statement(client, pid)
    r = client.post(f"/statements/{sid}/validate", headers=cur,
                    json={"action": "accepted", "user_session": "anonymous"})
    assert r.status_code == 200, r.text
    assert _rows(client, sid) == [uid]


def test_override_records_the_caller(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    eid, _sid = _eval_with_statement(client, pid)
    me = client.get("/auth/me", headers=admin).json()
    r = client.post(f"/evaluation/{eid}/override", headers=admin, json={
        "consideration_key": "overall", "rating": "High",
        "rationale": "because", "user_session": "spoof",
        "references": [{"type": "pmid", "value": "123456"}]})
    assert r.status_code == 200, r.text
    rec = client.store.get_evaluation(eid)
    assert [o.overridden_by for o in rec.rating_overrides] == [me["id"]]


def test_unauthenticated_and_pending_callers_are_refused(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    eid, sid = _eval_with_statement(client, pid)
    body = {"statement_id": sid, "action": "accepted", "user_session": "anonymous"}
    assert client.post(f"/evaluation/{eid}/validate", json=body
                       ).status_code in (401, 403)
    assert _rows(client, sid) == []


def test_the_helper_rejects_anonymous_and_unapproved(client):
    from fastapi import HTTPException
    from types import SimpleNamespace
    helper = client.app_mod._reviewer_id

    def req(role, uid):
        return SimpleNamespace(state=SimpleNamespace(
            caller=acc.Caller(user_id=uid, email="e", name="n", role=role,
                              session_token="")))
    assert helper(req(acc.USER if hasattr(acc, "USER") else "user", "u-1")) == "u-1"
    for role, uid, code in (("user", "anonymous", 401), ("user", "", 401),
                            (acc.PENDING, "u-2", 403)):
        with pytest.raises(HTTPException) as e:
            helper(req(role, uid))
        assert e.value.status_code == code
    with pytest.raises(HTTPException):
        helper(SimpleNamespace(state=SimpleNamespace()))


def test_admin_logs_carry_ids_not_emails(client, caplog):
    admin = _admin(client)
    with caplog.at_level(logging.DEBUG):
        uid, _tok = _make_user(client, admin, "private.person@x.org", "Pat")
        client.delete(f"/admin/users/{uid}", headers=admin)
    assert uid in caplog.text
    assert "@" not in "\n".join(r.getMessage() for r in caplog.records
                                if r.name.startswith("ponder."))


def test_remaining_admin_info_logs_carry_ids_not_emails(client, caplog):
    """Update-account, delete-KER and delete-assessment must not log e-mails."""
    admin = _admin(client)
    pid = _a_project(client, admin)
    uid, _tok = _make_user(client, admin, "private.person@x.org", "Pat")
    eid, _sid = _eval_with_statement(client, pid)
    ker_id = client.store.conn.execute(
        "SELECT ker_id FROM evaluations WHERE id=?", [eid]).fetchone()[0]
    with caplog.at_level(logging.DEBUG):
        r1 = client.patch(f"/admin/users/{uid}", headers=admin,
                          json={"name": "Pat Two"})
        r2 = client.delete(f"/admin/evaluations/{eid}", headers=admin)
        client.store.save_evaluation(_record("e-rev2", "302",
                                             statements=[_stmt("e-rev2")]))
        r3 = client.delete(f"/admin/kers/{ker_id}", headers=admin)
    assert r1.status_code == 200, r1.text
    assert r2.status_code == 200, r2.text
    assert r3.status_code == 200, r3.text
    texts = [r.getMessage() for r in caplog.records
             if r.name.startswith("ponder.")]
    assert any("updated account" in t for t in texts)
    assert any("DELETED assessment" in t for t in texts)
    assert any("DELETED all" in t for t in texts)
    assert "@" not in "\n".join(texts)
