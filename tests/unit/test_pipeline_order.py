"""Pipeline order: no topic may read a field produced after it (plan step 4.3).

The topic catalog declared ``quantitative_understanding`` to depend on the three
Annex 2 subsections, and the pipeline rated the axis BEFORE writing them — then
seeded the subsections from the rating's own output. The rating was formed without
the characteristics its descriptors are stated in terms of, and the subsections
elaborated a hint the rating had already committed to.
"""

from __future__ import annotations

import inspect

import pytest

from backend.assessment import prompts
from backend.assessment.topics import _TOPICS, expand_selection


def _topic(key: str):
    return next(t for t in _TOPICS if t.key == key)


# ── the declared dependency ──────────────────────────────────────────────────

def test_quantitative_understanding_depends_on_all_four_characteristics():
    deps = set(_topic("quantitative_understanding").depends_on)
    assert deps == {"response_response_relationship", "time_scale", "feedback_loops",
                    "modulating_factors"}


def test_modulating_factors_is_a_quantitative_subsection_not_free_prose():
    """A factor that changes the magnitude or timing of the downstream response is
    what makes a quantitative prediction conditional — that is §3I, not §3H."""
    assert _topic("modulating_factors").handbook_section == "3I"


def test_selecting_the_axis_pulls_in_every_characteristic():
    sel = expand_selection(["quantitative_understanding"])
    for dep in _topic("quantitative_understanding").depends_on:
        assert dep in sel


# ── the execution order ──────────────────────────────────────────────────────

def test_assess_runs_descriptive_topics_before_the_ratings():
    """Order, read off the source: descriptive phase, then derive_ratings, then the
    syntheses. A test on the catalog alone would have passed before this fix."""
    src = inspect.getsource(__import__("backend.assessment.assessor",
                                      fromlist=["assessor"]))
    i_desc = src.index('phase="descriptive"')
    i_rate = src.index("record.tailored_bh = derive_ratings(")
    i_syn = src.index('phase="synthesis"')
    assert i_desc < i_rate < i_syn


def test_run_topics_phases_partition_the_topics():
    """Every topic belongs to exactly one phase: a topic in neither would silently
    stop being produced, and one in both would be produced twice."""
    from backend.assessment import topic_engine
    src = inspect.getsource(topic_engine.run_topics)
    assert "_do_descriptive" in src and "_do_synthesis" in src
    # the syntheses are the two that summarise results that must already exist
    for key in ("uncertainties_inconsistencies", "ker_description"):
        assert f'_do_synthesis and "{key}" in selected' in src
    for key in ("modulating_factors", "domain_of_applicability"):
        assert f'_do_descriptive and "{key}" in selected' in src


def test_qu_subsections_are_no_longer_seeded_from_the_rating():
    """The circularity: the rating produced a hint, the subsection elaborated the
    hint, and the rating had already been decided."""
    from backend.assessment import topic_engine
    src = inspect.getsource(topic_engine.run_topics)
    assert "qu_extra" not in src
    assert "_qu_subtopic(\n                    sub_key, extra_key, {}, None," in src


# ── the rating prompt actually receives them ─────────────────────────────────

def test_the_rating_prompt_carries_all_four_characteristics_and_domain_coverage():
    p = prompts.build_quantitative_understanding_prompt(
        "U", "D", "1", "EVIDENCE",
        response_response="Sigmoidal, Hill n=1.8.",
        time_scale="Dimerisation within 1 h.",
        feedback_loops="ARNT sequestration limits the response.",
        modulating_factors="Hsp90 pool size modulates the response.",
        domain_coverage="28 in-domain / 4 out-of-domain records",
    )
    assert "RESPONSE-RESPONSE RELATIONSHIP" in p and "Sigmoidal, Hill n=1.8." in p
    assert "TIME-SCALE" in p and "within 1 h." in p
    assert "FEEDBACK" in p and "ARNT sequestration" in p
    assert "MODULATING FACTORS" in p and "Hsp90 pool size" in p
    assert "DOMAIN COVERAGE" in p and "28 in-domain" in p


def test_an_absent_characteristic_is_named_not_silently_omitted():
    """An absent characteristic is a finding about the evidence. Substituting silence
    is what let the axis read Low in 20 of 20 runs without ever saying which
    characteristic was missing."""
    p = prompts.build_quantitative_understanding_prompt("U", "D", "1", "EVIDENCE")
    assert "not documented in the evidence read for this run" in p
    assert "none reported in the evidence read for this run" in p
    assert "none grounded in the evidence read for this run" in p
    assert "that absence is itself the finding" in p


def test_the_prompt_tells_the_model_to_rate_against_the_characteristics():
    p = prompts.build_quantitative_understanding_prompt("U", "D", "1", "E")
    assert "Rate against THESE" in p or "Rate\nagainst THESE" in p


def test_one_full_text_read_per_paper_not_two():
    """The cost halving that the dossier buys, pinned where it can regress.

    Two passes used to read all 60 papers: statement extraction and study-record
    extraction, 120 calls a run between them. The dossier is one read per paper, and
    the study-record pass only runs when no dossier produced records — so the guard
    on ``record.study_records`` IS the halving, and a future edit that drops it
    silently restores the second pass.
    """
    src = inspect.getsource(__import__("backend.assessment.assessor",
                                      fromlist=["assessor"]))
    i_dossier = src.index("self._full_paper_extraction(")
    i_guard = src.index("if record.study_records:")
    i_fallback = src.index("record.study_records = extract_study_records(")
    assert i_dossier < i_guard < i_fallback          # dossier first, then the guard
    # the fallback is inside the else-branch of that guard, not on the main path
    assert "else:" in src[i_guard:i_fallback]


def test_the_dossier_collects_what_the_handbook_asks_for():
    """Six registers, named. An empty register is then a finding about the paper
    rather than a question nobody put to it."""
    from backend.assessment import prompts
    p = prompts.build_paper_dossier_prompt(
        up="U", dn="D", ker_id="1", ker_description="", pmcid="PMC1",
        paper_body="[§0 | x | Methods]\n(s0) A.", truncated=False, citation=None)
    for register in ("statements", "systems", "study_records", "quantitative",
                     "modulators_and_feedback", "limitations"):
        assert f'"{register}"' in p, register
    assert "SECTION COVERAGE" in p
    assert "paper_carries_no_evidence_for_this_ker" in p
