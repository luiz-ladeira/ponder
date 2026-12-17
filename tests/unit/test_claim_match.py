"""P7: one claim, many papers.

No model and no embedding download: the embedder and the judge are stubs. Every
store case runs in the split layout and in the single file.
"""
from __future__ import annotations

import json
import re

import numpy as np
import pytest

from backend.assessment import claim_match as cm
from backend.models import Stance
from backend.store import catalogue_map as cmap
from backend.store import claim_links as cl
from backend.store import reconcile as rec
from backend.store import statement_model as sm
from backend.store.db import CausalityStore
from tests.unit.test_statement_bank import _record, _stmt

TABLES = ("claim_links", "claim_judgement", "statement_embedding")

#: claim text -> direction. The cosine of two claims is the dot product.
_DIRECTIONS = {
    "A": (1.0, 0.0, 0.0),
    "A2": (0.9, 0.4359, 0.0),     # 0.90 from A
    "A3": (0.8, 0.6, 0.0),        # 0.80 from A
    "A4": (0.7, 0.714, 0.0),      # 0.70 from A
    "A5": (0.66, 0.751, 0.0),     # 0.66 from A
    "A6": (0.63, 0.777, 0.0),     # 0.63 from A
    "A7": (0.61, 0.792, 0.0),     # 0.61 from A
    "FAR": (0.0, 0.0, 1.0),
}


def stub_embed(texts):
    out = np.array([_DIRECTIONS[t] for t in texts], dtype=np.float32)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


class Judge:
    """A judge stub: answers every candidate with one verdict and records its prompts."""

    def __init__(self, verdict="SAME", conditions=True, confidence="high"):
        self.verdict, self.conditions, self.confidence = verdict, conditions, confidence
        self.prompts: list[str] = []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        refs = [int(m) for m in re.findall(r"^\[(\d+)\] CLAIM", prompt, re.M)]
        return {"pairs": [{"ref": r, "verdict": self.verdict,
                           "conditions_match": self.conditions,
                           "confidence": self.confidence} for r in refs]}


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


def _save(store, eval_id, ker_id, stmts, project=None):
    store.save_evaluation(_record(eval_id, ker_id, statements=stmts),
                          project_id=project or store.pid)


def _match(store, eval_id, judge):
    return cm.match_evaluation(store, eval_id, judge=judge, judge_model="stub-judge",
                               embed=stub_embed, embed_model="stub")


def _count(store, table):
    return store.conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def _links(store):
    return store.conn.execute(
        "SELECT kind, method, decided_by IS NOT NULL, decided_at IS NOT NULL, "
        "undone_at IS NOT NULL FROM claim_links ORDER BY created_at, id").fetchall()


def _two(store, claim2="A2", judge=None, ker2="102"):
    """Two assessments of two papers: the second claim is near the first."""
    _save(store, "e1", "101", [_stmt("e1", pmcid="PMC1", claim="A")])
    _match(store, "e1", Judge("DIFFERENT"))
    _save(store, "e2", ker2, [_stmt("e2", pmcid="PMC2", claim=claim2)])
    return _match(store, "e2", judge or Judge("SAME"))


# ── migration 41 and its wiring ──────────────────────────────────────────────

def test_the_tables_belong_to_the_statements_file():
    for t in TABLES:
        assert cmap.TABLE_FILE[t] == cmap.STATEMENTS


def test_migration_41_creates_the_tables_in_the_statements_file(store):
    from backend.store.db import _MIGRATIONS
    mig = next(m for m in _MIGRATIONS if m.version == 41)
    assert mig.dbs == (cmap.STATEMENTS,)
    for t in TABLES:
        where = store.conn.execute(
            "SELECT database_name FROM duckdb_tables() WHERE table_name = ?", [t]).fetchall()
        assert len(where) == 1
        if cmap.split_enabled():
            assert where[0][0] == cmap.ALIAS[cmap.STATEMENTS]
    cols = [r[1] for r in store.conn.execute("PRAGMA table_info('claim_links')").fetchall()]
    assert cols == ["id", "item_id", "statement_id", "from_statement_id", "kind", "method",
                    "score", "confidence", "judge_model", "prompt_hash", "decided_by",
                    "decided_at", "undone_at", "created_at"]
    assert "merged_into" in [r[1] for r in store.conn.execute(
        "PRAGMA table_info('statement')").fetchall()]


def test_migration_41_is_a_single_file_migration_too(tmp_path, monkeypatch):
    import duckdb
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    path = str(tmp_path / "single.duckdb")
    CausalityStore(path).close()
    con = duckdb.connect(path)
    for t in TABLES:
        con.execute(f"DROP TABLE {t}")
    con.execute("DELETE FROM schema_meta WHERE version=41")
    con.close()
    s = CausalityStore(path)
    assert [_count(s, t) for t in TABLES] == [0, 0, 0]
    assert _count(s, "statement") == 0
    s.close()


def test_the_data_dictionary_describes_every_new_column(store):
    from backend.store import data_dictionary as dd
    mine = (*TABLES, "statement")
    assert [m for m in dd.missing_entries(store.conn) if m.split(".")[0] in mine] == []


def test_decided_by_is_checked_as_a_user_column_by_reconcile(store):
    assert "decided_by" in rec._USER_COLUMNS
    _two(store)
    link = store.conn.execute("SELECT id FROM claim_links").fetchone()[0]
    cl.confirm(store.conn, link, "11111111-1111-1111-1111-111111111111")
    kinds = rec.reconcile(store, min_age_s=0).counts
    assert kinds.get("unknown_user_id") == 1


def test_the_split_copies_the_new_tables(tmp_path, monkeypatch):
    from tests.unit import _split_fixture as fx
    assert set(TABLES) <= set(fx.TABLE_PROBE)


# ── (a) the same passage ─────────────────────────────────────────────────────

def test_the_same_passage_of_the_same_paper_merges_into_the_existing_item(store):
    _save(store, "e1", "101", [_stmt("e1", pmcid="PMC1", claim="A")])
    _save(store, "e2", "102", [_stmt("e2", pmcid="PMC1", claim="A2")])
    judge = Judge()
    counts = _match(store, "e2", judge)
    assert counts["exact_span"] == 1 and judge.prompts == []
    assert _count(store, "evidence_item") == 1
    assert store.conn.execute("SELECT extraction_runs FROM evidence_item").fetchone()[0] == 2
    first, second = store.get_statements("e1")[0], store.get_statements("e2")[0]
    assert first.public_id == second.public_id and second.claim == "A"
    assert _links(store) == [("exact_span", "exact_span", False, True, False)]
    # the retired statement's code still resolves, and both assessments list it
    where = store.kers_for_public_ids([first.public_id])[first.public_id]
    assert {w["ker_id"] for w in where} == {"101", "102"}


def test_a_different_stance_is_not_the_same_passage(store):
    _save(store, "e1", "101", [_stmt("e1", pmcid="PMC1", claim="A")])
    _save(store, "e2", "102", [_stmt("e2", pmcid="PMC1", claim="A2", supports=False)])
    assert _match(store, "e2", Judge("DIFFERENT"))["exact_span"] == 0
    assert _count(store, "evidence_item") == 2


def test_a_reused_statement_is_not_matched(store):
    origin = _stmt("e1", pmcid="PMC1", claim="A")
    _save(store, "e1", "101", [origin])
    seed = store.get_statements("e1")[0].model_copy(update={
        "id": "reused-1", "evaluation_id": "e2", "origin": "bank"})
    _save(store, "e2", "102", [seed])
    assert _match(store, "e2", Judge())["statements"] == 0


# ── (b) the nearest claims, by exact cosine ──────────────────────────────────

def test_the_top_five_above_the_threshold_go_to_the_judge(store):
    claims = ["A2", "A3", "A4", "A5", "A6", "A7", "FAR"]
    _save(store, "e0", "100", [_stmt("e0", pmcid=f"PMC{i}", claim=c)
                               for i, c in enumerate(claims, 10)])
    _save(store, "e1", "101", [_stmt("e1", pmcid="PMC1", claim="A")])
    judge = Judge("DIFFERENT")
    counts = _match(store, "e1", judge)
    assert counts["judged"] == 1 and len(judge.prompts) == 1
    sent = re.findall(r"^\[\d+\] CLAIM: (\w+)", judge.prompts[0], re.M)
    assert sent == ["A2", "A3", "A4", "A5", "A6"]          # A7 is sixth, FAR is below 0.60
    assert cm.CLAIM_MATCH_COSINE == 0.60 and cm.CLAIM_MATCH_TOP_K == 5
    assert _count(store, "statement_embedding") == 8       # the vectors are stored


def test_nothing_near_means_no_judge_call(store):
    _save(store, "e0", "100", [_stmt("e0", pmcid="PMC9", claim="FAR")])
    _save(store, "e1", "101", [_stmt("e1", pmcid="PMC1", claim="A")])
    judge = Judge()
    assert _match(store, "e1", judge)["judged"] == 0 and judge.prompts == []


def test_the_prompt_carries_both_quotes_and_is_registered(store):
    _two(store)
    from backend.assessment import prompt_registry as reg
    assert reg.get_spec("claim_match") is not None
    text, _note = reg.prompt_text("claim_match")
    assert "SAME" in text and "conditions_match" in text
    assert len(cm.prompt_hash()) == 64


# ── (c) the judge, one verdict at a time ─────────────────────────────────────

def test_a_same_verdict_waits_in_the_review_queue(store):
    counts = _two(store)
    assert counts["queued"] == 1 and counts["auto_merged"] == 0
    assert _links(store) == [("same", "llm_judge", False, False, False)]
    assert store.get_statements("e2")[0].paper_pmcids == ["PMC2"]     # nothing joined yet
    assert [q["target"]["papers"][0]["pmcid"] for q in cl.queue(store.conn, None)] == ["PMC1"]


@pytest.mark.parametrize("verdict, kind", [("NARROWER", "narrower"), ("BROADER", "broader"),
                                           ("CONFLICT", "conflict")])
def test_related_verdicts_are_links_and_never_counted(store, verdict, kind):
    _two(store, judge=Judge(verdict))
    assert _links(store) == [(kind, "llm_judge", False, True, False)]
    assert cl.queue(store.conn, None) == []
    assert store.get_statements("e2")[0].paper_pmcids == ["PMC2"]
    new = store.get_statements("e2")[0]
    sid = store.conn.execute("SELECT statement_id FROM statement_use WHERE id=?",
                             [new.id]).fetchone()[0]
    other = cl.related(store.conn, [sid], None)[sid]
    flip = {"narrower": "narrower", "broader": "broader", "conflict": "conflict"}[kind]
    assert other[0]["kind"] == flip
    assert other[0]["public_id"] == store.get_statements("e1")[0].public_id


def test_a_conflicting_finding_stays_a_separate_statement(store):
    _two(store, judge=Judge("CONFLICT"))
    assert _count(store, "statement") == 2
    assert store.get_statements("e1")[0].public_id != store.get_statements("e2")[0].public_id
    old_sid = store.conn.execute("SELECT statement_id FROM statement_use WHERE evaluation_id='e1'"
                                 ).fetchone()[0]
    assert cl.related(store.conn, [old_sid], None)[old_sid][0]["kind"] == "conflict"


def test_different_and_unmatched_conditions_leave_no_link(store):
    _two(store, judge=Judge("DIFFERENT"))
    assert _links(store) == []
    assert _count(store, "claim_judgement") == 1


def test_same_with_unmatched_conditions_is_not_same(store):
    _two(store, judge=Judge("SAME", conditions=False))
    assert _links(store) == []


def test_a_cached_judgement_is_not_asked_for_twice(store):
    _two(store)
    store.conn.execute("DELETE FROM claim_links")
    judge = Judge("SAME")
    counts = _match(store, "e2", judge)
    assert judge.prompts == [] and counts["judged"] == 0 and counts["queued"] == 1


def test_a_failed_judge_call_leaves_the_statement_standalone(store):
    def broken(prompt):
        raise RuntimeError("provider down")
    counts = _two(store, judge=broken)
    assert counts["failed"] == 1 and _links(store) == []


def test_matching_can_be_switched_off(store, monkeypatch):
    monkeypatch.setattr(cm, "CLAIM_MATCHING_ENABLED", False)
    judge = Judge()
    assert _two(store, judge=judge)["statements"] == 0
    assert judge.prompts == [] and _count(store, "statement_embedding") == 0


# ── (d) queue, confirm, undo, freeze ─────────────────────────────────────────

def test_confirming_adds_the_item_to_the_existing_statement(store):
    _two(store)
    link = cl.queue(store.conn, None)[0]["id"]
    done = cl.confirm(store.conn, link, store.admin_id)
    assert done["decided_by"] == store.admin_id and done["decided_at"] and not done["undone_at"]
    first, second = store.get_statements("e1")[0], store.get_statements("e2")[0]
    assert first.public_id == second.public_id
    assert first.paper_pmcids == second.paper_pmcids == ["PMC1", "PMC2"]
    assert second.claim == "A" and second.span.pmcid == "PMC2"      # its own quote still shows
    assert cl.queue(store.conn, None) == []
    # the standalone statement is retired, not deleted
    assert store.conn.execute("SELECT count(*) FROM statement WHERE merged_into IS NOT NULL"
                              ).fetchone()[0] == 1


def test_undo_moves_the_item_back(store):
    _two(store)
    link = cl.queue(store.conn, None)[0]["id"]
    cl.confirm(store.conn, link, store.admin_id)
    cl.undo(store.conn, link, store.admin_id)
    first, second = store.get_statements("e1")[0], store.get_statements("e2")[0]
    assert first.paper_pmcids == ["PMC1"] and second.paper_pmcids == ["PMC2"]
    assert first.public_id != second.public_id and second.claim == "A2"
    assert _links(store) == [("same", "human", True, True, True)]
    with pytest.raises(ValueError):
        cl.undo(store.conn, link, store.admin_id)


def test_a_rejected_pair_is_frozen_against_later_batches(store):
    _two(store)
    link = cl.queue(store.conn, None)[0]["id"]
    cl.reject(store.conn, link, store.admin_id)
    assert cl.queue(store.conn, None) == []
    judge = Judge("SAME")
    _match(store, "e2", judge)
    assert judge.prompts == [] and len(_links(store)) == 1
    item = store.conn.execute("SELECT item_id, statement_id FROM claim_links").fetchone()
    assert cl.frozen(store.conn, *item)
    assert store.get_statements("e2")[0].paper_pmcids == ["PMC2"]


def test_a_human_decision_keeps_a_pair_out_of_a_new_batch(store):
    _two(store)
    link = cl.queue(store.conn, None)[0]["id"]
    cl.confirm(store.conn, link, store.admin_id)
    cl.undo(store.conn, link, store.admin_id)
    item, target = store.conn.execute("SELECT item_id, statement_id FROM claim_links").fetchone()
    assert cl.frozen(store.conn, item, target)
    judge = Judge("SAME")
    _match(store, "e2", judge)
    assert judge.prompts == [] and len(_links(store)) == 1


def test_auto_merge_is_off_by_default_and_one_constant_turns_it_on(store, monkeypatch):
    assert cm.AUTO_MERGE_SAME is False
    monkeypatch.setattr(cm, "AUTO_MERGE_SAME", True)
    counts = _two(store)
    assert counts["auto_merged"] == 1 and counts["queued"] == 0
    assert _links(store) == [("same", "llm_judge", False, True, False)]
    assert store.get_statements("e2")[0].paper_pmcids == ["PMC1", "PMC2"]
    link = store.conn.execute("SELECT id FROM claim_links").fetchone()[0]
    cl.undo(store.conn, link, store.admin_id)
    assert store.get_statements("e2")[0].paper_pmcids == ["PMC2"]


def test_a_pair_that_moved_cannot_be_confirmed(store):
    _two(store)
    link = cl.queue(store.conn, None)[0]["id"]
    store.conn.execute("UPDATE evidence_item SET statement_id = "
                       "(SELECT statement_id FROM claim_links WHERE id = ?) "
                       "WHERE id = (SELECT item_id FROM claim_links WHERE id = ?)", [link, link])
    with pytest.raises(ValueError):
        cl.confirm(store.conn, link, store.admin_id)


# ── visibility ───────────────────────────────────────────────────────────────

def test_a_private_claim_is_not_a_candidate_for_another_project(store):
    _save(store, "e1", "custom-1", [_stmt("e1", pmcid="PMC1", claim="A")], project=store.pid2)
    _save(store, "e2", "102", [_stmt("e2", pmcid="PMC2", claim="A2")], project=store.pid)
    judge = Judge("SAME")
    assert _match(store, "e2", judge)["judged"] == 0 and judge.prompts == []


def test_a_shareable_claim_is_a_candidate_for_another_project(store):
    _save(store, "e1", "101", [_stmt("e1", pmcid="PMC1", claim="A")], project=store.pid2)
    _save(store, "e2", "102", [_stmt("e2", pmcid="PMC2", claim="A2")], project=store.pid)
    assert _match(store, "e2", Judge("SAME"))["queued"] == 1


def test_the_queue_and_the_paper_count_show_a_viewer_only_what_they_may_see(store):
    _save(store, "e1", "101", [_stmt("e1", pmcid="PMC1", claim="A")], project=store.pid2)
    _save(store, "e2", "102", [_stmt("e2", pmcid="PMC2", claim="A2")], project=store.pid)
    _match(store, "e2", Judge("SAME"))
    link = store.conn.execute("SELECT id FROM claim_links").fetchone()[0]
    cl.confirm(store.conn, link, store.admin_id)
    # make the first assessment private to its own project
    store.conn.execute("UPDATE evaluations SET visibility='private' WHERE id='e1'")
    seen_by_p = store.get_statements("e2")[0]
    assert seen_by_p.paper_pmcids == ["PMC2"]                  # PMC1 is Q's alone
    seen_by_q = store.get_statements("e1")[0]
    assert seen_by_q.paper_pmcids == ["PMC1", "PMC2"]          # PMC2 is a shareable relationship's
    card = cl.card_evidence(store.conn, "e2", [store.pid])
    (entry,) = card.values()
    assert [p["pmcid"] for p in entry["papers"]] == ["PMC2"]


# ── counting and the budget, by papers ───────────────────────────────────────

def test_papers_are_distinct_pmcids_over_the_visible_items(store):
    _two(store)
    link = cl.queue(store.conn, None)[0]["id"]
    cl.confirm(store.conn, link, store.admin_id)
    sid = store.conn.execute("SELECT statement_id FROM statement_use WHERE id = "
                             "(SELECT id FROM statement_use WHERE evaluation_id='e1')"
                             ).fetchone()[0]
    store.conn.execute(
        "INSERT INTO evidence_item (id, statement_id, origin_evaluation_id, pmcid, quote, "
        "created_at) VALUES ('i-extra', ?, 'e1', 'PMC2', 'a second quote', now())", [sid])
    assert sm.papers_of_statements(store.conn, [sid], None)[sid] == ["PMC1", "PMC2"]
    assert store.get_statements("e1")[0].paper_pmcids == ["PMC1", "PMC2"]


def test_n_sources_counts_distinct_papers_across_the_supporting_uses(store):
    from backend.assessment.verdict_engine import build_evidence_context
    a = _stmt("e1", pmcid="PMC1", claim="A")
    b = _stmt("e1", pmcid="PMC1", claim="A2")           # a second statement, the same paper
    c = _stmt("e1", pmcid="PMC3", claim="A3")
    a.paper_pmcids = ["PMC1", "PMC2", "PMC5"]           # one claim, three papers
    record = _record("e1", "101", statements=[a, b, c])
    ctx = build_evidence_context(record)["considerations"]["biological_plausibility"]
    assert ctx["n_sources"] == 4                         # PMC1, PMC2, PMC5, PMC3


def test_the_selection_budget_counts_papers_not_statements():
    from backend.assessment.statement_selection import select_for_rating

    class Rec:
        pmcids_retrieved = ["PMC1", "PMC2", "PMC3"]
        prisma_counts: dict = {}

    wide = _stmt("e1", pmcid="PMC1", claim="A")
    wide.paper_pmcids = ["PMC1", "PMC2", "PMC9"]
    one = _stmt("e1", pmcid="PMC2", claim="A2")
    two = _stmt("e1", pmcid="PMC3", claim="A3")
    rec_ = Rec()
    rec_.statements = [wide, one, two]
    select_for_rating(rec_, cap=3)
    assert [s.selected_for_rating for s in (wide, one, two)] == [True, False, False]
    select_for_rating(rec_, cap=4)
    assert [s.selected_for_rating for s in (wide, one, two)] == [True, True, False]
    select_for_rating(rec_, cap=0)
    assert all(s.selected_for_rating for s in (wide, one, two))


# ── the evaluation script ────────────────────────────────────────────────────

def test_the_eval_script_reports_precision_and_recall_without_a_model(store, tmp_path):
    import importlib.util
    import pathlib
    spec = importlib.util.spec_from_file_location(
        "claim_match_eval", pathlib.Path(__file__).resolve().parents[2] / "scripts" / "claim_match_eval.py")
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    for item, stmt, verdict, cond, conf in (
            ("i1", "s1", "SAME", True, "high"),       # right
            ("i2", "s2", "SAME", True, "high"),       # wrong: the person said DIFFERENT
            ("i3", "s3", "SAME", True, "medium"),     # right, below the bar
            ("i4", "s4", "NARROWER", True, "high")):  # a miss for SAME
        cl.save_judgement(store.conn, item, stmt, "h", verdict=verdict, conditions_match=cond,
                          confidence=conf, judge_model="j", cosine=0.8)
    gold = tmp_path / "gold.tsv"
    gold.write_text("item_id\tstatement_id\tlabel\n"
                    "i1\ts1\tSAME\ni2\ts2\tDIFFERENT\ni3\ts3\tSAME\ni4\ts4\tSAME\ni5\ts5\tSAME\n",
                    encoding="utf-8")
    result = ev.evaluate(ev.read_gold(str(gold)), ev.read_judgements(store.conn))
    assert result["unjudged"] == 1 and result["gold_same"] == 4
    assert (result["high_tp"], result["high_fp"], result["high_fn"]) == (1, 1, 2)
    assert result["high_precision"] == 0.5 and result["high_recall"] == pytest.approx(1 / 3)
    assert result["any_precision"] == pytest.approx(2 / 3)
    assert "precision 50.0%" in ev.report(result)


# ── routes ───────────────────────────────────────────────────────────────────

from tests.unit.test_evidence_bank_sharing import world  # noqa: E402,F401  (fixture)


def _routes_setup(world, *, judge_verdict="SAME"):
    store = world["app"]._store
    pid, other = world["pid"], world["other"]
    store.save_evaluation(_record("r1", "101", statements=[_stmt("r1", pmcid="PMC1", claim="A")]),
                          project_id=pid)
    store.save_evaluation(_record("r2", "102", statements=[_stmt("r2", pmcid="PMC2", claim="A2")]),
                          project_id=pid)
    cm.match_evaluation(store, "r1", judge=Judge("DIFFERENT"), embed=stub_embed, embed_model="stub")
    cm.match_evaluation(store, "r2", judge=Judge(judge_verdict), embed=stub_embed, embed_model="stub")
    return store, store.conn.execute("SELECT id FROM claim_links").fetchone()[0]


def test_every_new_route_is_in_the_policy_table(world):
    from backend.api.policy import policy_for
    assert policy_for("GET", "/claim-links/queue") == "approved"
    for verb in ("confirm", "reject", "undo"):
        assert policy_for("POST", f"/claim-links/{{link_id}}/{verb}") == "validate"


def test_a_member_lists_confirms_and_undoes_and_every_step_is_audited(world):
    c, owner = world["c"], world["owner"]
    store, link = _routes_setup(world)
    queue = c.get("/claim-links/queue", headers=owner).json()["queue"]
    assert [q["id"] for q in queue] == [link]
    assert queue[0]["new"]["pmcid"] == "PMC2" and queue[0]["target"]["papers"][0]["pmcid"] == "PMC1"
    r = c.post(f"/claim-links/{link}/confirm", headers=owner)
    assert r.status_code == 200, r.text
    assert c.get("/claim-links/queue", headers=owner).json()["queue"] == []
    again = c.post(f"/claim-links/{link}/confirm", headers=owner)
    assert again.status_code == 409
    shown = c.get("/evaluation/r2/statements", headers=owner).json()[0]
    assert shown["n_papers"] == 2 and [p["pmcid"] for p in shown["papers"]] == ["PMC1", "PMC2"]
    assert c.post(f"/claim-links/{link}/undo", headers=owner).status_code == 200
    shown = c.get("/evaluation/r2/statements", headers=owner).json()[0]
    assert shown["n_papers"] == 1
    actions = [r[0] for r in store.conn.execute(
        "SELECT action FROM admin_audit WHERE action LIKE 'claim_link.%' ORDER BY rowid").fetchall()]
    assert actions == ["claim_link.confirm", "claim_link.undo"]


def test_a_reject_route_closes_the_pair(world):
    c, owner = world["c"], world["owner"]
    _store, link = _routes_setup(world)
    assert c.post(f"/claim-links/{link}/reject", headers=owner).status_code == 200
    assert c.get("/claim-links/queue", headers=owner).json()["queue"] == []
    assert c.post(f"/claim-links/{link}/undo", headers=owner).status_code == 409


def test_an_outsider_neither_sees_nor_decides_the_queue(world):
    c = world["c"]
    _store, link = _routes_setup(world)
    out = world["outsider"]
    assert c.get("/claim-links/queue", headers=out).json()["queue"] == []
    assert c.post(f"/claim-links/{link}/confirm", headers=out).status_code == 404
    assert c.post(f"/claim-links/{link}/confirm").status_code in (401, 403)


def test_a_review_is_marked_secondary_on_the_card(world):
    c, owner = world["c"], world["owner"]
    store, link = _routes_setup(world)
    store.save_paper({"pmcid": "PMC1", "record_type": "SYS", "system": None, "design": None,
                      "design_status": "auto"})
    c.post(f"/claim-links/{link}/confirm", headers=owner)
    papers = c.get("/evaluation/r2/statements", headers=owner).json()[0]["papers"]
    assert {p["pmcid"]: p["secondary"] for p in papers} == {"PMC1": True, "PMC2": False}
    assert papers[0]["url"]


def test_related_statements_show_on_the_card_and_do_not_count(world):
    c, owner = world["c"], world["owner"]
    _routes_setup(world, judge_verdict="CONFLICT")
    shown = c.get("/evaluation/r2/statements", headers=owner).json()[0]
    assert shown["n_papers"] == 1
    assert [r["kind"] for r in shown["related"]] == ["conflict"]
