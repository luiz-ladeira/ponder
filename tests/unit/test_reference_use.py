"""Reference use: which papers an assessment lists, and why the rest are not listed."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from backend.assessment.reference_use import (
    REASON_LABELS, note_exclusion, note_quote_failures, partition_references,
    unused_lines,
)
from backend.models.evaluation import (
    GroundedStatement, PassageSpan, StatementStatus, TopicResult, UnreadPaper,
)
from backend.models.ke import GroundedSentence, KeEvaluationRecord, KeFieldValue
from backend.models.ke import FieldPolicy
from tests.unit.test_aop_assessment_view import _child
from tests.unit.test_workspace_exports import _ke_record


def _stmt(sid, pmcid, *, status=StatementStatus.ACCEPTED, scope=False, selected=True,
          origin=None):
    span = PassageSpan(pmcid=pmcid, section_xpath="b", paragraph_index=0,
                       char_start=0, char_end=5, verbatim_quote="xxxxx")
    s = GroundedStatement(
        id=sid, evaluation_id="e1", consideration_key="empirical_support",
        claim="c", span=span, study_design_tier=2, supports=True, status=status,
        scope_excluded=scope, selected_for_rating=selected)
    if origin:
        s.origin = origin
    return s


def _ker(statements=(), cited=(), **kw):
    rec = _child("e1", "1", None, None)
    rec.articles_metadata = [{"pmcid": p, "title": f"T {p}"} for p in kw.pop("meta", [])]
    rec.statements = list(statements)
    rec.topic_results = {"x": TopicResult(
        topic_key="x", kind="prose", supporting_statement_ids=list(cited))}
    for k, v in kw.items():
        setattr(rec, k, v)
    return rec


def _reasons(rec, kind="ker"):
    return {u.pmcid: u.reason for u in partition_references(kind, rec).unused}


def _used(rec, kind="ker"):
    return {u.pmcid: u for u in partition_references(kind, rec).used}


# ── one case per reason ──────────────────────────────────────────────────────

@pytest.mark.parametrize("kind", ["not_open_licence", "licence_unknown", "no_fulltext",
                                  "unrenderable", "upstream_error", "not_requested",
                                  "extraction_failed"])
def test_unread_kind_is_the_reason(kind):
    rec = _ker(meta=["PMC1"], unread_papers=[UnreadPaper(pmcid="PMC1", kind=kind)])
    assert _reasons(rec) == {"PMC1": kind}


def test_failure_kinds_outside_the_vocabulary_are_mapped():
    rec = _ker(unread_papers=[UnreadPaper(pmcid="PMC1", kind="rate_limited"),
                              UnreadPaper(pmcid="PMC2", kind="truncated")])
    assert _reasons(rec) == {"PMC1": "upstream_error", "PMC2": "extraction_failed"}


def test_review_excluded_and_quotes_not_verified_come_from_the_record():
    rec = _ker(meta=["PMC1"])
    note_exclusion(rec, "PMC1", "review_excluded", "a review")
    note_quote_failures(rec, {"PMC2": 3})
    assert _reasons(rec) == {"PMC1": "review_excluded", "PMC2": "quotes_not_verified"}


def test_retrieved_with_no_statement_is_no_statement_extracted():
    rec = _ker(meta=["PMC1"], pmcids_retrieved=["PMC1"])
    assert _reasons(rec) == {"PMC1": "no_statement_extracted"}


def test_held_but_never_read_is_metadata_only():
    assert _reasons(_ker(meta=["PMC1"])) == {"PMC1": "metadata_only"}


def test_rejected_only_paper_is_unused():
    rec = _ker([_stmt("s1", "PMC1", status=StatementStatus.REJECTED)], cited=["s1"])
    assert _reasons(rec) == {"PMC1": "statements_rejected_by_reviewer"}
    assert _used(rec) == {}


def test_scope_excluded():
    rec = _ker([_stmt("s1", "PMC1", scope=True)], cited=["s1"])
    assert _reasons(rec) == {"PMC1": "statements_scope_excluded"}


def test_not_selected():
    rec = _ker([_stmt("s1", "PMC1", selected=False)])
    assert _reasons(rec) == {"PMC1": "statements_not_selected"}


def test_not_cited():
    rec = _ker([_stmt("s1", "PMC1")])
    assert _reasons(rec) == {"PMC1": "statement_not_cited"}


def test_a_stale_quote_failure_note_is_void_once_the_paper_has_statements():
    rec = _ker([_stmt("s1", "PMC1")])
    note_exclusion(rec, "PMC1", "quotes_not_verified", "2")
    assert _reasons(rec) == {"PMC1": "statement_not_cited"}


def test_every_reason_has_a_plain_label():
    for label in REASON_LABELS.values():
        assert label and "\u2014" not in label


# ── what makes a paper used ──────────────────────────────────────────────────

def test_cited_statement_makes_its_paper_used():
    rec = _ker([_stmt("s1", "PMC1"), _stmt("s2", "PMC2")], cited=["s1"])
    got = _used(rec)
    assert list(got) == ["PMC1"] and got["PMC1"].via == "statement_cited"
    assert got["PMC1"].statement_ids == ["s1"]
    assert _reasons(rec) == {"PMC2": "statement_not_cited"}


def test_narrative_cited_statement_makes_its_paper_used():
    rec = _ker([_stmt("s1", "PMC1")])
    rec.topic_results["x"].narrative_claims = [{"text": "t", "statement_ids": ["s1"]}]
    assert "PMC1" in _used(rec)


def test_rating_cited_statement_makes_its_paper_used():
    rec = _ker([_stmt("s1", "PMC1")])
    rec.tailored_bh = NS(
        biological_plausibility=NS(supporting_statement_ids=[], counter_statement_ids=["s1"],
                                   narrative_claims=[]),
        empirical_support=None, quantitative_understanding=None, essentiality=None)
    assert "PMC1" in _used(rec)


def test_table_group_override_and_reviewer_references_make_papers_used():
    rec = _ker()
    rec.topic_results["x"].table_rows = [{"references": [{"label": "A", "pmcid": "PMC1"}]}]
    rec.ke_content = {"upstream": NS(groups=[{"references": [{"pmcid": "PMC2"}]}],
                                     measurements=[{"pmcid": "PMC3"}])}
    rec.rating_overrides = [NS(released=False, references=[{"kind": "pmcid", "value": "PMC4"}]),
                            NS(released=True, references=[{"kind": "pmcid", "value": "PMC9"}])]
    rec.reviewer_references = [{"pmcid": "PMC5", "access": "full text"}]
    got = _used(rec)
    assert {k: v.via for k, v in got.items()} == {
        "PMC1": "table_or_group_reference", "PMC2": "table_or_group_reference",
        "PMC3": "table_or_group_reference", "PMC4": "override_reference",
        "PMC5": "reviewer_reference_read"}


def test_bank_reused_statement_is_used():
    s = _stmt("s1", "PMC1")
    s.origin = "bank"
    s.reused_from_evaluation_id = "e0"
    assert "PMC1" in _used(_ker([s], cited=["s1"]))


def test_ke_sentence_ids_make_a_paper_used():
    rec = _ke_record()
    rec.statements = [_stmt("s1", "PMC1"), _stmt("s2", "PMC2")]
    rec.fields["description"] = KeFieldValue(
        field="description", policy=FieldPolicy.LLM_DRAFT_GROUNDED,
        sentences=[GroundedSentence(text="t", statement_ids=["s1"])])
    p = partition_references("ke", rec)
    assert [u.pmcid for u in p.used] == ["PMC1"]
    assert [u.pmcid for u in p.unused] == ["PMC2"]


def test_aop_used_is_the_union_of_child_lists_and_own_citations():
    a = _ker([_stmt("s1", "PMC1"), _stmt("s2", "PMC2")], cited=["s1"])
    b = _ker([_stmt("s3", "PMC3"), _stmt("s4", "PMC2")], cited=["s3", "s4"])
    own = _stmt("s9", "PMC9")
    aop = NS(aop_id="1", articles_metadata=[], aop_topic_results={},
             essentiality=NS(statements=[own], evidence=[NS(statement_ids=["s9"])]))
    p = partition_references("aop", aop, children=[a, b])
    assert {u.pmcid for u in p.used} == {"PMC1", "PMC2", "PMC3", "PMC9"}
    # PMC2 is unused in a but used in b, so the AOP does not list it as unused.
    assert p.unused == []


def test_unused_lines_are_plain_text():
    rec = _ker(meta=["PMC1"])
    lines = unused_lines(partition_references("ker", rec))
    assert lines == [f"PMC1, T PMC1: {REASON_LABELS['metadata_only']}"]


# ── record fields and the filter capture ─────────────────────────────────────

def test_records_default_paper_exclusions_and_load_old_payloads():
    ker = _child("e1", "1", None, None)
    ke = _ke_record()
    assert ker.paper_exclusions == {} and ke.paper_exclusions == {}
    note_exclusion(ker, "PMC1", "review_excluded", "x")
    note_exclusion(ker, "PMC1", "other", "ignored")
    again = type(ker).model_validate(ker.model_dump(mode="json"))
    assert again.paper_exclusions == {"PMC1": {"reason": "review_excluded", "detail": "x"}}
    old = ke.model_dump(mode="json")
    old.pop("paper_exclusions")
    assert KeEvaluationRecord.model_validate(old).paper_exclusions == {}


def test_the_review_filter_records_each_dropped_pmcid():
    src = Path("backend/api/app.py").read_text(encoding="utf-8")
    block = src[src.index("if is_review_source(getattr(_a"):][:400]
    assert re.search(r'note_exclusion\(record, _a\.pmcid, "review_excluded"', block)
