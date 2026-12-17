"""P6: the statement model (``statement``, ``evidence_item``, ``statement_use``).

No model calls and no data directory. Every case runs in the split layout and in
the single file.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import pytest

from backend.models import GroundedStatement, PassageSpan, Stance, StatementStatus, UserValidation
from backend.store import catalogue_map as cmap
from backend.store import reconcile as rec
from backend.store import statement_model as sm
from backend.store.db import CausalityStore
from tests.unit.test_statement_bank import _record, _stmt

TABLES = ("statement", "evidence_item", "statement_use")


@pytest.fixture(params=["split", "single"])
def store(request, tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "1" if request.param == "split" else "0")
    s = CausalityStore(str(tmp_path / "causality.duckdb"))
    admin = s.get_user_by_email("admin@ponder.test")
    s.admin_id = admin["id"]
    s.pid = s.create_project(name="P", owner_id=admin["id"])["id"]
    s.pid2 = s.create_project(name="Q", owner_id=admin["id"])["id"]
    yield s
    s.close()


def _full(eval_id, **kw) -> GroundedStatement:
    """A statement with every field set, so a reload can be compared whole."""
    quote = "Mice given the compound lost weight within a week."
    base = dict(
        id=str(uuid.uuid4()), evaluation_id=eval_id, consideration_key="empirical_support",
        claim="The compound lowers body weight in mice.", ke_end="link",
        span=PassageSpan(
            pmcid="PMC7", section_xpath="body/sec[2]/p[3]", paragraph_index=4,
            char_start=10, char_end=10 + len(quote), verbatim_quote=quote,
            model_quote="lost weight", sentence_start=1, sentence_end=1,
            span_vocabulary="sentence", segmenter="pysbd 0.3.4"),
        study_design_tier=2, system_override="VIT", system_override_quote="Cells were cultured.",
        stance=Stance.CONTRADICTS, counter_reason="no_effect", stance_basis="no change measured",
        stance_by="rule", stance_status="check", key_text="lost weight",
        key_start=quote.index("lost weight"), key_end=quote.index("lost weight") + 11,
        table_ref={"row_label": "r", "column_header": "c", "cell_value": "1"},
        gate=["too_long"], entailment="partial", selected_for_rating=False,
        selection_rank=3, corroboration_count=2, corroborated_by_evaluation_ids=["e9"],
        scope_verdict="out_of_scope", scope_reason="other node", scope_excluded=True,
        source_licence="CC BY", source_licence_url="https://x/y",
        licence_checked_at=datetime(2026, 12, 1, 10, 30, tzinfo=timezone.utc),
        quote_sha256="a" * 64, context_sha256="b" * 64, quote_offsets="10:60",
    )
    base.update(kw)
    return GroundedStatement(**base)


def _save(store, eval_id, ker_id, stmts, **kw):
    store.save_evaluation(_record(eval_id, ker_id, statements=stmts, **kw), project_id=store.pid)


def _vote(store, eval_id, stmt_id, action, user="u"):
    store.save_validation(UserValidation(
        id=str(uuid.uuid4()), evaluation_id=eval_id, user_session=user,
        statement_id=stmt_id, action=action, rationale=None,
        timestamp=datetime.now(timezone.utc)))


def _count(store, table):
    return store.conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


# ── migration 40 ─────────────────────────────────────────────────────────────

def test_the_tables_belong_to_the_statements_file():
    for t in TABLES:
        assert cmap.TABLE_FILE[t] == cmap.STATEMENTS


def test_migration_40_creates_the_tables_in_the_statements_file(store):
    from backend.store.db import _MIGRATIONS
    mig = next(m for m in _MIGRATIONS if m.version == 40)
    assert mig.dbs == (cmap.STATEMENTS,)
    for t in TABLES:
        where = store.conn.execute(
            "SELECT database_name FROM duckdb_tables() WHERE table_name = ?", [t]).fetchall()
        assert len(where) == 1
        if cmap.split_enabled():
            assert where[0][0] == cmap.ALIAS[cmap.STATEMENTS]


def test_migration_40_is_a_single_file_migration_too(tmp_path, monkeypatch):
    import duckdb
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    path = str(tmp_path / "single.duckdb")
    CausalityStore(path).close()
    con = duckdb.connect(path)
    for t in ("statement_use", "evidence_item", "statement"):
        con.execute(f"DROP TABLE {t}")
    con.execute("DELETE FROM schema_meta WHERE version=40")
    con.close()
    s = CausalityStore(path)
    assert [_count(s, t) for t in TABLES] == [0, 0, 0]
    s.close()


def test_an_item_cannot_point_at_a_missing_statement(store):
    import duckdb
    with pytest.raises(duckdb.Error):
        store.conn.execute(
            "INSERT INTO evidence_item (id, statement_id, pmcid, quote, created_at) "
            "VALUES ('i', 'nope', 'PMC1', 'q', now())")


def test_the_data_dictionary_describes_every_new_column(store):
    from backend.store import data_dictionary as dd
    assert [m for m in dd.missing_entries(store.conn)
            if m.split(".")[0] in TABLES] == []


# ── the loader gives back what was saved ─────────────────────────────────────

def test_a_saved_statement_reloads_with_the_same_fields(store):
    s = _full("e1")
    _save(store, "e1", "100", [s])
    got = store.get_statements("e1")
    assert len(got) == 1
    # The paper has no design row, so the derived fields stay empty on both sides.
    assert got[0].model_dump(mode="json") == {
        **s.model_copy(update={"public_id": got[0].public_id}).model_dump(mode="json")}
    assert got[0].public_id and got[0].supports is False and got[0].counter is True


def test_the_use_view_keeps_the_save_order_and_the_axis(store):
    a, b, c = (_stmt("e1", key=k, pmcid=f"PMC{i}")
               for i, k in enumerate(("bp", "es", "ep"), 1))
    _save(store, "e1", "100", [c, a, b])
    assert [s.id for s in store.get_statements("e1")] == [c.id, a.id, b.id]
    assert [s.consideration_key for s in store.get_statements("e1")] == ["ep", "bp", "es"]


def test_study_design_is_derived_from_the_paper_row(store):
    s = _stmt("e1", pmcid="PMC5")
    _save(store, "e1", "100", [s])
    assert store.get_statements("e1")[0].study_type == ""
    store.save_paper({"pmcid": "PMC5", "record_type": "PRI", "system": "ANI",
                      "design": "EXA", "design_status": "auto"})
    got = store.get_statements("e1")[0]
    assert got.paper_design["system"] == "ANI" and got.study_type


def test_get_evaluation_carries_the_loaded_statements(store):
    s = _stmt("e1")
    _save(store, "e1", "100", [s])
    _vote(store, "e1", s.id, StatementStatus.ACCEPTED)
    assert store.get_evaluation("e1").statements[0].status is StatementStatus.ACCEPTED


def test_a_vote_updates_the_use(store):
    s = _stmt("e1")
    _save(store, "e1", "100", [s])
    _vote(store, "e1", s.id, StatementStatus.REJECTED)
    assert store.get_statements("e1")[0].status is StatementStatus.REJECTED
    assert [x.id for x in store.get_accepted_statements("e1")] == []


def test_the_stored_payload_holds_no_statements_and_the_loader_returns_them(store):
    s = _stmt("e1")
    _save(store, "e1", "100", [s])
    stored = json.loads(store.conn.execute(
        "SELECT CAST(payload AS VARCHAR) FROM evaluations WHERE id='e1'").fetchone()[0])
    assert stored["statements"] == []
    assert [x.id for x in store.get_evaluation("e1").statements] == [s.id]
    assert [x.id for x in store.list_evaluations_for_ker("100")[0].statements] == [s.id]
    # A later overwrite of the payload (a rating change, a stale flag) keeps it so.
    store.mark_stale("e1")
    stored = json.loads(store.conn.execute(
        "SELECT CAST(payload AS VARCHAR) FROM evaluations WHERE id='e1'").fetchone()[0])
    assert stored["statements"] == [] and stored["ratings_stale"] is True
    assert [x.id for x in store.get_evaluation("e1").statements] == [s.id]


def test_saving_again_completes_and_overwrites_nothing(store):
    s = _stmt("e1")
    rec_ = _record("e1", "100", statements=[s])
    store.save_evaluation(rec_, project_id=store.pid)
    _vote(store, "e1", s.id, StatementStatus.ACCEPTED)
    store.conn.execute("DELETE FROM statement_use WHERE id=?", [s.id])
    store.save_evaluation(rec_, project_id=store.pid)       # the resume path
    assert [_count(store, t) for t in TABLES] == [1, 1, 1]
    assert store.get_statements("e1")[0].id == s.id


# ── reuse imports, it does not copy ──────────────────────────────────────────

def _reuse(store, origin: GroundedStatement, eval_id: str, **update):
    seed = origin.model_copy(update={
        "id": str(uuid.uuid4()), "evaluation_id": eval_id, "origin": "bank",
        "status": StatementStatus.PENDING, "reused_from_evaluation_id": origin.evaluation_id,
        "reused_from_ker_id": "100", "reused_from_statement_id": origin.id,
        "bank_validation_status": "accepted", "mechanism_similarity": 0.8, **update})
    return seed


def test_reuse_adds_a_use_row_and_no_statement_and_no_item(store):
    origin = _stmt("e1", claim="ROS drives apoptosis")
    _save(store, "e1", "100", [origin])
    origin = store.get_statements("e1")[0]
    seed = _reuse(store, origin, "e2")
    _save(store, "e2", "200", [seed])
    assert [_count(store, t) for t in TABLES] == [1, 1, 2]
    got = store.get_statements("e2")[0]
    assert got.id == seed.id and got.public_id == origin.public_id
    assert got.claim == origin.claim and got.span.verbatim_quote == origin.span.verbatim_quote
    assert got.reused_from_statement_id == origin.id
    assert (got.origin, got.mechanism_similarity, got.bank_validation_status) == (
        "bank", 0.8, "accepted")
    # Both uses point at the one statement.
    assert len({r[0] for r in store.conn.execute(
        "SELECT statement_id FROM statement_use").fetchall()}) == 1


def test_votes_on_a_reused_use_reach_the_origin_statement(store):
    origin = _stmt("e1")
    _save(store, "e1", "100", [origin])
    seed = _reuse(store, store.get_statements("e1")[0], "e2")
    _save(store, "e2", "200", [seed])
    _vote(store, "e2", seed.id, StatementStatus.REJECTED)
    assert {r[0] for r in store.conn.execute(
        "SELECT statement_id FROM user_validations").fetchall()} == {seed.id, origin.id}
    assert store.get_bank_entry(origin.id)["validation_status"] == "rejected"
    assert store.get_statements("e1")[0].status is StatementStatus.REJECTED
    assert store.get_statements("e2")[0].status is StatementStatus.REJECTED


def test_the_bank_hands_out_the_use_view(store):
    origin = _stmt("e1")
    _save(store, "e1", "100", [origin])
    store.save_paper({"pmcid": "PMC1", "record_type": "PRI", "system": "HUM",
                      "design": "COH", "design_status": "confirmed"})
    cand = store.query_bank_candidates()[0]
    assert json.loads(cand["payload"])["paper_design"]["system"] == "HUM"


# ── two uses of one statement ────────────────────────────────────────────────

def test_one_statement_is_used_for_a_ker_a_ke_and_an_aop_on_different_axes(store):
    origin = _stmt("e1", key="empirical_support")
    _save(store, "e1", "100", [origin])
    first = store.get_statements("e1")[0]
    sid = store.conn.execute("SELECT statement_id FROM statement_use WHERE id=?",
                             [first.id]).fetchone()[0]
    for kind, subject, axis, stance in (("ke", "55", "key_event_essentiality", Stance.SUPPORTS),
                                        ("aop", "277", "overall", Stance.CONTEXT)):
        use = first.model_copy(update={
            "id": str(uuid.uuid4()), "consideration_key": axis, "stance": stance,
            "counter_reason": None, "evaluation_id": f"{kind}-eval", "origin": "bank"})
        sm.write_use(store.conn, use, subject_kind=kind, subject_id=subject)
    assert [_count(store, t) for t in TABLES] == [1, 1, 3]
    assert {r[0] for r in store.conn.execute(
        "SELECT statement_id FROM statement_use").fetchall()} == {sid}
    ker = store.get_subject_statements("ker", "100")
    ke = store.get_subject_statements("ke", "55")
    aop = store.get_subject_statements("aop", "277")
    assert [s.consideration_key for s in ker] == ["empirical_support"]
    assert [s.consideration_key for s in ke] == ["key_event_essentiality"]
    assert [(s.consideration_key, s.stance) for s in aop] == [("overall", Stance.CONTEXT)]
    assert aop[0].supports is False and aop[0].counter is False
    assert {s.public_id for s in ker + ke + aop} == {first.public_id}
    with pytest.raises(ValueError):
        sm.write_use(store.conn, first, subject_kind="relationship", subject_id="1")


# ── visibility ───────────────────────────────────────────────────────────────

def test_a_viewer_lists_only_the_items_they_may_see(store):
    shared = _stmt("e1", pmcid="PMC1")
    _save(store, "e1", "100", [shared])                        # AOP-Wiki relationship
    private = _stmt("e2", pmcid="PMC2")
    store.save_evaluation(_record("e2", "custom-9", statements=[private]),
                          project_id=store.pid)                 # custom relationship
    sid = lambda use: store.conn.execute(
        "SELECT statement_id FROM statement_use WHERE id=?", [use]).fetchone()[0]
    # Another project sees the AOP-Wiki item and not the custom one.
    assert [i["pmcid"] for i in store.statement_items(sid(shared.id), [store.pid2])] == ["PMC1"]
    assert store.statement_items(sid(private.id), [store.pid2]) == []
    assert store.statement_items(sid(private.id), []) == []
    # The owning project and an administrator see both.
    assert len(store.statement_items(sid(private.id), [store.pid])) == 1
    assert len(store.statement_items(sid(private.id), None)) == 1
    # Set private, the AOP-Wiki item stays in its project too.
    store.conn.execute("UPDATE evaluations SET visibility='private' WHERE id='e1'")
    assert store.statement_items(sid(shared.id), [store.pid2]) == []
    assert len(store.statement_items(sid(shared.id), [store.pid])) == 1


# ── the release reads the loader ─────────────────────────────────────────────

def test_the_release_reads_status_and_design_through_the_loader(store, tmp_path, monkeypatch):
    from backend.export.release import build_release
    monkeypatch.setenv("PONDER_ENABLE_SHARING", "1")
    s = _stmt("e1", pmcid="PMC3")
    _save(store, "e1", "100", [s])
    store.conn.execute("UPDATE evaluations SET visibility='public' WHERE id='e1'")
    store.save_paper({"pmcid": "PMC3", "record_type": "PRI", "system": "ANI",
                      "design": "EXA", "design_status": "confirmed",
                      "design_by": store.admin_id})
    _vote(store, "e1", s.id, StatementStatus.ACCEPTED)
    build_release(store, str(tmp_path / "out"))
    rows = [json.loads(line) for line in
            (tmp_path / "out" / "statements.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in rows] == [s.id]
    assert rows[0]["statement"]["status"] == "accepted"
    assert rows[0]["statement"]["paper_design"]["system"] == "ANI"
    assert rows[0]["validation"]["accepted"] == 1


# ── reconcile ────────────────────────────────────────────────────────────────

def test_a_missing_bank_row_is_reported_and_completed_by_saving_again(store):
    s = _stmt("e1")
    _save(store, "e1", "100", [s])
    assert rec.reconcile(store, min_age_s=0).consistent
    store.conn.execute("DELETE FROM statement_bank WHERE statement_id=?", [s.id])
    report = rec.reconcile(store, min_age_s=0)
    assert report.actionable == {"bank_missing": 1}
    rec.reconcile(store, min_age_s=0, mode="repair", repair={"complete_saves"})
    assert rec.reconcile(store, min_age_s=0).consistent
    assert [x.id for x in store.get_statements("e1")] == [s.id]


def test_a_bank_row_whose_use_is_missing_is_reported(store):
    s = _stmt("e1")
    _save(store, "e1", "100", [s])
    store.conn.execute("DELETE FROM statement_use WHERE id=?", [s.id])
    assert rec.reconcile(store, min_age_s=0).actionable == {"bank_without_statement": 1}


def test_a_surviving_use_is_information_and_an_orphan_copy_is_removed_on_request(store):
    origin = _stmt("e1")
    _save(store, "e1", "100", [origin])
    seed = _reuse(store, store.get_statements("e1")[0], "e2")
    _save(store, "e2", "200", [seed])
    for eid in ("e1", "e2"):
        store.conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id=?", [eid])
        store.conn.execute("DELETE FROM evaluations WHERE id=?", [eid])
    kinds = rec.reconcile(store, min_age_s=0).counts
    assert kinds["orphan_use"] == 1 and kinds["bank_survivor"] == 1
    rec.reconcile(store, min_age_s=0, mode="repair", move_orphans=True)
    assert _count(store, "statement_use") == 1      # the grounding use survives
    assert _count(store, "statement") == 1          # the evidence itself stays
    assert rec.reconcile(store, min_age_s=0).consistent


# ── the hash backfill reaches the evidence item ──────────────────────────────

def test_the_hash_backfill_reaches_the_evidence_item(store):
    from backend.store import backfill
    s = _stmt("e1")
    _save(store, "e1", "100", [s])
    assert store.get_statements("e1")[0].quote_sha256 is None
    assert backfill.backfill_quote_hashes(store.conn)["evidence_item"] == 1
    backfill.backfill_quote_hashes(store.conn, apply=True)
    assert store.get_statements("e1")[0].quote_sha256
    assert backfill.backfill_quote_hashes(store.conn, apply=True)["evidence_item"] == 0


# ── migration 44: the statement tables are the only store ────────────────────

_SLIM_BANK = {"statement_id", "evaluation_id", "ker_id", "upstream_title",
              "downstream_title", "mechanism", "validation_status", "created_at",
              "admin_override"}


def _columns(store, table):
    return {r[1] for r in store.conn.execute(f"PRAGMA table_info('{table}')").fetchall()}


def test_a_fresh_store_has_the_slim_bank_and_no_legacy_tables(store):
    assert _columns(store, "statement_bank") == _SLIM_BANK
    assert store.conn.execute(
        "SELECT count(*) FROM duckdb_tables() WHERE table_name IN "
        "('grounded_statements', 'grounded_statements_na09', 'orphan_statements')"
    ).fetchone()[0] == 0


def test_migration_44_cuts_a_store_that_still_has_the_legacy_shape(tmp_path, monkeypatch):
    import duckdb
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    path = str(tmp_path / "old.duckdb")
    CausalityStore(path).close()
    con = duckdb.connect(path)
    for col in ("claim", "consideration", "payload", "pmcid", "public_id", "pmid"):
        con.execute(f"ALTER TABLE statement_bank ADD COLUMN {col} VARCHAR")
    con.execute("CREATE TABLE grounded_statements (id VARCHAR PRIMARY KEY)")
    con.execute("CREATE TABLE orphan_statements (id VARCHAR PRIMARY KEY)")
    con.execute("INSERT INTO statement_bank (statement_id, evaluation_id, ker_id, "
                "validation_status, created_at, claim) VALUES ('s','e','1','accepted',now(),'x')")
    con.execute("DELETE FROM schema_meta WHERE version=44")
    con.close()
    s = CausalityStore(path)
    assert _columns(s, "statement_bank") == _SLIM_BANK
    assert s.get_bank_entry("s")["validation_status"] == "accepted"
    assert s.conn.execute(
        "SELECT count(*) FROM duckdb_tables() WHERE table_name IN "
        "('grounded_statements', 'orphan_statements')").fetchone()[0] == 0
    s.close()
