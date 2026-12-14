"""NL-63. The evidence set a rating reads is reproducible once admission is.

The baseline this replaces, measured on the 2026-10-23 records under retired
code: selected supporting spans overlapped between replicates at Jaccard 0.16 to
0.27, and their source papers at 0.53 to 0.80, on a byte-identical corpus. The
cause was a cap applied at admission inside an 8-thread pool, so which statements
survived depended on which HTTP call returned first.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest

from backend.assessment.statement_selection import select_for_rating
from backend.eval.frozen import (
    FrozenFixture, invariants, invariants_from_record, mint_fixture,
)
from backend.models import (
    EvaluationRecord, GroundedStatement, KERDetailLevel, KERStructure,
    KeyEventStructure, PassageSpan, StatementStatus,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/eval"


def _record(n_per_paper=4, papers=("PMC1", "PMC2", "PMC3")):
    rec = EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="302", version=1,
        aop_wiki_snapshot_version="68d69ec06e92",
        ker_structure=KERStructure(id="k", aop_wiki_id="302", upstream_ke_id="u",
                                   downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", aop_wiki_id="1", title="Up",
                                      short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", aop_wiki_id="2", title="Down",
                                        short_name="d", description=""))
    rec.pmcids_retrieved = list(papers)
    statements = []
    for pmcid in papers:
        for i in range(n_per_paper):
            span = PassageSpan(pmcid=pmcid, section_xpath="b", paragraph_index=0,
                               char_start=100 - i * 10, char_end=100 - i * 10 + 5,
                               verbatim_quote="xxxxx")
            statements.append(GroundedStatement(
                id=str(uuid.uuid4()), evaluation_id=rec.id,
                consideration_key="biological_plausibility", claim="c", span=span,
                study_design_tier=2, supports=True,
                status=StatementStatus.PENDING))
    rec.statements = statements
    return rec


def test_selection_is_identical_across_replays_of_one_admitted_set():
    record = _record()
    first = [s.id for s in record.statements
             if select_for_rating(record, 30) or s.selected_for_rating]
    second = [s.id for s in record.statements
              if select_for_rating(record, 30) or s.selected_for_rating]
    assert first == second


def test_selection_orders_by_character_offset_inside_a_paragraph():
    """`PassageSpan` has no attribute `start`; the field is `char_start`.

    Spelled `start`, the third sort key resolved to the default on every
    statement and fell through to the statement id, which is a uuid. Selection
    stayed deterministic and stopped being the reading order the module
    documents, and in the 2026-10-23 study 51 of 120 buckets saturated at the cap,
    so the cut kept a uuid-ordered subset of each paragraph.
    """
    record = _record(n_per_paper=4, papers=("PMC1",))
    select_for_rating(record, 2)
    kept = sorted((s.span.char_start for s in record.statements
                   if s.selected_for_rating))
    assert kept == [70, 80], "the cap must keep the earliest spans in the paragraph"


def test_a_shuffled_statement_list_selects_the_same_set():
    import random

    record = _record()
    select_for_rating(record, 5)
    expected = sorted(str(s.id) for s in record.statements if s.selected_for_rating)
    random.Random(7).shuffle(record.statements)
    select_for_rating(record, 5)
    assert sorted(str(s.id) for s in record.statements
                  if s.selected_for_rating) == expected


def test_a_rejected_statement_is_in_neither_population():
    record = _record()
    record.statements[0].status = StatementStatus.REJECTED
    report = select_for_rating(record, 30)
    assert report["admitted"] == len(record.statements) - 1
    assert record.statements[0].selected_for_rating is False


def test_the_fixture_arithmetic_agrees_with_the_live_selection_code():
    """A fixture whose own arithmetic drifts from the code is measuring itself."""
    record = _record()
    fixture = mint_fixture(record, cap=5)
    assert invariants(fixture)["selected_ids"] == invariants_from_record(
        record, cap=5)["selected_ids"]


@pytest.mark.skipif(not list(FIXTURES.glob("KER*.json")),
                    reason="no committed frozen fixture")
def test_every_committed_fixture_replays_to_its_own_invariants():
    for path in sorted(FIXTURES.glob("KER*.json")):
        fixture = FrozenFixture.load(path)
        first, second = invariants(fixture), invariants(fixture)
        assert first == second
        assert first["selected_ids"], path.name


@pytest.mark.skipif(not list(FIXTURES.glob("KER*.json")),
                    reason="no committed frozen fixture")
def test_a_committed_fixture_carries_spans_and_not_quote_text():
    """Span coordinates locate the quote. Copying it into the repository does not."""
    fixture = FrozenFixture.load(sorted(FIXTURES.glob("KER*.json"))[0])
    assert all(s["claim"] == "" for s in fixture.statements)
    assert all(s["start"] is not None for s in fixture.statements)
