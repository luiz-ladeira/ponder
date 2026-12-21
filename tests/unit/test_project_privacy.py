"""Project console, step 3: privacy.

What is tested, in the order the owner decisions give it:

* custom items are private from their first row, and only full-access members
  can change that (``PATCH .../visibility``, capability ``administer``);
* a custom item cannot be put into a second project unless somebody says so;
* the Evidence bank never carries a custom or private statement into another
  project, and its stats are scoped like its listing;
* a public project is a read-only demo whose payloads carry no user data
  (a seeded-PII scan), and a validation is signed by the caller, not the body.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.api import visibility as vis
from backend.store import accounts as acc
from backend.store import entities_db
from tests.unit.test_statement_bank import _record, _stmt

@pytest.fixture(autouse=True)
def _sharing_on(monkeypatch):
    """These tests cover the kept sharing mechanism (QL-1: off by default)."""
    monkeypatch.setenv("PONDER_ENABLE_SHARING", "1")


PII_NAME = "Quillfeather Zyxwv"
PII_EMAIL = "quillfeather.zyxwv@pii.test"
PII_ORCID = "0000-0002-9999-1234"


def _login(c, email, password):
    r = c.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _member(c, admin, email, name=None):
    c.post("/admin/users", headers=admin,
           json={"name": name or email.split("@")[0], "email": email,
                 "password": "memberpassword1", "role": "user"})
    uid = _uid(c, admin, email)
    c.patch(f"/admin/users/{uid}", headers=admin,
            json={"password": "memberpassword1"})
    return uid, _login(c, email, "memberpassword1")


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            root = _uid(c, admin, "root@example.test")
            owner_id, owner = _member(c, admin, "owner@example.test")
            out_id, outsider = _member(c, admin, "out@example.test")
            ro_id, reader = _member(c, admin, "reader@example.test")
            pid = c.post("/admin/projects", headers=admin,
                         json={"name": "Owned", "owner_id": root}).json()["id"]
            other = c.post("/admin/projects", headers=admin,
                           json={"name": "Elsewhere",
                                 "owner_id": root}).json()["id"]
            for uid, proj, rights in ((owner_id, pid, acc.FULL),
                                      (ro_id, pid, acc.READ_ONLY),
                                      (out_id, other, acc.FULL)):
                c.post(f"/admin/projects/{proj}/members", headers=admin,
                       json={"user_id": uid, "rights": rights})
            yield {"app": app_mod, "c": c, "admin": admin, "pid": pid,
                   "other": other, "owner": owner, "owner_id": owner_id,
                   "outsider": outsider, "out_id": out_id, "reader": reader,
                   "store": app_mod._store}


def _create_authored_ke(world, headers=None):
    r = world["c"].post(
        "/authored/ke", headers={**(headers or world["owner"]),
                                 "X-Ponder-Project": world["pid"]},
        json={"title": "Reduced testosterone synthesis",
              "short_name": "Reduced testosterone",
              "description": "Testosterone concentration in Leydig cells is "
                             "reduced relative to control animals.",
              "biological_organization_level": "Cellular",
              "custom_justification": "AOP-Wiki has no event for this step."})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _aop_row(world, aop_id, eval_id="AE-1", project=None):
    conn = world["store"].conn
    conn.execute(
        "INSERT INTO aop_evaluations (id,aop_id,version,snapshot_ver,payload,"
        "created_at) VALUES (?,?,?,?,?,?)",
        [eval_id, aop_id, 1, "test", json.dumps({"title": "T", "origin": "x"}),
         datetime.now(timezone.utc)])
    entities_db.add_item_to_project(conn, project_id=project or world["pid"],
                                    kind="aop_eval", item_id=eval_id,
                                    allow_share=True)
    return eval_id


# ── the migration ────────────────────────────────────────────────────────────

def test_the_visibility_columns_exist_on_both_tables(world):
    for table in ("ke_evaluations", "authored_entities"):
        cols = {r[0] for r in world["store"].conn.execute(
            f"SELECT column_name FROM information_schema.columns "
            f"WHERE table_name='{table}'").fetchall()}
        assert {"visibility", "visibility_confirmed_by",
                "visibility_confirmed_at"} <= cols


# ── custom items are private from the first row ──────────────────────────────

def test_an_authored_key_event_is_created_private(world):
    eid = _create_authored_ke(world)
    assert vis.component_visibility(world["store"].conn, "authored_entities",
                                    eid) == vis.PRIVATE


def test_a_custom_ker_assessment_is_created_private_and_a_wiki_one_inherits(world):
    store = world["store"]
    store.save_evaluation(_record("EV-C", "PR0001"), project_id=world["pid"])
    store.save_evaluation(_record("EV-W", "1688"), project_id=world["pid"])
    assert vis.component_visibility(store.conn, "evaluations",
                                    "EV-C") == vis.PRIVATE
    assert vis.component_visibility(store.conn, "evaluations",
                                    "EV-W") == vis.INHERIT


# ── changing it ──────────────────────────────────────────────────────────────

def test_the_owner_can_share_an_authored_entity_and_it_is_audited(world):
    c, eid = world["c"], _create_authored_ke(world)
    url = f"/authored/ke/{eid}/visibility"
    assert c.get(f"/authored/ke/{eid}", headers=world["outsider"]
                 ).status_code == 404
    # Opening a private component to the platform is wider than its project.
    assert c.patch(url, headers=world["owner"],
                   json={"visibility": "platform"}).status_code == 400
    ok = c.patch(url, headers=world["owner"],
                 json={"visibility": "platform", "confirm_more_open": True})
    assert ok.status_code == 200, ok.text
    assert vis.component_visibility(world["store"].conn, "authored_entities",
                                    eid) == vis.PLATFORM
    assert c.get(f"/authored/ke/{eid}", headers=world["outsider"]
                 ).status_code == 200
    audit = world["store"].conn.execute(
        "SELECT COUNT(*) FROM admin_audit WHERE action='visibility.change' "
        "AND subject_id=?", [eid]).fetchone()[0]
    assert audit == 1


def test_a_read_only_member_and_a_non_member_cannot_change_it(world):
    c, eid = world["c"], _create_authored_ke(world)
    url = f"/authored/ke/{eid}/visibility"
    body = {"visibility": "platform", "confirm_more_open": True}
    assert c.patch(url, headers=world["reader"], json=body).status_code == 403
    assert c.patch(url, headers=world["outsider"], json=body).status_code == 404


def test_public_stays_a_tool_administrators(world):
    eid = _create_authored_ke(world)
    r = world["c"].patch(f"/authored/ke/{eid}/visibility",
                         headers=world["owner"],
                         json={"visibility": "public", "confirm_more_open": True})
    assert r.status_code == 400
    assert "tool administrator" in r.json()["detail"]


def test_a_relationship_id_does_not_open_the_key_event_route(world):
    eid = _create_authored_ke(world)
    r = world["c"].patch(f"/authored/ker/{eid}/visibility",
                         headers=world["owner"],
                         json={"visibility": "platform",
                               "confirm_more_open": True})
    assert r.status_code == 404


def test_an_aop_is_changed_by_its_pa_code_too(world):
    _aop_row(world, "PA0007", "AE-PA")
    r = world["c"].patch("/aop/PA0007/visibility", headers=world["owner"],
                         json={"visibility": "private"})
    assert r.status_code == 200, r.text
    assert vis.component_visibility(world["store"].conn, "aop_evaluations",
                                    "AE-PA") == vis.PRIVATE
    assert world["c"].patch("/aop/PA0007/visibility", headers=world["reader"],
                            json={"visibility": "private"}).status_code == 403


def test_a_key_event_assessment_is_changed_through_its_route(world):
    conn = world["store"].conn
    conn.execute(
        "INSERT INTO ke_evaluations (id,ke_id,version,snapshot_ver,complete,"
        "payload,created_at) VALUES ('KE-1','1496',1,'t',FALSE,'{}',?)",
        [datetime.now(timezone.utc).replace(tzinfo=None)])
    entities_db.add_item_to_project(conn, project_id=world["pid"],
                                    kind="ke_eval", item_id="KE-1")
    r = world["c"].patch("/ke-eval/KE-1/visibility", headers=world["owner"],
                         json={"visibility": "private"})
    assert r.status_code == 200, r.text
    assert vis.component_visibility(conn, "ke_evaluations", "KE-1") == vis.PRIVATE


# ── a custom item stays in its project ───────────────────────────────────────

def test_a_custom_item_refuses_a_second_project_unless_shared(world):
    conn = world["store"].conn
    _aop_row(world, "PA0009", "AE-CUSTOM")
    with pytest.raises(ValueError, match="private to its project"):
        entities_db.add_item_to_project(
            conn, project_id=world["other"], kind="aop_eval",
            item_id="AE-CUSTOM")
    entities_db.add_item_to_project(
        conn, project_id=world["other"], kind="aop_eval",
        item_id="AE-CUSTOM", allow_share=True)
    assert set(entities_db.projects_of_item(conn, "aop_eval", "AE-CUSTOM")) == {
        world["pid"], world["other"]}


def test_a_wiki_aop_may_sit_in_two_projects(world):
    conn = world["store"].conn
    _aop_row(world, "29", "AE-WIKI")
    entities_db.add_item_to_project(conn, project_id=world["other"],
                                    kind="aop_eval", item_id="AE-WIKI")


def test_a_custom_ker_assessment_is_not_shared_by_the_admin_route_by_default(world):
    store, c = world["store"], world["c"]
    store.save_evaluation(_record("EV-C2", "PR0002"), project_id=world["pid"])
    both = {"project_ids": [world["pid"], world["other"]]}
    assert c.patch("/admin/evaluations/EV-C2/project", headers=world["admin"],
                   json=both).status_code == 400
    assert c.patch("/admin/evaluations/EV-C2/project", headers=world["admin"],
                   json={**both, "allow_share": True}).status_code == 200


# ── the Evidence bank ────────────────────────────────────────────────────────

def _bank(world, name, ker_id, *, private=False):
    """An evaluation with one statement in the bank, in the owned project."""
    store = world["store"]
    stmt = _stmt(name, pmcid="PMC-" + name)
    store.save_evaluation(_record(name, ker_id, statements=[stmt]),
                          project_id=world["pid"])
    if private:
        vis.mark_private(store.conn, "evaluations", name)
    return stmt.id


def _carry(world, statement_id, evaluation_id):
    """A reuse into the other project: the link ``bank_ids_reused_into`` reads."""
    store = world["store"]
    # A use of the same statement (what the link is read from).
    from backend.store import statement_model
    origin = next(s for s in store.get_statements(
        store.get_bank_entry(statement_id)["evaluation_id"]) if s.id == statement_id)
    statement_model.write_use(
        store.conn,
        origin.model_copy(update={"id": acc.new_id(), "evaluation_id": evaluation_id,
                                  "origin": "bank",
                                  "reused_from_statement_id": statement_id}),
        subject_kind="ker", subject_id="1")
    store.conn.execute(
        "INSERT OR REPLACE INTO evaluation_projects VALUES (?,?,?,?)",
        [evaluation_id, world["other"], datetime.now(timezone.utc), None])


def test_reuse_candidates_skip_custom_and_private_sources(world):
    store = world["store"]
    wiki = _bank(world, "B-W", "1688")
    custom = _bank(world, "B-C", "PR0003")
    private = _bank(world, "B-P", "1689", private=True)

    def ids(**kw):
        return {c["statement_id"] for c in store.query_bank_candidates(**kw)}

    assert ids() == {wiki}
    assert ids(for_project_ids=[world["other"]]) == {wiki}
    assert ids(for_project_ids=[world["pid"]]) == {wiki, custom, private}


def test_listing_and_stats_are_scoped_and_skip_unshareable_rows(world):
    c = world["c"]
    wiki = _bank(world, "B-W", "1688")
    custom = _bank(world, "B-C", "PR0003")
    private = _bank(world, "B-P", "1689", private=True)
    for i, sid in enumerate((wiki, custom, private)):
        _carry(world, sid, f"CARRIER-{i}")
    outsider = {s["statement_id"] for s in
                c.get("/statements", headers=world["outsider"]).json()}
    assert outsider == {wiki}
    assert c.get("/statements/stats", headers=world["outsider"]
                 ).json()["total"] == 1
    mine = {s["statement_id"] for s in
            c.get("/statements", headers=world["owner"]).json()}
    assert mine == {wiki, custom, private}
    assert c.get("/statements/stats", headers=world["owner"]).json()["total"] == 3


# ── a validation is signed by the caller ─────────────────────────────────────

def test_the_validation_author_comes_from_the_session_not_the_body(world):
    sid = _bank(world, "B-V", "1688")
    r = world["c"].post(f"/statements/{sid}/validate", headers=world["owner"],
                        json={"action": "accepted",
                              "user_session": "somebody-else"})
    assert r.status_code == 200, r.text
    who = [row[0] for row in world["store"].conn.execute(
        "SELECT user_session FROM user_validations WHERE statement_id=?",
        [sid]).fetchall()]
    assert who == [world["owner_id"]]


# ── the public demo ──────────────────────────────────────────────────────────

def _seed_public_project(world):
    """A project holding a person's name everywhere a person can appear."""
    c, store = world["c"], world["store"]
    pii_id, _ = _member(c, world["admin"], PII_EMAIL, name=PII_NAME)
    store.conn.execute("UPDATE users SET orcid=?, orcid_name=? WHERE id=?",
                       [PII_ORCID, PII_NAME, pii_id])
    c.post(f"/admin/projects/{world['pid']}/members", headers=world["admin"],
           json={"user_id": pii_id, "rights": acc.FULL})
    rec = _record("EV-PUB", "1688")
    rec.query_mechanism_rationale = f"Reviewed by {PII_NAME} ({PII_EMAIL})."
    store.save_evaluation(rec, project_id=world["pid"])
    conn = store.conn
    _aop_row(world, "29", "AE-PUB")
    conn.execute("UPDATE project_items SET added_by=? WHERE item_id='AE-PUB'",
                 [pii_id])
    conn.execute("UPDATE evaluations SET project_id=? WHERE id='EV-PUB'",
                 [world["pid"]])
    r = c.patch(f"/projects/{world['pid']}/visibility", headers=world["admin"],
                json={"visibility": "public"})
    assert r.status_code == 200, r.text
    return pii_id


_PUBLIC_READS = ("/projects/{pid}/items", "/projects/{pid}/aops",
                 "/projects/{pid}/members", "/evaluation/EV-PUB")


def test_a_public_project_is_readable_and_carries_no_user_data(world):
    pii_id = _seed_public_project(world)
    c = world["c"]
    served = 0
    for path in _PUBLIC_READS:
        r = c.get(path.format(pid=world["pid"]), headers=world["outsider"])
        assert r.status_code in (200, 404, 403), (path, r.status_code)
        served += r.status_code == 200
        for secret in (PII_NAME, PII_EMAIL, PII_ORCID, pii_id,
                       PII_NAME.split()[0]):
            assert secret.lower() not in r.text.lower(), (path, secret)
    assert served >= 3, "the public project was not readable"


def test_the_scan_can_see_what_it_looks_for(world):
    """The control: a member of the same project DOES receive the name."""
    _seed_public_project(world)
    body = world["c"].get(f"/projects/{world['pid']}/members",
                          headers=world["owner"]).text
    assert PII_NAME in body


def test_a_public_project_refuses_every_write_from_a_non_member(world):
    _seed_public_project(world)
    c, h = world["c"], world["outsider"]
    for method, path in (
            ("PATCH", "/evaluation/EV-PUB/visibility"),
            ("PUT", "/aop/AE-PUB/levels"),
            ("POST", "/aop/AE-PUB/assess"),
            ("POST", "/evaluation/EV-PUB/reassess"),
            ("PATCH", f"/projects/{world['pid']}/visibility")):
        r = c.request(method, path, headers=h, json={"visibility": "private"})
        assert r.status_code in (403, 404), (method, path, r.status_code)


def test_the_filter_drops_person_fields_and_scrubs_known_values(world):
    store = world["store"]
    pii_id = _seed_public_project(world)
    out = vis.anonymise(
        {"added_by": pii_id, "reviewer": "x", "user_id": "u", "title": "ok",
         "note": f"by {PII_NAME}", "nested": [{"created_by": "z", "n": 1}]},
        store.conn)
    assert out == {"title": "ok", "note": f"by {vis.REDACTED}",
                   "nested": [{"n": 1}]}


def test_a_body_that_cannot_be_scanned_is_not_served_publicly(world):
    conn = world["store"].conn
    assert vis.anonymise_body(b"PK\x03\x04", "application/zip", conn) is None
    assert vis.anonymise_body(b'{"a": 1}', "application/json", conn) == b'{"a":1}'


# ── a private entry is not discoverable from another project (PC-8) ─────────

def _strategy_body(ke_id):
    ke = {"origin": "custom", "title": "x", "custom_justification": "j"}
    return {"custom_ker": {"upstream": {**ke, "authored_id": ke_id},
                           "downstream": ke}}


def test_the_strategy_preview_refuses_another_projects_authored_id(world, monkeypatch):
    monkeypatch.setattr(world["app"], "_require_segmenter", lambda: None)
    eid = _create_authored_ke(world)
    r = world["c"].post("/search-strategy", headers=world["outsider"],
                        json=_strategy_body(eid))
    assert r.status_code == 404
    assert eid not in r.text or "was not found" in r.text


def test_the_ke_assessment_list_is_scoped_to_the_callers_projects(world):
    conn = world["store"].conn
    conn.execute(
        "INSERT INTO ke_evaluations (id,ke_id,version,snapshot_ver,complete,"
        "payload,created_at) VALUES ('KE-1','1496',1,'t',FALSE,'{}',?)",
        [datetime.now(timezone.utc).replace(tzinfo=None)])
    entities_db.add_item_to_project(conn, project_id=world["pid"],
                                    kind="ke_eval", item_id="KE-1")
    c = world["c"]
    assert [r["id"] for r in c.get("/ke-evals", headers=world["owner"]).json()] == ["KE-1"]
    assert c.get("/ke-evals", headers=world["outsider"]).json() == []


def test_the_ke_list_carries_structure_ratings_and_project(world):
    conn = world["store"].conn
    payload = {"structure": {"title": "Cell activation", "short_name": "Activation",
                             "biological_organization_level": "Cellular",
                             "description": "AOP-Wiki prose"},
               "topic_results": {"description": {"rating": "High"},
                                 "other": {"rating": None}},
               "statements": [{}, {}], "topics_failed": {"sex": "x"}}
    conn.execute(
        "INSERT INTO ke_evaluations (id,ke_id,version,snapshot_ver,complete,"
        "payload,created_at) VALUES ('KE-2','398',1,'t',TRUE,?,?)",
        [json.dumps(payload), datetime.now(timezone.utc).replace(tzinfo=None)])
    entities_db.add_item_to_project(conn, project_id=world["pid"],
                                    kind="ke_eval", item_id="KE-2")
    row = world["c"].get("/ke-evals", headers=world["owner"]).json()[0]
    assert (row["title"], row["level"], row["short_name"]) == (
        "Cell activation", "Cellular", "Activation")
    assert row["ratings"] == {"description": "High"}
    assert row["n_statements"] == 2 and row["failed_topics"] == ["sex"]
    assert row["projects"][0]["id"] == world["pid"]
    assert "AOP-Wiki prose" not in json.dumps(row)


def test_the_ke_directory_lists_aop_and_ker_key_events_scoped_to_members(world):
    """A KE appears from an assembled AOP or an assessed KER, with no ke_eval row."""
    conn = world["store"].conn
    ke = lambda i, t: {"structure": {"aop_wiki_id": i, "id": f"k{i}", "title": t,
                                     "short_name": "s",
                                     "biological_organization_level": "Organ"}}
    conn.execute(
        "INSERT INTO aop_evaluations (id,aop_id,version,snapshot_ver,payload,created_at) "
        "VALUES ('A-1','277',1,'t',?,?)",
        [json.dumps({"key_events": [ke("1700", "Liver injury"), ke("202", "Other")]}),
         datetime.now(timezone.utc)])
    entities_db.add_item_to_project(conn, project_id=world["pid"],
                                    kind="aop_eval", item_id="A-1")
    c = world["c"]
    rows = {r["ke_id"]: r for r in c.get("/kes", headers=world["owner"]).json()}
    assert set(rows) == {"1700", "202"}
    assert rows["1700"]["title"] == "Liver injury" and rows["1700"]["level"] == "Organ"
    assert rows["1700"]["aops"] == ["277"] and rows["1700"]["id"] == ""
    assert rows["1700"]["projects"][0]["id"] == world["pid"]
    assert c.get("/kes", headers=world["outsider"]).json() == []


def test_a_key_event_without_an_assessment_has_a_code_a_date_and_scoped_downloads(world):
    conn = world["store"].conn
    conn.execute(
        "INSERT INTO aop_evaluations (id,aop_id,version,snapshot_ver,payload,created_at) "
        "VALUES ('A-2','277',1,'t',?,?)",
        [json.dumps({"key_events": [{"structure": {"aop_wiki_id": "1700", "id": "k1700",
                                                   "title": "Liver injury"}}]}),
         datetime(2026, 12, 3, tzinfo=timezone.utc)])
    entities_db.add_item_to_project(conn, project_id=world["pid"],
                                    kind="aop_eval", item_id="A-2")
    c = world["c"]
    row = {r["ke_id"]: r for r in c.get("/kes", headers=world["owner"]).json()}["1700"]
    assert row["id"] == "" and row["code"] == "KE-1700"
    assert row["created_at"].startswith("2026-12-03")
    # The downloads of a key event with no assessment are scoped like the list.
    for path in ("report", "report.pdf", "session-log", "export.zip"):
        assert c.get(f"/ke/1700/{path}", headers=world["outsider"]).status_code == 404, path
    assert c.get("/ke/9999/report", headers=world["owner"]).status_code == 404


def test_the_ke_directory_lists_authored_key_events_scoped_to_members(world):
    eid = _create_authored_ke(world)
    c = world["c"]
    rows = {r["ke_id"]: r for r in c.get("/kes", headers=world["owner"]).json()}
    assert rows[eid]["title"] == "Reduced testosterone synthesis"
    assert rows[eid]["level"] == "Cellular" and rows[eid]["id"] == ""
    assert rows[eid]["projects"][0]["id"] == world["pid"]
    assert c.get("/kes", headers=world["outsider"]).json() == []
    assert c.delete(f"/authored/ke/{eid}", headers=world["owner"]).status_code == 200
    assert c.get("/kes", headers=world["owner"]).json() == []


# ── review fixes: ker_id, project deletion ──────────────────────────────────

def test_evaluate_drops_a_client_chosen_ker_id_from_another_project(world, monkeypatch):
    app_mod, store = world["app"], world["store"]
    store.save_evaluation(_record("EV-O", "PR0009"), project_id=world["other"])
    seen = []

    async def fake_job(job_id, req):
        seen.append(req)

    monkeypatch.setattr(app_mod, "_require_segmenter", lambda: None)
    monkeypatch.setattr(app_mod, "_run_evaluation_job", fake_job)
    ke = {"origin": "custom", "title": "x", "custom_justification": "j"}
    r = world["c"].post(
        "/evaluate", headers={**world["owner"], "X-Ponder-Project": world["pid"]},
        json={"ker_id": "PR0009", "custom_ker": {"upstream": ke, "downstream": ke}})
    assert r.status_code == 200, r.text
    assert seen and seen[0].ker_id and seen[0].ker_id != "PR0009"
    assert store.list_evaluations_for_ker("PR0009", [world["pid"]]) == []


def test_a_project_holding_a_shared_item_is_deleted_and_the_item_stays(world):
    c, conn = world["c"], world["store"].conn
    _aop_row(world, "29", "AE-HELD")
    r = c.delete(f"/admin/projects/{world['pid']}", headers=world["admin"])
    assert r.status_code == 200, r.text
    assert conn.execute("SELECT COUNT(*) FROM projects WHERE id=?",
                        [world["pid"]]).fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM aop_evaluations WHERE id='AE-HELD'"
                        ).fetchone()[0] == 1


def test_deleting_a_project_removes_its_requests_and_links(world):
    c, conn = world["c"], world["store"].conn
    pid = c.post("/admin/projects", headers=world["admin"],
                 json={"name": "Scratch", "owner_id": world["owner_id"]}).json()["id"]
    conn.execute(
        "INSERT INTO membership_requests (id,project_id,user_id,rights_asked,"
        "status,requested_at) VALUES ('MR-1',?,?,?,'pending',?)",
        [pid, world["out_id"], acc.FULL, datetime.now(timezone.utc)])
    r = c.delete(f"/admin/projects/{pid}", headers=world["admin"])
    assert r.status_code == 200, r.text
    for table in ("membership_requests", "project_items", "evaluation_projects"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table} WHERE project_id=?",
                            [pid]).fetchone()[0] == 0


def test_an_unassessed_key_event_carries_the_terms_edited_from_an_aop(world):
    """Shared entity_term rows (level, organ, cell) show on the KE list row, and win over the snapshot."""
    conn = world["store"].conn
    conn.execute(
        "INSERT INTO aop_evaluations (id,aop_id,version,snapshot_ver,payload,created_at) "
        "VALUES ('A-3','277',1,'t',?,?)",
        [json.dumps({"key_events": [{"structure": {
            "aop_wiki_id": "1700", "id": "k1700", "title": "Liver injury",
            "biological_organization_level": "Organ"}}]}),
         datetime.now(timezone.utc)])
    entities_db.add_item_to_project(conn, project_id=world["pid"],
                                    kind="aop_eval", item_id="A-3")
    c = world["c"]
    row = {r["ke_id"]: r for r in c.get("/kes", headers=world["owner"]).json()}["1700"]
    assert (row["level"], row["organ_term"], row["cell_term"]) == ("Organ", "", "")
    from backend.store import annotations_db as adb
    adb.ensure_annotation_tables(conn)
    for field, label in (("level", "Tissue"), ("organ_term", "liver"), ("cell_term", "hepatocyte")):
        conn.execute(
            "INSERT INTO entity_term (entity_kind, entity_id, field, label, free_text, mapped, "
            "source, recorded_at) VALUES ('key_event','1700',?,?,?,FALSE,'curator:aop-annotation',?)",
            [field, label, label, datetime.now(timezone.utc)])
    row = {r["ke_id"]: r for r in c.get("/kes", headers=world["owner"]).json()}["1700"]
    assert (row["level"], row["organ_term"], row["cell_term"]) == ("Tissue", "liver", "hepatocyte")
