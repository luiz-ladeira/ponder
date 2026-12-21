"""NA-10, NA-14 and NH-09: the key-event pipeline, its exports and its snapshots.

NA-10's five clauses, one test each:

* every field has a policy entry;
* a ``human_only`` draft is rejected;
* every sentence of a grounded field carries a verified span id;
* a quote absent from the paper is rejected;
* the KER suite still passes unchanged (that one is the suite, not a test here).

NA-14: *a partial run gets 409 with a named reason.*
NH-09: *re-assessing a KER leaves the snapshot's bytes unchanged.*

Offline. The extractor is driven against a hand-built paragraph index, and the
drafting step is a dictionary. No provider key exists in this sandbox.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from backend.agent import ke_orchestrator as ko
from backend.assessment.ke_topics import (
    FIELD_POLICY,
    HumanOnlyField,
    KE_TOPIC_REGISTRY,
    FieldPolicy,
    UngroundedSentence,
    UnknownField,
    policy_for,
)
from backend.assessment.subject_extractor import SubjectExtractor
from backend.ingestion import AopWikiSnapshot, fetch_ke
from backend.models.ke import (
    Author,
    GroundedSentence,
    KeEvaluationRecord,
    write_field,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def record(snapshot):
    return ko.build_ke_record("100", snapshot=snapshot)


@dataclass
class _Para:
    pmcid: str
    paragraph_index: int
    text: str
    section_xpath: str = "/article/body/sec[1]/p[1]"


PARA = _Para("PMC1", 0,
             "Inhibition of the enzyme reduced androgen output in treated cells. "
             "The reduction persisted for 48 hours.")


def _admit(record, quote: str) -> str:
    """Put one verified statement on the record and return its id."""
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    stmt = ex.verify({"pmcid": "PMC1", "paragraph_index": 0,
                      "verbatim_quote": quote, "claim": "A claim."},
                     [PARA], evaluation_id=record.id)
    assert stmt is not None
    record.statements.append(stmt)
    return stmt.id


# ── NA-10 clause 1: every field has a policy entry ───────────────────────────

def test_every_registry_field_has_a_policy_entry():
    for key in KE_TOPIC_REGISTRY:
        assert key in FIELD_POLICY, key
        assert isinstance(FIELD_POLICY[key], FieldPolicy)


def test_a_field_with_no_entry_refuses_the_write_rather_than_defaulting(record):
    with pytest.raises(UnknownField):
        policy_for("a_field_nobody_decided_about")
    with pytest.raises(UnknownField):
        write_field(record, "a_field_nobody_decided_about", "x",
                    author_kind=Author.LLM)


def test_the_four_policies_are_all_used():
    assert {p for p in FIELD_POLICY.values()} == set(FieldPolicy)


def test_the_plan_s_named_fields_have_the_policy_the_plan_states():
    assert FIELD_POLICY["description"] is FieldPolicy.LLM_DRAFT_GROUNDED      # 2G
    assert FIELD_POLICY["how_it_is_measured"] is FieldPolicy.LLM_DRAFT_GROUNDED  # 2H
    assert FIELD_POLICY["applicability_evidence_call"] is FieldPolicy.HUMAN_ONLY  # 2I
    assert FIELD_POLICY["regulatory_significance"] is FieldPolicy.HUMAN_ONLY  # 2J
    assert FIELD_POLICY["references"] is FieldPolicy.SYSTEM                   # 2K
    assert FIELD_POLICY["method_validation_status"] is FieldPolicy.HUMAN_ONLY


# ── NA-10 clause 2: a human_only draft is rejected ───────────────────────────

@pytest.mark.parametrize("field", ["regulatory_significance",
                                   "applicability_evidence_call",
                                   "method_validation_status"])
def test_a_model_draft_of_a_human_only_field_is_rejected(record, field):
    with pytest.raises(HumanOnlyField) as exc:
        write_field(record, field, "A drafted judgement.", author_kind=Author.LLM)
    assert field in str(exc.value)
    assert field not in record.fields


def test_a_human_only_field_accepts_a_named_person(record):
    value = write_field(record, "regulatory_significance",
                        "The outcome is used in this regulatory context.",
                        author_kind=Author.USER, authored_by="L. Ladeira")
    assert value.authored_by == "L. Ladeira"
    assert "L. Ladeira" in value.label()


def test_a_human_only_field_refuses_an_anonymous_write(record):
    with pytest.raises(HumanOnlyField):
        write_field(record, "regulatory_significance", "A judgement.",
                    author_kind=Author.USER, authored_by="")


def test_a_model_may_not_rewrite_a_structured_lookup(record):
    with pytest.raises(HumanOnlyField):
        write_field(record, "title", "A title the model preferred",
                    author_kind=Author.LLM)


# ── NA-10 clause 3: every sentence carries a verified span id ────────────────

def test_a_grounded_field_needs_a_span_on_every_sentence(record):
    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    with pytest.raises(UngroundedSentence) as exc:
        ko.draft_grounded_field(record, "description", [
            {"text": "The enzyme is inhibited.", "statement_ids": [sid]},
            {"text": "This also causes something else.", "statement_ids": []},
        ])
    assert "carries no span id" in str(exc.value)
    assert "description" not in record.fields


def test_a_sentence_citing_a_statement_the_record_lacks_is_rejected(record):
    _admit(record, "Inhibition of the enzyme reduced androgen output")
    with pytest.raises(UngroundedSentence) as exc:
        ko.draft_grounded_field(record, "description", [
            {"text": "The enzyme is inhibited.", "statement_ids": ["no-such-id"]},
        ])
    assert "does not hold" in str(exc.value)


def test_a_fully_grounded_draft_is_accepted_and_keeps_its_span_ids(record):
    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    value = ko.draft_grounded_field(record, "description", [
        {"text": "Inhibition reduces androgen output.", "statement_ids": [sid]},
        {"text": "The effect persists for two days.", "statement_ids": [sid]},
    ])
    assert value.statement_ids() == [sid, sid]
    assert "description" in record.topics_completed
    assert all(s.statement_ids for s in value.sentences)


def test_a_refused_draft_leaves_the_previous_value_in_place(record):
    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    ko.draft_grounded_field(record, "description",
                            [{"text": "First draft.", "statement_ids": [sid]}])
    with pytest.raises(UngroundedSentence):
        ko.draft_grounded_field(record, "description",
                                [{"text": "Second draft.", "statement_ids": []}])
    assert record.fields["description"].text == "First draft."
    assert "description" in record.topics_failed


# ── NA-10 clause 4: a quote absent from the paper is rejected ────────────────

def test_a_quote_not_in_the_paper_is_rejected():
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    stmt = ex.verify({"pmcid": "PMC1", "paragraph_index": 0,
                      "verbatim_quote": "a sentence the paper never contained",
                      "claim": "A claim."}, [PARA])
    assert stmt is None
    assert ex.rejected[-1]["reason"] == "quote is not in the paper"


def test_a_quote_in_a_paragraph_the_index_does_not_hold_is_rejected():
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    assert ex.verify({"pmcid": "PMC1", "paragraph_index": 99,
                      "verbatim_quote": "Inhibition", "claim": "c"}, [PARA]) is None
    assert ex.rejected[-1]["reason"] == "paragraph not in the index"


def test_a_verbatim_quote_is_admitted_with_its_span():
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    stmt = ex.verify({"pmcid": "PMC1", "paragraph_index": 0,
                      "verbatim_quote": "The reduction persisted for 48 hours.",
                      "claim": "It persisted."}, [PARA])
    assert stmt is not None
    assert stmt.span.verbatim_quote in PARA.text
    assert stmt.span.char_end > stmt.span.char_start


def test_rejected_rows_are_counted_not_discarded():
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    for quote in ("not here", "also not here", "Inhibition of the enzyme"):
        ex.verify({"pmcid": "PMC1", "paragraph_index": 0,
                   "verbatim_quote": quote, "claim": "c"}, [PARA])
    assert len(ex.rejected) == 2


# ── §2K: references from admitted spans only ─────────────────────────────────

def _meta_rows():
    return [
        {"pmcid": "PMC1", "authors": ["Smith J"], "year": 2019, "title": "A paper.",
         "journal": "J Tox"},
        {"pmcid": "PMC_NEVER_ADMITTED", "authors": ["Jones K"], "year": 2020,
         "title": "Another."},
    ]


def test_references_hold_only_papers_a_sentence_cites(record):
    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    record.articles_metadata = _meta_rows()
    ko.draft_grounded_field(record, "description",
                            [{"text": "It reduced output.", "statement_ids": [sid]}])
    value = ko.assemble_references(record)
    assert value.text.startswith("1. Smith, J. (2019). A paper.")
    assert "Jones" not in value.text
    assert value.policy is FieldPolicy.SYSTEM


def test_an_admitted_statement_nothing_cites_is_not_listed_and_says_why(record):
    from backend.assessment.reference_use import partition_references
    from backend.synthesis.ke_page import render_ke_report

    _admit(record, "Inhibition of the enzyme reduced androgen output")
    record.articles_metadata = _meta_rows()
    record.paper_exclusions["PMC_NEVER_ADMITTED"] = {"reason": "no_fulltext", "detail": ""}
    assert ko.assemble_references(record).text == ""
    part = partition_references("ke", record)
    assert {u.pmcid: u.reason for u in part.unused} == {
        "PMC1": "statement_not_cited", "PMC_NEVER_ADMITTED": "no_fulltext"}
    report = render_ke_report(record)
    assert "References not used" in report
    assert "nothing in the assessment cites them" in report
    assert "no open full text is available" in report


# ── NA-14: a partial run gets 409 with a named reason ────────────────────────

def test_a_partial_record_names_what_is_missing(record):
    complete, why = record.is_complete()
    assert complete is False
    assert "how_it_is_measured" in why or "description" in why


def test_a_completed_record_is_exportable(record):
    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    for field in ("description", "how_it_is_measured"):
        ko.draft_grounded_field(record, field,
                                [{"text": "A grounded sentence.", "statement_ids": [sid]}])
    complete, why = record.is_complete()
    assert complete is True, why


def test_the_export_routes_refuse_a_partial_run_with_409(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    from backend.store.ke_db import KeStore

    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
        rec = ko.build_ke_record("100", snapshot=snap)
        KeStore(store).save(rec)

        from backend.api.ke_routes import make_ke_router
        app = FastAPI()
        app.include_router(make_ke_router(lambda: store))
        client = TestClient(app)

        for url in (f"/ke-eval/{rec.id}/report?format=md",
                    f"/ke-eval/{rec.id}/export.zip",
                    f"/ke-eval/{rec.id}/report.pdf"):
            resp = client.get(url)
            assert resp.status_code == 409, url
            detail = resp.json()["detail"]
            assert "partial run" in detail
            assert "never completed" in detail or "failed" in detail

        sid = _admit(rec, "Inhibition of the enzyme reduced androgen output")
        for field in ("description", "how_it_is_measured"):
            ko.draft_grounded_field(rec, field,
                                    [{"text": "A grounded sentence.",
                                      "statement_ids": [sid]}])
        KeStore(store).save(rec)
        assert client.get(f"/ke-eval/{rec.id}/report?format=md").status_code == 200
        zip_resp = client.get(f"/ke-eval/{rec.id}/export.zip")
        assert zip_resp.status_code == 200
        assert len(zip_resp.content) > 500
    finally:
        store.close()


def test_the_ke_workspace_zip_holds_report_log_and_readme(record):
    import io
    import zipfile

    from backend.synthesis.workspace_export import workspace_zip

    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    ko.draft_grounded_field(record, "description",
                            [{"text": "A grounded sentence.", "statement_ids": [sid]}])
    names = set(zipfile.ZipFile(io.BytesIO(workspace_zip("ke", record))).namelist())
    assert {"report.txt", "log.txt", "README.txt"} <= names
    assert names <= {"report.txt", "report.pdf", "log.txt", "README.txt"}


# ── NH-09: an immutable snapshot ─────────────────────────────────────────────

def test_re_assessing_leaves_the_snapshot_bytes_unchanged(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    from backend.store.ponder_snapshots import (
        NOT_AN_AOP_KB_SNAPSHOT, RUBRIC_EDITION, SnapshotStore,
    )

    store = CausalityStore(str(tmp_path / "s.duckdb"))
    try:
        snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
        rec = ko.build_ke_record("100", snapshot=snap)
        snapshots = SnapshotStore(store)
        digest = snapshots.take(rec, kind="ke", documents={"report.md": "before"})
        before = snapshots.bytes_of(digest)

        # Re-assess: a new version, new text, new timestamps.
        sid = _admit(rec, "Inhibition of the enzyme reduced androgen output")
        ko.draft_grounded_field(rec, "description",
                                [{"text": "A later draft.", "statement_ids": [sid]}])
        rec.version = 2
        second = snapshots.take(rec, kind="ke", documents={"report.md": "after"})

        assert second != digest, "a re-assessment must produce a NEW snapshot"
        assert snapshots.bytes_of(digest) == before
        assert len(snapshots.list_for("ke", rec.ke_id)) == 2
    finally:
        store.close()


def test_taking_the_same_snapshot_twice_stores_one_row(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    from backend.store.ponder_snapshots import SnapshotStore

    store = CausalityStore(str(tmp_path / "s.duckdb"))
    try:
        snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
        rec = ko.build_ke_record("100", snapshot=snap)
        snapshots = SnapshotStore(store)
        first = snapshots.take(rec, kind="ke", documents={"a": "b"})
        again = snapshots.take(rec, kind="ke", documents={"a": "b"})
        assert first == again
        assert len(snapshots.list_for("ke", rec.ke_id)) == 1
    finally:
        store.close()


def test_a_snapshot_says_it_is_not_an_aop_kb_snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    from backend.store.ponder_snapshots import (
        NOT_AN_AOP_KB_SNAPSHOT, RUBRIC_EDITION, SnapshotStore,
    )

    store = CausalityStore(str(tmp_path / "s.duckdb"))
    try:
        snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
        rec = ko.build_ke_record("100", snapshot=snap)
        snapshots = SnapshotStore(store)
        digest = snapshots.take(rec, kind="ke")
        payload = snapshots.get(digest)
        assert payload["label"] == NOT_AN_AOP_KB_SNAPSHOT
        assert "NOT an AOP-KB snapshot" in payload["label"]
        assert payload["rubric_edition"] == RUBRIC_EDITION
        assert payload["pinned_versions"] == {rec.ke_id: rec.version}
        assert payload["aopwiki_release"]
    finally:
        store.close()


def test_ke_eval_detail_carries_the_structure(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    from backend.store.ke_db import KeStore

    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
        rec = ko.build_ke_record("100", snapshot=snap)
        rec.structure.components = [{"process": "inhibition", "object": "CYP17", "action": "decreased"}]
        rec.structure.stressors = [{"name": "ketoconazole"}]
        KeStore(store).save(rec)
        monkeypatch.setattr("backend.synthesis.ke_block._aops_containing", lambda s: [
            {"aop_id": "7", "title": "T", "url": "u", "role": "MIE", "status": "Under Development"}])

        from backend.api.ke_routes import make_ke_router
        app = FastAPI()
        app.include_router(make_ke_router(lambda: store))
        body = TestClient(app).get(f"/ke-eval/{rec.id}").json()
        s = body["structure"]
        assert s["components"] == [{"process": "inhibition", "object": "CYP17", "action": "decreased"}]
        assert s["stressors"] == ["ketoconazole"]
        assert s["aops"] == [{"aop_id": "7", "title": "T", "role": "MIE", "status": "Under Development"}]
        assert set(s) == {"components", "stressors", "organ_term", "cell_term", "aops"}
    finally:
        store.close()
