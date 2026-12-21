"""Rollout step 5: identity at the surface, erasure and release.

Names go to members only (through an id lookup), records carry ids, an erased
user is a tombstone, and the release export carries no user id and fails closed
on personal data. Everything goes through HTTP where a route exists.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc
from tests.unit.test_accounts_e2e import (
    _a_project, _admin, _login, _make_user)
from tests.unit.test_reviewer_identity import _eval_with_statement
from tests.unit.test_statement_bank import _record, _stmt

@pytest.fixture(autouse=True)
def _sharing_on(monkeypatch):
    """These tests cover the kept sharing mechanism (QL-1: off by default)."""
    monkeypatch.setenv("PONDER_ENABLE_SHARING", "1")


SEED_NAME = "Zed Seeded"
SEED_EMAIL = "zed.seeded@lab.example"
SEED_ORCID = "0000-0002-1825-0097"


def _make_client(monkeypatch, split):
    tmp = tempfile.TemporaryDirectory()
    monkeypatch.setenv("DB_PATH", os.path.join(tmp.name, "t.duckdb"))
    monkeypatch.setenv("PONDER_DATA_DIR", tmp.name)
    monkeypatch.setenv("PONDER_AUTH", "on")
    monkeypatch.setenv("PONDER_SPLIT_DB", "1" if split else "0")
    import importlib

    import backend.api.app as app_mod
    importlib.reload(app_mod)
    return tmp, app_mod


@pytest.fixture(params=["single", "split"])
def client(request, monkeypatch):
    tmp, app_mod = _make_client(monkeypatch, request.param == "split")
    with TestClient(app_mod.app) as c:
        c.store = app_mod._store        # type: ignore[attr-defined]
        c.app_mod = app_mod             # type: ignore[attr-defined]
        c.tmp = tmp.name                # type: ignore[attr-defined]
        yield c
    try:
        tmp.cleanup()
    except Exception:       # noqa: BLE001 - open handles on some platforms
        pass


def _world(c):
    admin = _admin(c)
    pid = _a_project(c, admin)
    uid, cur = _make_user(c, admin, SEED_EMAIL, SEED_NAME,
                          rights=acc.CURATOR, project_id=pid)
    c.store.conn.execute("UPDATE users SET orcid=? WHERE id=?", [SEED_ORCID, uid])
    return admin, pid, uid, cur


def _people(c, headers, pid, ids):
    return c.get(f"/projects/{pid}/people", headers=headers,
                 params={"ids": ids})


# ── the tally ────────────────────────────────────────────────────────────────

def test_tally_members_see_names_and_others_counts_only(client):
    admin, pid, uid, cur = _world(client)
    eid, sid = _eval_with_statement(client, pid)
    assert client.post(f"/evaluation/{eid}/validate", headers=cur, json={
        "statement_id": sid, "action": "accepted",
        "rationale": "fine"}).status_code == 200
    named = client.app_mod._vote_summary(sid, named=True)
    assert [v["by"] for v in named["votes"]] == [SEED_NAME]
    plain = client.app_mod._vote_summary(sid, named=False)
    assert "votes" not in plain and plain["accepted"] == 1
    assert SEED_NAME not in json.dumps(plain)


def test_the_tally_for_non_members_never_reads_users(client, monkeypatch):
    admin, pid, uid, cur = _world(client)
    _eid, sid = _eval_with_statement(client, pid)
    monkeypatch.setattr(client.store, "display_names",
                        lambda ids: pytest.fail("users read for a non-member"))
    assert client.app_mod._vote_summary(sid, named=False)["total"] == 0
    import inspect
    assert "JOIN users" not in inspect.getsource(client.app_mod._vote_summary)


# ── the lookup ───────────────────────────────────────────────────────────────

def test_lookup_is_uniform_for_unknown_outside_former_and_erased(client):
    admin, pid, uid, cur = _world(client)
    other_pid = _a_project(client, admin, "Other")
    out_id, _out = _make_user(client, admin, "out@x.org", "Outside Person",
                              rights=acc.CURATOR, project_id=other_pid)
    gone_id, _g = _make_user(client, admin, "gone@x.org", "Gone Person",
                             rights=acc.CURATOR, project_id=pid)
    assert client.delete(f"/admin/users/{gone_id}", headers=admin).status_code == 200
    former_id, _f = _make_user(client, admin, "former@x.org", "Former Person",
                               rights=acc.CURATOR, project_id=pid)
    client.delete(f"/admin/projects/{pid}/members/{former_id}", headers=admin)
    ids = [uid, out_id, gone_id, former_id, "no-such-id", "../x'; --"]
    r = _people(client, cur, pid, ids)
    assert r.status_code == 200, r.text
    got = {p["id"]: p for p in r.json()["people"]}
    assert got[uid]["name"] == SEED_NAME
    for i in ids[1:]:
        assert got[i] == {"id": i, "name": None}
    body = r.text
    for secret in ("Outside Person", "Gone Person", "Former Person", "deleted"):
        assert secret not in body


def test_lookup_refuses_non_members_even_on_a_public_project(client):
    admin, pid, uid, cur = _world(client)
    _oid, outsider = _make_user(client, admin, "out@x.org", "Outside Person")
    private = _people(client, outsider, pid, [uid])
    client.store.conn.execute("UPDATE projects SET visibility='public' WHERE id=?", [pid])
    public = _people(client, outsider, pid, [uid])
    assert private.status_code == public.status_code == 404
    assert private.text == public.text and SEED_NAME not in public.text
    # the member list had the same hole: it is closed too
    assert client.get(f"/projects/{pid}/members", headers=outsider).status_code == 404
    assert client.get(f"/projects/{pid}/members", headers=cur).status_code == 200


# ── authorship and the accept-complete binding ───────────────────────────────

def test_authored_entities_store_the_caller_id(client):
    admin, pid, uid, cur = _world(client)
    me = client.get("/auth/me", headers=admin).json()["id"]
    from tests.unit.test_authored_crud import _ke_body
    r = client.post("/authored/ke", headers={**admin, "X-Ponder-Project": pid},
                     json=_ke_body())
    assert r.status_code in (200, 201), r.text
    rows = client.store.conn.execute(
        "SELECT created_by FROM authored_entities").fetchall()
    assert rows and all(x[0] == me for x in rows)


def test_accept_complete_records_the_caller_not_the_claim(client):
    admin, pid, uid, cur = _world(client)
    eid, _sid = _eval_with_statement(client, pid)
    rec = client.store.get_evaluation(eid)
    from backend.models.evaluation import RunCompleteness
    rec.completeness = RunCompleteness(partial=True)
    client.store.update_evaluation(rec)
    r = client.post(f"/evaluation/{eid}/accept-complete", headers=admin,
                    json={"accepted_by": "Somebody Else", "note": "ok"})
    assert r.status_code == 200, r.text
    got = client.store.get_evaluation(eid).completeness
    assert got.accepted_as_complete_by == client.get(
        "/auth/me", headers=admin).json()["id"]
    assert "Somebody Else" not in r.text and uid not in r.json()["sentence"]


def test_override_narrative_carries_no_person(client):
    from backend.assessment import failure_ledger  # noqa: F401
    import inspect

    from backend.assessment import verdict_engine
    assert "overridden_by" not in "".join(
        ln for ln in inspect.getsource(verdict_engine).splitlines()
        if ln.lstrip().startswith(('f"', 'f\'')))


def test_migration_29_maps_names_emails_and_unknowns():
    import duckdb

    from backend.store import authored_db
    con = duckdb.connect(":memory:")
    con.execute("CREATE TABLE users (id VARCHAR, name VARCHAR, email VARCHAR)")
    con.execute("INSERT INTO users VALUES ('u1','Ann Lee','ann@x.org'),"
                "('u2','Twin','t1@x.org'),('u3','Twin','t2@x.org')")
    authored_db.ensure_authored_tables(con)
    now = datetime.now(timezone.utc)
    for eid, by in (("a", "Ann Lee"), ("b", "ANN@x.org"), ("c", "Twin"),
                    ("d", "u3"), ("e", "a user")):
        con.execute("INSERT INTO authored_entities VALUES (?,?,?,?,?,?,?,?)",
                    [eid, "ke", 1, now, by, None, None, by])
        con.execute("INSERT INTO authored_entity_versions VALUES (?,?,?,?,?,?,?)",
                    [eid, 1, json.dumps({"authored_by": by}), "e", now, by, ""])
    authored_db._m029_authors_to_ids(con)
    authored_db._m029_authors_to_ids(con)          # idempotent
    got = dict(con.execute("SELECT id, created_by FROM authored_entities").fetchall())
    assert got == {"a": "u1", "b": "u1", "c": "unknown_user", "d": "u3",
                   "e": "unknown_user"}
    pay = con.execute("SELECT CAST(payload AS VARCHAR) FROM authored_entity_versions "
                      "WHERE entity_id='a'").fetchone()[0]
    assert json.loads(pay)["authored_by"] == "u1"


# ── the tombstone ────────────────────────────────────────────────────────────

def test_tombstone_semantics_and_reregistration(client):
    admin, pid, uid, cur = _world(client)
    s = client.store
    s.save_user_key(uid, "sk-test-123456789")
    client.post("/admin/users", headers=admin, json={
        "name": "x", "email": "y@x.org", "password": "longenough1"})
    r = client.delete(f"/admin/users/{uid}", headers=admin)
    assert r.status_code == 200, r.text
    assert SEED_EMAIL not in r.text and r.json()["deleted"] == uid
    row = s.conn.execute(
        "SELECT name,email,orcid,password_hash,api_key_encrypted,deleted_at IS NOT NULL "
        "FROM users WHERE id=?", [uid]).fetchone()
    assert row[0] == "a deleted user" and row[1].endswith("@deleted.invalid")
    assert SEED_EMAIL not in row[1] and row[2] is None and row[4] is None
    assert row[3] == acc.NO_PASSWORD and row[5] is True
    assert s.get_user(uid) is None and s.display_names([uid])[uid]["name"] == "a deleted user"
    for table in ("sessions", "project_members"):
        assert s.conn.execute(f"SELECT count(*) FROM {table} WHERE user_id=?",
                              [uid]).fetchone()[0] == 0
    assert s.secrets.get(uid) in (None, "")
    # the audit trail keeps no person
    dump = json.dumps(s.conn.execute("SELECT actor_id,actor_name,actor_email,actor_orcid,action,subject_id,field,before_value,after_value,note FROM admin_audit").fetchall(),
                      default=str)
    assert SEED_NAME not in dump and SEED_ORCID not in dump
    assert SEED_EMAIL not in dump
    # the old token and the old e-mail no longer work
    assert client.get("/auth/me", headers=cur).status_code == 401
    assert client.post("/auth/login", json={
        "email": SEED_EMAIL, "password": "theirown123"}).status_code in (401, 403)
    # the e-mail can be registered again, as someone new
    uid2, _h = _make_user(client, admin, SEED_EMAIL, "Zed Again")
    assert uid2 != uid
    # a ledger line was written, without personal data
    ledger = (s._paths.assessments if getattr(s, "_split", False) else s._path) + ".erasures"
    text = open(ledger, encoding="utf-8").read()
    assert uid in text and SEED_NAME not in text and SEED_EMAIL not in text


def test_restore_replays_the_erasure(client):
    from backend.store import backup_set as bs
    admin, pid, uid, cur = _world(client)
    s = client.store
    bk = bs.backup_set(s, os.path.join(client.tmp, "bk"))
    assert client.delete(f"/admin/users/{uid}", headers=admin).status_code == 200
    main = s._paths.assessments if getattr(s, "_split", False) else s._path
    s.close()
    out = bs.restore_set(bk.directory, os.path.dirname(main), force=True, check=False)
    import duckdb
    path = out.restored.get("users") or out.restored["assessments"]
    con = duckdb.connect(path, read_only=True)
    try:
        row = con.execute("SELECT name, email, deleted_at IS NOT NULL FROM users WHERE id=?",
                          [uid]).fetchone()
    finally:
        con.close()
    assert row[0] == "a deleted user" and SEED_EMAIL not in row[1] and row[2] is True


# ── the release ──────────────────────────────────────────────────────────────

def _seed_public(c, pid, uid, cur, rationale="plain"):
    eid, sid = _eval_with_statement(c, pid)
    c.store.conn.execute("UPDATE projects SET visibility='public' WHERE id=?", [pid])
    assert c.post(f"/evaluation/{eid}/validate", headers=cur, json={
        "statement_id": sid, "action": "accepted",
        "rationale": rationale}).status_code == 200
    return eid, sid


def _release(c, admin):
    return c.post("/admin/release", headers=admin)


def test_release_carries_no_user_id_and_a_verifiable_manifest(client):
    import hashlib
    admin, pid, uid, cur = _world(client)
    eid, _sid = _seed_public(client, pid, uid, cur, rationale="a private reason")
    r = _release(client, admin)
    assert r.status_code == 200, r.text
    m = r.json()["manifest"]
    assert m["licence"] == "NOASSERTION"
    directory = os.path.join(client.tmp, r.json()["directory"])
    all_ids = [x[0] for x in client.store.conn.execute("SELECT id FROM users").fetchall()]
    for f in m["files"]:
        data = open(os.path.join(directory, f["name"]), "rb").read()
        assert hashlib.sha256(data).hexdigest() == f["sha256"]
        text = data.decode()
        assert all(i not in text for i in all_ids)
        assert "a private reason" not in text and SEED_NAME not in text
    assert m["files"][0]["records"] == 1 and m["files"][1]["records"] >= 1


def test_release_includes_public_records_only(client):
    admin, pid, uid, cur = _world(client)
    _eval_with_statement(client, pid)            # the project stays private
    r = _release(client, admin)
    assert r.status_code == 200, r.text
    assert [f["records"] for f in r.json()["manifest"]["files"]] == [0, 0]


@pytest.mark.parametrize("seed", [SEED_EMAIL, SEED_ORCID, SEED_NAME])
def test_release_fails_on_seeded_personal_data(client, seed):
    admin, pid, uid, cur = _world(client)
    eid, _sid = _seed_public(client, pid, uid, cur)
    assert client.post(f"/evaluation/{eid}/override", headers=admin, json={
        "consideration_key": "overall", "rating": "High",
        "rationale": f"as agreed with {seed}",
        "references": [{"type": "pmid", "value": "123456"}]}).status_code == 200
    r = _release(client, admin)
    assert r.status_code == 409 and seed not in r.text
    assert not os.path.exists(os.path.join(client.tmp, "releases")) or \
        not os.listdir(os.path.join(client.tmp, "releases"))


def test_release_still_works_after_an_erasure(client):
    admin, pid, uid, cur = _world(client)
    _seed_public(client, pid, uid, cur)
    assert client.delete(f"/admin/users/{uid}", headers=admin).status_code == 200
    r = _release(client, admin)
    assert r.status_code == 200, r.text


def test_release_scan_catches_a_legacy_name_in_the_progress_log():
    import re
    from backend.export import release
    pat = [re.compile(r"(?<!\w)Jane Doe(?!\w)", re.IGNORECASE)]
    rec = {"progress_log": ["Structure set by Jane Doe: 3 key event(s)"]}
    with pytest.raises(release.ReleaseBlocked):
        release._scan("aop_eval x", rec, pat)


def test_release_is_admin_only(client):
    admin, pid, uid, cur = _world(client)
    assert _release(client, cur).status_code in (401, 403)


# ── the sweep ────────────────────────────────────────────────────────────────

def test_an_outsider_sees_no_person_on_any_get_route(client):
    """Seed a person everywhere a person can be written, make the project
    public, then let an approved non-member walk every GET route."""
    from backend.api.policy import iter_routes
    from tests.unit.test_authored_crud import _ke_body
    admin, pid, uid, cur = _world(client)
    eid, sid = _seed_public(client, pid, uid, cur, rationale="because I said so")
    assert client.post("/authored/ke", headers=cur, json=_ke_body()).status_code in (200, 201, 403)
    client.post(f"/evaluation/{eid}/override", headers=admin, json={
        "consideration_key": "overall", "rating": "High", "rationale": "ok",
        "references": [{"type": "pmid", "value": "123456"}]})
    _oid, outsider = _make_user(client, admin, "out@x.org", "Outside Person")
    subs = {"eval_id": eid, "evaluation_id": eid, "project_id": pid,
            "statement_id": sid, "user_id": uid}
    seen = 0
    for method, path, _r in iter_routes(client.app_mod.app):
        if method != "GET" or path.startswith(("/admin", "/auth")):
            continue
        try:
            url = path.format(**subs)
        except KeyError:
            continue
        r = client.get(url, headers=outsider)
        seen += 1
        low = r.text.lower()
        for secret in (SEED_NAME.lower(), "zed.seeded", SEED_ORCID, uid):
            assert secret not in low, (path, secret)
    assert seen > 5
