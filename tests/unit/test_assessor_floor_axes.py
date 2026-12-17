"""F4 regression: the assessor must run a dedicated focused retrieval pass for any
rated floor axis (empirical_support / quantitative_understanding) the main gather
left empty, instead of silently leaving it 'Not Specified' after an early stop."""

import uuid

from backend.assessment.assessor import KERAssessor
from backend.retrieval.passage_store import PassageStore
from backend.models import GroundedStatement, PassageSpan, Stance, StatementStatus


def _assessor() -> KERAssessor:
    # client is injected so genai.Client() is never called; empty passage store
    # builds no embedding model.
    return KERAssessor(api_key="", passage_store=PassageStore([]), client=object())


def _stmt(axis: str) -> GroundedStatement:
    return GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id="e", consideration_key=axis, claim="c",
        span=PassageSpan(pmcid="PMC1", section_xpath="body/sec[1]/p[1]",
                         paragraph_index=0, char_start=0, char_end=1, verbatim_quote="a"),
        supports=True, status=StatementStatus.PENDING,
    )


def _run(monkeypatch, statements):
    a = _assessor()
    passes = []
    monkeypatch.setattr(
        a, "_focused_axis_gather",
        lambda record, stmts, axis, *rest, **kw: passes.append(axis),
    )
    a._ensure_floor_axes(object(), list(statements), None, None, None)
    return passes


def test_empty_floor_axes_both_get_a_pass(monkeypatch):
    # only biological_plausibility gathered -> both floor axes forced
    passes = _run(monkeypatch, [_stmt("biological_plausibility")])
    assert passes == ["empirical_support", "quantitative_understanding"]


def test_populated_floor_axis_is_skipped(monkeypatch):
    # empirical already has evidence -> only QU forced
    passes = _run(monkeypatch, [
        _stmt("biological_plausibility"), _stmt("empirical_support"),
    ])
    assert passes == ["quantitative_understanding"]


def test_all_axes_present_no_pass(monkeypatch):
    passes = _run(monkeypatch, [
        _stmt("biological_plausibility"), _stmt("empirical_support"),
        _stmt("quantitative_understanding"),
    ])
    assert passes == []


def test_counter_evidence_counts_as_attempted(monkeypatch):
    # a counter-evidence (supports=False) statement still means the axis was reached,
    # so no forced pass for it.
    s = _stmt("empirical_support")
    s.stance = Stance.CONTRADICTS
    passes = _run(monkeypatch, [_stmt("biological_plausibility"), s])
    assert passes == ["quantitative_understanding"]
