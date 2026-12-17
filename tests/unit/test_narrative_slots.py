"""Slotted narratives, one quote window, one renderer, per-topic evidence
(plan step 4.8).

Four conflations are removed here, each of which made a section unreadable in a
specific way: three quote windows truncating the same statement three ways; three
copies of the statement renderer; one flattened evidence pool handed to every prose
topic regardless of what was admitted for it; and a single prose block in which a
strand with no evidence is indistinguishable from a strand nobody wrote.
"""
from __future__ import annotations

from backend.assessment.statement_selection import (
    QUOTE_WINDOW_CHARS, evidence_for_topic, render_statement_line,
)
from backend.assessment.topic_engine import (
    NARRATIVE_SKELETONS, build_narrative_slots, render_narrative_slots,
)
from backend.models import (
    EvaluationRecord, GroundedStatement, KERDetailLevel, KERStructure,
    KeyEventStructure, PassageSpan, StatementStatus,
)


def _record(statements=()):
    rec = EvaluationRecord(
        id="e1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="KEup", short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", title="KEdown", short_name="d", description=""),
    )
    rec.statements = list(statements)
    return rec


def _stmt(pmcid, key, status=StatementStatus.ACCEPTED):
    return GroundedStatement(
        id=f"s-{pmcid}-{key}", evaluation_id="e1", consideration_key=key,
        claim="claim", status=status, supports=True,
        span=PassageSpan(pmcid=pmcid, section_xpath="x", paragraph_index=0,
                         char_start=0, char_end=5, verbatim_quote="quote"),
    )


# ── one window, one renderer ─────────────────────────────────────────────────

def test_one_quote_window_everywhere_and_it_is_recorded():
    """The same statement used to reach three calls truncated three ways, so a
    reader comparing two sections could not tell an evidence difference from a
    renderer difference."""
    import inspect

    from backend.assessment import topic_engine, verdict_engine
    for mod in (topic_engine, verdict_engine):
        src = inspect.getsource(mod)
        assert "[:160]" not in src, mod.__name__
        assert "[:240]" not in src, mod.__name__
        assert "render_statement_line" in src, mod.__name__

    from backend.assessment.run_provenance import capture_fingerprint
    assert capture_fingerprint("x").quote_window_chars == QUOTE_WINDOW_CHARS


def test_the_renderer_shows_the_whole_quote_and_keeps_the_design():
    """D9: the model rates the quote the reader sees, not a 240-character cut."""
    line = render_statement_line(cite="Doe 2020", pmcid="PMC1", claim="A binds B.",
                                 quote="q" * 500, mark="+", design="in vivo")
    assert line.startswith("+ (Doe 2020; in vivo) [PMC1] A binds B.")
    assert QUOTE_WINDOW_CHARS is None
    assert line.count("q") == 500
    # no design supplied → no empty semicolon left behind
    assert render_statement_line(cite="Doe 2020", pmcid="PMC1", claim="c",
                                 quote="q") == '- (Doe 2020) [PMC1] c  "q"'


# ── per-topic evidence ───────────────────────────────────────────────────────

def test_a_topic_reads_only_the_statements_admitted_for_it():
    rec = _record([_stmt("PMC1", "biological_plausibility"),
                   _stmt("PMC2", "empirical_support"),
                   _stmt("PMC3", "empirical_support", StatementStatus.REJECTED)])
    bp = evidence_for_topic(rec, "biological_plausibility")
    emp = evidence_for_topic(rec, "empirical_support")
    assert [s.span.pmcid for s in bp] == ["PMC1"]
    assert [s.span.pmcid for s in emp] == ["PMC2"]        # the rejected one is gone
    # a synthesis gets everything: it integrates across axes by design
    assert len(evidence_for_topic(rec, None)) == 2


def test_an_unkeyed_topic_gets_the_whole_pool_rather_than_nothing():
    """A non-axis key must not silently publish "no evidence" for a section that
    simply is not keyed by axis."""
    rec = _record([_stmt("PMC1", "biological_plausibility")])
    assert len(evidence_for_topic(rec, "domain_of_applicability")) == 1


def test_evidence_for_topic_is_a_pure_function():
    rec = _record([_stmt("PMC1", "biological_plausibility")])
    before = [s.id for s in rec.statements]
    evidence_for_topic(rec, "biological_plausibility")
    evidence_for_topic(rec, None)
    assert [s.id for s in rec.statements] == before


# ── slotted narratives ───────────────────────────────────────────────────────

def test_every_skeleton_entry_becomes_a_slot_and_a_silent_strand_is_flagged():
    """A fixed skeleton would force a sentence on a strand with no evidence; the
    not_characterised flag is what makes the skeleton safe."""
    slots = build_narrative_slots("time_scale", {
        "narrative_slots": [{"slot": "lag", "text": "2 h", "citations": ["PMC1"]}]})
    assert [s["slot"] for s in slots] == list(NARRATIVE_SKELETONS["time_scale"])
    assert slots[0]["not_characterised"] is False
    assert all(s["not_characterised"] for s in slots[1:])
    # the rendered join carries only what was actually characterised
    assert render_narrative_slots(slots) == "2 h"


def test_a_slot_cannot_cite_a_paper_outside_its_own_slice():
    slots = build_narrative_slots(
        "time_scale",
        {"narrative_slots": [{"slot": "lag", "text": "2 h",
                              "citations": ["PMC1", "PMC9"]}]},
        allowed_pmcids={"PMC1"})
    assert slots[0]["citations"] == ["PMC1"]


def test_a_topic_with_no_skeleton_gets_no_slots_rather_than_empty_ones():
    """Only the topics with a defined skeleton are slotted. An empty slot list for
    a structural listing would read as a section that failed to write itself."""
    assert build_narrative_slots("aops_referencing", {"narrative_slots": []}) == []


def test_slots_fall_back_to_the_flat_field_of_the_same_name():
    """The QU subsections already return form/model/certainty as top-level fields;
    the slot builder reads those rather than requiring the model to repeat them."""
    slots = build_narrative_slots("response_response_relationship",
                                  {"form": "sigmoidal"})
    by_slot = {s["slot"]: s for s in slots}
    assert by_slot["form"]["text"] == "sigmoidal"
    assert by_slot["form"]["not_characterised"] is False
