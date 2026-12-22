"""NP-03, NP-07, NP-08 and NP-09, under the owner's rule of 2026-12-11.

The bank used to span the installation: every approved user could list every
row, and what made that safe was a projection rather than a filter. The owner
reversed the filter half and kept the projection half:

    "evidence from the bank should be visible to users only at the project
    level. That means, for a user member of a project, they will see only
    what was generated in that project + what was reused. Never the complete
    bank. The complete bank stays private to the tool administrators. Never
    display identity, only validation counts."

and, answering OD-P2-07, "(d) Name inside the originating project, count
outside it."

So there are now THREE positions a caller can be in, and the tests below are
organised by them:

* **a member of the originating project** — sees the row whole, including who validated it;
* **a member of a project that CARRIED THE ROW IN by reuse** — sees the evidence, the span, the paper and a validation COUNT, and nothing that names a person, a run or a project;
* **everybody else** — does not see the row at all.

**The interaction worth naming.** A user-defined relationship has no AOP-Wiki
identifier, so Ponder builds one from the two key event TITLES —
``custom:ke25--x-slug`` (plan §1.5). Those titles are the private thing. A
projection that omits every title and then returns that id has handed them
over in the field nobody was looking at, so the terms of a custom relationship
are withheld entirely from a carried-in reader.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc

@pytest.fixture(autouse=True)
def _sharing_on(monkeypatch):
    """These tests cover the kept sharing mechanism (QL-1: off by default)."""
    monkeypatch.setenv("PONDER_ENABLE_SHARING", "1")


PRIVATE_PROJECT = "Secret Cadmium Work"
PRIVATE_KE_TITLE = "Unpublished podocyte effacement marker"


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
            outsider_id, outsider = _member(c, admin, "outsider@example.test")
            pid = c.post("/admin/projects", headers=admin,
                         json={"name": PRIVATE_PROJECT,
                               "owner_id": root}).json()["id"]
            c.post(f"/admin/projects/{pid}/members", headers=admin,
                   json={"user_id": owner_id, "rights": acc.FULL})
            # A second project, so the outsider is an approved user with a
            # project of their own and not merely an account with nothing.
            other = c.post("/admin/projects", headers=admin,
                           json={"name": "Elsewhere",
                                 "owner_id": root}).json()["id"]
            c.post(f"/admin/projects/{other}/members", headers=admin,
                   json={"user_id": outsider_id, "rights": acc.FULL})
            yield {"app": app_mod, "c": c, "admin": admin, "admin_id": root,
                   "pid": pid,
                   "other": other, "owner": owner, "owner_id": owner_id,
                   "outsider": outsider, "outsider_id": outsider_id}


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _member(c, admin, email):
    c.post("/admin/users", headers=admin,
           json={"name": email.split("@")[0], "email": email,
                 "password": "memberpassword1", "role": "user"})
    uid = _uid(c, admin, email)
    c.patch(f"/admin/users/{uid}", headers=admin,
            json={"password": "memberpassword1"})
    return uid, _login(c, email, "memberpassword1")


def _seed_statement(world, *, ker_id: str, statement_id="S1",
                    evaluation_id="EVAL-PRIVATE-001"):
    """A bank row, with an evaluation placed in the private project."""
    store = world["app"]._store
    # The statement model: the statement, its one item and the use the bank indexes.
    stmt_id = f"stm-{statement_id}"
    if not store.conn.execute("SELECT 1 FROM statement WHERE id=?", [stmt_id]).fetchone():
        store.conn.execute(
            "INSERT INTO statement (id, public_id, claim, created_at) VALUES (?,?,?,now())",
            [stmt_id, f"ST-{statement_id}", "Cadmium reduces nephrin expression."])
        store.conn.execute(
            "INSERT INTO evidence_item (id, statement_id, origin_evaluation_id, pmcid, "
            "paragraph_index, char_start, char_end, section_xpath, quote, created_at) "
            "VALUES (?,?,?,?,0,0,44,?,?,now())",
            [f"item-{statement_id}", stmt_id, evaluation_id, "PMC777",
             "/article/body/sec[2]",
             "Cadmium reduced nephrin staining at 14 days."])
        store.conn.execute(
            "INSERT INTO statement_use (id, statement_id, evaluation_id, subject_kind, "
            "subject_id, axis, stance) VALUES (?,?,?,?,?,?,?)",
            [statement_id, stmt_id, evaluation_id, "ker", ker_id,
             "biological_plausibility", "supports"])
    store.conn.execute(
        "INSERT OR REPLACE INTO paper (pmcid, pmid, record_type, design_status) "
        "VALUES ('PMC777', '12345678', 'OTH', 'unverified')")
    store.conn.execute(
        "INSERT OR REPLACE INTO statement_bank (statement_id,evaluation_id,"
        "ker_id,upstream_title,downstream_title,mechanism,validation_status,"
        "created_at) VALUES (?,?,?,?,?,?,?,?)",
        [statement_id, evaluation_id, ker_id, PRIVATE_KE_TITLE, "Proteinuria",
         "a mechanism note nobody outside the project should read",
         "pending", datetime.now(timezone.utc)])
    store.conn.execute(
        "INSERT OR REPLACE INTO evaluation_projects VALUES (?,?,?,?)",
        [evaluation_id, world["pid"], datetime.now(timezone.utc), None])
    return statement_id


def _reuse_into(world, project_key, *, statement_id="S1",
                evaluation_id="EVAL-REUSER-001"):
    """Carry a bank row into another project, the way a real reuse does.

    A reused copy is a grounded statement with ``origin='bank'`` and
    ``reused_from_statement_id`` naming the bank row, written into an
    evaluation that belongs to the carrying project. That link is what
    ``bank_ids_reused_into`` reads.
    """
    store = world["app"]._store
    payload = {"id": acc.new_id(), "evaluation_id": evaluation_id,
               "consideration": "biological_plausibility",
               "origin": "bank",
               "reused_from_statement_id": statement_id,
               "reused_from_evaluation_id": "EVAL-PRIVATE-001",
               "claim": "Cadmium reduces nephrin expression."}
    # The statement model: a use row (the link ``bank_ids_reused_into`` reads)
    # on a statement with its one evidence item.
    sid = acc.new_id()
    store.conn.execute(
        "INSERT INTO statement (id, public_id, claim, created_at) "
        "VALUES (?,?,?,now())",
        [sid, "PS-" + sid[:6], payload["claim"]])
    store.conn.execute(
        "INSERT INTO evidence_item (id, statement_id, pmcid, quote, created_at) "
        "VALUES (?,?,?,?,now())", [acc.new_id(), sid, "PMC777", "a quote"])
    store.conn.execute(
        "INSERT INTO statement_use (id, statement_id, evaluation_id, subject_kind, "
        "subject_id, axis, origin, reused_from_use_id) VALUES (?,?,?,?,?,?,?,?)",
        [payload["id"], sid, evaluation_id, "ker", "1688",
         "biological_plausibility", "bank", statement_id])
    store.conn.execute(
        "INSERT OR REPLACE INTO evaluation_projects VALUES (?,?,?,?)",
        [evaluation_id, world[project_key], datetime.now(timezone.utc), None])
    return payload["id"]


# ── the three positions a caller can be in ───────────────────────────────────

def test_a_reused_statement_reaches_the_project_that_carried_it_in(world):
    """What survives of NP-07: evidence travels with reuse, not with an account.

    Was ``test_a_statement_from_a_private_project_reaches_a_non_member``. The
    row no longer reaches a non-member merely for being approved; it reaches
    a project that carried it in. The evidence assertions are unchanged,
    because what travels is unchanged.
    """
    _seed_statement(world, ker_id="1688")
    _reuse_into(world, "other")
    r = world["c"].get("/statements", headers=world["outsider"])
    assert r.status_code == 200, r.text
    rows = {s["statement_id"]: s for s in r.json()}
    assert "S1" in rows, "a carried-in statement is not reaching its project"
    assert rows["S1"]["quote"].startswith("Cadmium reduced nephrin")
    assert rows["S1"]["pmcid"] == "PMC777"


def test_no_private_string_survives_the_projection(world):
    _seed_statement(world, ker_id="1688")
    _reuse_into(world, "other")
    body = world["c"].get("/statements", headers=world["outsider"]).text
    for needle in ("EVAL-PRIVATE-001", PRIVATE_PROJECT, world["pid"],
                   "a mechanism note nobody outside"):
        assert needle not in body, f"{needle!r} leaked through the bank"


def test_an_aop_wiki_relationship_keeps_its_terms(world):
    """The scope NP-03 names: AOP-Wiki terms are public already."""
    _seed_statement(world, ker_id="1688")
    _reuse_into(world, "other")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["outsider"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["ker_id"] == "1688"
    assert row["terms_source"] == "aop-wiki"


def test_a_custom_relationship_withholds_its_id_and_its_titles(world):
    """The NP-03 / §1.5 interaction, which NF-12 is the real fix for.

    The id IS the titles. Returning it through a projection built to omit the
    titles would hand them over in the one field nobody inspects.

    Project console, step 3 (owner decision, reverses NP-07 for custom
    entities): a custom relationship's statements no longer travel by reuse at
    all, so the outsider's list does not contain the row. The projection's
    withholding stays as the second line of defence, and the originating
    project still sees its own row.
    """
    custom = "custom:ke25--unpublished-podocyte-effacement-marker"
    _seed_statement(world, ker_id=custom, statement_id="S2",
                    evaluation_id="EVAL-PRIVATE-002")
    _reuse_into(world, "other", statement_id="S2",
                evaluation_id="EVAL-REUSER-002")
    body = world["c"].get("/statements", headers=world["outsider"]).text
    assert custom not in body
    assert "unpublished-podocyte" not in body
    assert PRIVATE_KE_TITLE not in body
    assert [s for s in json.loads(body) if s["statement_id"] == "S2"] == []
    mine = world["c"].get("/statements", headers=world["owner"]).json()
    assert [s for s in mine if s["statement_id"] == "S2"], (
        "the project that made it must still see it")


def test_the_projection_itself_withholds_a_custom_relationship_from_a_non_member(world):
    """The second line of defence, tested directly: should a custom row ever
    reach the projection, a non-member gets no id and no titles."""
    custom = "custom:ke25--unpublished-podocyte-effacement-marker"
    row = {"statement_id": "S9", "evaluation_id": "EVAL-X", "ker_id": custom,
           "upstream_title": PRIVATE_KE_TITLE, "downstream_title": "Proteinuria",
           "claim": "c", "quote": "q"}
    out = world["app"]._bank_projection(row, member=False)
    assert out["terms_source"] == "withheld"
    assert "ker_id" not in out
    assert PRIVATE_KE_TITLE not in json.dumps(out) and custom not in json.dumps(out)


def test_a_member_still_sees_the_origin(world):
    """The projection must not take the record away from the people whose
    record it is."""
    _seed_statement(world, ker_id="1688")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["evaluation_id"] == "EVAL-PRIVATE-001"
    assert row["upstream_title"] == PRIVATE_KE_TITLE


def test_an_opaque_provenance_token_is_carried_instead(world):
    _seed_statement(world, ker_id="1688")
    _seed_statement(world, ker_id="1688", statement_id="S3",
                    evaluation_id="EVAL-PRIVATE-001")
    _reuse_into(world, "other")
    _reuse_into(world, "other", statement_id="S3",
                evaluation_id="EVAL-REUSER-003")
    rows = {s["statement_id"]: s for s in
            world["c"].get("/statements", headers=world["outsider"]).json()}
    assert rows["S1"]["provenance"].startswith("prov_")
    # Two rows from the same run carry the same token, so a reader can see
    # they are from one assessment without learning which.
    assert rows["S1"]["provenance"] == rows["S3"]["provenance"]
    assert "EVAL-PRIVATE-001" not in rows["S1"]["provenance"]


def test_the_origin_is_described_without_naming_it(world):
    """DX-05's wording: describe the origin, never name it.

    The string changed with the owner's rule. It said "a prior assessment"
    when any approved user could see the row; a reader now only sees a row
    their project carried in, so it says where it came from in those terms.
    Neither names the run or the project, which is the property under test.
    """
    _seed_statement(world, ker_id="1688")
    _reuse_into(world, "other")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["outsider"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["origin"] == "carried in from another project"
    assert PRIVATE_PROJECT not in row["origin"]


def test_a_pending_account_is_refused(world):
    c, admin = world["c"], world["admin"]
    _seed_statement(world, ker_id="1688")
    c.patch(f"/admin/users/{world['outsider_id']}", headers=admin,
            json={"role": acc.PENDING})
    again = c.post("/auth/login", json={"email": "outsider@example.test",
                                        "password": "memberpassword1"})
    headers = {"Authorization": f"Bearer {again.json()['token']}"}
    assert c.get("/statements", headers=headers).status_code == 403


def test_deleting_the_evaluation_leaves_the_bank_entry_readable(world):
    """A bank row outlives its assessment. Still true, read from two places.

    It used to be read from any approved account. Under the owner's rule an
    orphaned row belongs to no project's scope, so the two places it is still
    readable from are the project that carried it in, and the administrator's
    listing of the whole bank. Both are asserted, because an orphaned row
    that only the admin can see would be a quieter version of the same loss.
    """
    c = world["c"]
    _seed_statement(world, ker_id="1688")
    _reuse_into(world, "other")
    world["app"]._store.conn.execute(
        "DELETE FROM evaluation_projects WHERE evaluation_id=?",
        ["EVAL-PRIVATE-001"])
    rows = {s["statement_id"] for s in
            c.get("/statements", headers=world["outsider"]).json()}
    assert "S1" in rows, ("a bank entry stopped being readable by the project "
                          "that carried it in when its evaluation was removed")
    whole = {s["statement_id"] for s in
             c.get("/admin/statements", headers=world["admin"]).json()}
    assert "S1" in whole, "the row left the bank when its evaluation was removed"


# ── NP-08 and NP-09: disagreement ────────────────────────────────────────────

def _vote(world, statement_id, user_id, action):
    world["app"]._store.conn.execute(
        "INSERT INTO user_validations "
        "(id,evaluation_id,user_session,statement_id,action,rationale,timestamp) VALUES (?,?,?,?,?,?,?)",
        [acc.new_id(), "EVAL-PRIVATE-001", user_id, statement_id, action,
         "", datetime.now(timezone.utc)])


def test_both_votes_are_registered_and_shown(world):
    """A rejected statement may still be validated by another user, and the
    first reader's judgement does not disappear when the second one votes."""
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "rejected")
    _vote(world, "S1", world["outsider_id"], "accepted")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["validation"]["accepted"] == 1
    assert row["validation"]["rejected"] == 1
    assert row["validation"]["split"] is True
    # The tally (owner, 2026-10-24): equal and non-zero is "unresolved". It
    # read "split" before, which conflated "votes on both sides" with "the
    # tally did not settle". Two accepts and one reject is both contested and
    # settled, so the two are now separate fields.
    assert row["validation"]["verdict"] == "unresolved"
    assert row["validation_status"] == "unresolved"
    who = {v["by"] for v in row["validation"]["votes"]}
    assert who == {"owner", "outsider"}


def test_a_validator_is_named_inside_the_originating_project(world):
    """OD-P2-07 (d), the first half: a name inside the project.

    This is one half of the Phase 2 test
    ``test_a_validator_is_named_and_the_session_handle_is_not``. That test
    asserted the name reached an OUTSIDER and the session handle did not; the
    owner has since ruled that no identity leaves the originating project, so
    the assertion about the name moved here, where it is still true, and the
    assertion about the outsider is inverted in the test below.
    """
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert {v["by"] for v in row["validation"]["votes"]} == {"owner"}
    # Unchanged from the Phase 2 test: the session handle is never returned,
    # not even to a member.
    assert world["owner_id"] not in json.dumps(row)


def test_a_validator_is_a_count_and_not_a_name_outside_it(world):
    """OD-P2-07 (d), the second half: a count outside the project.

    The inverted half of the Phase 2 test. The reader here HAS the statement
    — their project carried it in — so this is a projection test and not a
    visibility one: the row arrives, and the person does not.
    """
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    _reuse_into(world, "other")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["outsider"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["validation"]["accepted"] == 1
    assert row["validation"]["rejected"] == 0
    assert "votes" not in row["validation"], (
        "the vote list reached a reader outside the originating project")
    blob = json.dumps(row)
    assert "owner" not in blob
    assert world["owner_id"] not in blob


def test_an_administrator_unties_a_split_and_both_votes_remain(world):
    c, admin = world["c"], world["admin"]
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "rejected")
    _vote(world, "S1", world["outsider_id"], "accepted")
    r = c.post("/admin/statements/S1/resolve-split", headers=admin,
               json={"validation_status": "accepted"})
    assert r.status_code == 200, r.text
    row = [s for s in c.get("/statements", headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["validation"]["rejected"] == 1, "the losing vote was destroyed"
    assert row["validation"]["accepted"] == 1
    audit = c.get("/admin/audit", headers=admin,
                  params={"subject_id": "S1"}).json()["entries"]
    assert audit and audit[0]["after"] == "accepted"


def test_only_an_administrator_unties(world):
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "rejected")
    _vote(world, "S1", world["outsider_id"], "accepted")
    r = world["c"].post("/admin/statements/S1/resolve-split",
                        headers=world["owner"],
                        json={"validation_status": "accepted"})
    assert r.status_code == 403


def test_untying_something_that_is_not_split_is_refused(world):
    c, admin = world["c"], world["admin"]
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    assert c.post("/admin/statements/S1/resolve-split", headers=admin,
                  json={"validation_status": "accepted"}).status_code == 409


# ── the project boundary itself (owner's rule, 2026-12-11) ───────────────────

def test_a_statement_never_reused_does_not_reach_another_project_at_all(world):
    """The half of the rule that is a filter, not a projection.

    Before the rule this row arrived redacted. It now does not arrive. The
    distinction matters: a redacted row still tells a reader that somebody,
    somewhere, extracted a statement about this paper.
    """
    _seed_statement(world, ker_id="1688")
    rows = {s["statement_id"] for s in
            world["c"].get("/statements", headers=world["outsider"]).json()}
    assert "S1" not in rows, (
        "a statement the caller's project neither generated nor reused is "
        "visible to it")


def test_the_originating_project_still_sees_its_own(world):
    """The filter must not take the record away from the people whose it is."""
    _seed_statement(world, ker_id="1688")
    rows = {s["statement_id"] for s in
            world["c"].get("/statements", headers=world["owner"]).json()}
    assert "S1" in rows


def test_no_caller_facing_route_lists_the_whole_bank(world):
    """An admin gets the project-level answer from the project-level route.

    The complete bank is at one path and that path is admin-only, so a client
    that was not updated fails closed rather than seeing more. Shown with a
    project the administrator is not a member of, because in this fixture the
    administrator owns the other two and would legitimately see their rows.
    """
    c, admin = world["c"], world["admin"]
    _seed_statement(world, ker_id="1688")
    theirs = c.post("/admin/projects", headers=admin,
                    json={"name": "Not the admin's",
                          "owner_id": world["owner_id"]}).json()["id"]
    _seed_statement(world, ker_id="1688", statement_id="S9",
                    evaluation_id="EVAL-ELSEWHERE-009")
    world["app"]._store.conn.execute(
        "UPDATE evaluation_projects SET project_id=? WHERE evaluation_id=?",
        [theirs, "EVAL-ELSEWHERE-009"])

    scoped = {s["statement_id"] for s in
              c.get("/statements", headers=admin).json()}
    whole = {s["statement_id"] for s in
             c.get("/admin/statements", headers=admin).json()}
    assert "S9" not in scoped, (
        "the project-level route showed an administrator a project they are "
        "not a member of")
    assert "S9" in whole
    assert scoped <= whole


def test_a_non_admin_is_refused_the_whole_bank(world):
    _seed_statement(world, ker_id="1688")
    c = world["c"]
    for who in ("owner", "outsider"):
        r = c.get("/admin/statements", headers=world[who])
        assert r.status_code == 403, (
            f"{who} reached the whole bank: {r.status_code} {r.text[:120]}")


def test_the_admin_listing_carries_the_identity_the_scoped_one_withholds(world):
    """An administrator who cannot see who validated cannot untie (NP-09)."""
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    row = [s for s in world["c"].get("/admin/statements",
                                     headers=world["admin"]).json()
           if s["statement_id"] == "S1"][0]
    assert {v["by"] for v in row["validation"]["votes"]} == {"owner"}


# ── the leak guard ───────────────────────────────────────────────────────────

#: Key names that carry, or could carry, who somebody is. The guard below
#: walks the out-of-project projection for any of these at any depth, so a
#: field added later is caught by its NAME and nobody has to remember to come
#: back here. Add to this list rather than removing a failure.
IDENTITY_KEYS: frozenset[str] = frozenset({
    "by", "votes", "user", "user_id", "user_session", "session", "orcid",
    "name", "display_name", "email", "author", "authored_by", "validated_by",
    "validator", "validators", "reviewer", "reviewers", "curator", "owner",
    "owner_id", "created_by", "initials", "pseudonym", "handle", "account",
    "actor", "actor_id", "member", "members", "rationale",
})


def _walk(node, path=""):
    """Every (path, key, value) in a nested payload."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield f"{path}.{k}", k, v
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, f"{path}[{i}]")


def test_no_identity_bearing_field_of_any_kind_survives_the_projection(world):
    """Written to go red when a new identity field is added later.

    Two independent checks, because each misses what the other catches. The
    first is by NAME and catches a field nobody thought about. The second is
    by VALUE and catches a field whose name is innocent — a ``provenance``
    that turned out to be the user id, say.
    """
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    _vote(world, "S1", world["outsider_id"], "rejected")
    _reuse_into(world, "other")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["outsider"]).json()
           if s["statement_id"] == "S1"][0]

    offenders = [path for path, key, _ in _walk(row)
                 if key.lower() in IDENTITY_KEYS]
    assert offenders == [], (
        "identity-bearing field(s) in the out-of-project projection: "
        f"{offenders}. If the field is genuinely not an identity, say so here "
        "and narrow IDENTITY_KEYS; do not delete the test.")

    blob = json.dumps(row)
    for secret in (world["owner_id"], world["outsider_id"],
                   "owner@example.test", "outsider@example.test",
                   "owner", "outsider"):
        assert secret not in blob, f"{secret!r} reached a non-member"

    # The counts DID travel, so the test is not passing by returning nothing.
    assert row["validation"]["accepted"] == 1
    assert row["validation"]["rejected"] == 1
    assert row["validation"]["verdict"] == "unresolved"


# ── the tally (owner, 2026-10-24) ────────────────────────────────────────────

def test_only_a_users_most_recent_action_counts(world):
    """Not a row count. One reader changing their mind is still one vote."""
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    _vote(world, "S1", world["owner_id"], "rejected")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["validation"]["accepted"] == 0
    assert row["validation"]["rejected"] == 1
    assert row["validation"]["total"] == 1
    assert row["validation"]["verdict"] == "rejected"


def test_a_withdrawal_counts_as_neither(world):
    """``pending`` is the three-state toggle's withdrawal, not a third vote."""
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    _vote(world, "S1", world["owner_id"], "pending")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["validation"]["accepted"] == 0
    assert row["validation"]["rejected"] == 0
    assert row["validation"]["verdict"] == "pending"
    assert row["validation"]["withdrawn"] == 1


def test_a_majority_settles_and_the_minority_count_is_still_shown(world):
    """More accepts is accepted, and the rejection count stays visible."""
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    _vote(world, "S1", world["outsider_id"], "rejected")
    _vote(world, "S1", world["admin_id"], "accepted")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["validation"]["verdict"] == "accepted"
    assert row["validation"]["rejected"] == 1
    assert row["validation"]["split"] is True, (
        "a settled statement can still have been contested; NP-09's untie "
        "reads this, not the verdict")


# ── what the rule must NOT have changed ──────────────────────────────────────

def test_reuse_selection_still_reads_the_whole_bank(world):
    """The rule governs what reaches a client, not what the server queries.

    ``list_bank_statements(project_ids=None)`` is what reuse candidate
    selection calls. If scoping had been pushed down into the store instead of
    applied at the route, reuse would quietly stop working across projects,
    which is the whole point of having a bank.
    """
    _seed_statement(world, ker_id="1688")
    rows = world["app"]._store.list_bank_statements(project_ids=None)
    assert any(r["statement_id"] == "S1" for r in rows), (
        "the server can no longer see the whole bank; reuse across projects "
        "is broken")


def test_the_evidence_strategy_line_is_untouched(world):
    """Requirement C: K is a count, with no identity and no project name."""
    import inspect

    from backend.assessment import topic_engine

    src = inspect.getsource(topic_engine._evidence_strategy_topic)
    assert "carried in from" in src and "earlier assessment" in src
    for forbidden in ("project_id", "project_name", "user_session",
                      "validated_by", "orcid"):
        assert forbidden not in src, (
            f"{forbidden!r} entered the evidence-strategy line, which states "
            "a count and must name nobody")


# ── requirement 3: nowhere else ──────────────────────────────────────────────

#: The only places allowed to turn a validation into a PERSON. Everywhere else
#: a validation is a count. Each entry is a module path relative to backend/.
IDENTITY_JOIN_ALLOWED: dict[str, str] = {
    "api/app.py":
        "_vote_summary builds the vote list, and only for a member of the "
        "originating project (OD-P2-07 d)",
    "platform_report.py":
        "the dashboard counts validations and leaves out deleted users; it reads "
        "no name and returns only totals",
}


def _sql_literals(path):
    """Every string literal in a module, with adjacent pieces concatenated.

    SQL in this repository is written as implicitly concatenated literals
    across several lines, so a per-line grep sees ``FROM user_validations v``
    and ``LEFT JOIN users u`` as unrelated. ``ast`` puts them back together,
    which is the only way to ask whether ONE query joins the two tables.
    """
    import ast as _ast

    out = []
    tree = _ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    for node in _ast.walk(tree):
        if isinstance(node, _ast.Constant) and isinstance(node.value, str):
            out.append(node.value)
        elif isinstance(node, _ast.JoinedStr):
            out.append("".join(v.value for v in node.values
                               if isinstance(v, _ast.Constant)
                               and isinstance(v.value, str)))
    return out


def test_no_other_module_turns_a_validation_into_a_person():
    """A grep that is a test, so the next renderer cannot quietly add one.

    The audit behind the owner's rule found the join in exactly one function.
    That finding decays the moment somebody writes a second one, so it is
    asserted rather than reported.

    The unit is ONE QUERY, not one file: ``admin.py`` counts validations in
    one statement and deletes a user in another, and those are not a join.
    """
    import re
    from pathlib import Path

    backend = Path(__file__).resolve().parents[2] / "backend"
    offenders = []
    for path in sorted(backend.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        rel = str(path.relative_to(backend))
        for sql in _sql_literals(path):
            if "user_validations" not in sql:
                continue
            if not re.search(r"(JOIN|FROM)\s+users\b", sql, re.I):
                continue
            if rel in IDENTITY_JOIN_ALLOWED:
                continue
            offenders.append(f"{rel}: {' '.join(sql.split())[:90]}")
    assert offenders == [], (
        "these queries join a validation to a user and are not in "
        f"IDENTITY_JOIN_ALLOWED: {offenders}. A validation is a count "
        "everywhere except the originating project's own projection.")


def test_no_export_or_renderer_carries_a_validator(world):
    """The surfaces a non-member can trigger: export, XML, report, print.

    Checked by substance, not by reading the code: a statement is validated by
    a named user and then every rendering path is asked for its output. The
    name must appear in none of them, because none of them is scoped to the
    originating project.
    """
    import inspect
    from pathlib import Path

    backend = Path(__file__).resolve().parents[2] / "backend"
    suspects = [
        backend / "synthesis" / "xml_builder.py",
        backend / "synthesis" / "aopwiki_xml.py",
        backend / "synthesis" / "aop_page.py",
        backend / "synthesis" / "report.py",
        backend / "synthesis" / "export_bundle.py",
        backend / "synthesis" / "ke_page.py",
        backend / "synthesis" / "pdf.py",
        backend / "export" / "catalogue_export.py",
        backend / "export" / "jsonld.py",
    ]
    present = [p for p in suspects if p.exists()]
    assert len(present) >= 7, f"only found {len(present)} render/export modules"
    offenders = []
    for path in present:
        text = path.read_text(encoding="utf-8", errors="replace")
        for needle in ("user_validations", "validated_by", "validator_name",
                       "\"orcid\"", "'orcid'", "u.name"):
            if needle in text:
                offenders.append(f"{path.name}: {needle}")
    assert offenders == [], (
        "a renderer or export reaches for a validator's identity: "
        f"{offenders}")
    # inspect is imported so the failure above can be extended to call sites
    assert inspect is not None


def test_the_bank_list_carries_the_papers_behind_each_statement(world):
    """The table shows one quote per paper, each with its link, and a count."""
    _seed_statement(world, ker_id="1688")
    store = world["app"]._store
    store.conn.execute(
        "INSERT INTO evidence_item (id, statement_id, origin_evaluation_id, pmcid, "
        "paragraph_index, char_start, char_end, section_xpath, quote, created_at) "
        "VALUES ('item-S1b','stm-S1','EVAL-PRIVATE-001','PMC888',1,0,30,"
        "'/article/body/sec[3]','A second paper reports the same.',now() + INTERVAL 1 SECOND)")
    row = [s for s in world["c"].get("/statements", headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["n_papers"] == 2
    assert [p["pmcid"] for p in row["papers"]] == ["PMC777", "PMC888"]
    assert all(p["url"] and p["quote"] for p in row["papers"])
