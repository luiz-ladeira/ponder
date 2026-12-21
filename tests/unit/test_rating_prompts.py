"""The three rating prompts, to Handbook A.3.3 / A.3.4 / A.3.5 (plan step 4.6).

Each test pins one discrimination the axis depends on and that a generic "assess
the evidence" instruction does not make.
"""
from __future__ import annotations

from backend.assessment import prompts
from backend.assessment.domain_scope import group_label


# ── A.3.3 biological plausibility ────────────────────────────────────────────

def test_plausibility_separates_evidence_about_objects_from_evidence_about_the_link():
    """The abundant-evidence trap. "AHR is a well-characterised transcription
    factor" is evidence about the object and says nothing about the relationship;
    it is also the most common kind of statement in the literature, so an axis that
    does not separate the two reads a well-studied receptor as a well-established
    relationship."""
    p = prompts.build_biological_plausibility_prompt("U", "D", "1", "EV")
    assert "evidence about that object" in p
    assert "well-studied receptor as a well-established" in p
    assert '"link_evidence"' in p and '"object_evidence"' in p
    assert "NOT about the link" in p


def test_reviews_are_allowed_evidence_for_plausibility_only():
    """The High descriptor asks for extensive previous documentation and broad
    acceptance, which is exactly what a review documents. This is the one axis
    where a secondary source is not a weaker substitute for a primary one."""
    bp = prompts.build_biological_plausibility_prompt("U", "D", "1", "EV")
    assert "REVIEW AND TEXTBOOK CITATIONS ARE APPROPRIATE HERE" in bp
    assert "must not be\ndiscounted for being secondary" in bp
    # the empirical axis makes the opposite demand: concordance needs co-measurement
    emp = prompts.build_empirical_support_prompt("U", "D", "1", "recs")
    assert "a mechanistic or in-silico argument" in emp
    assert "other_evidence" in emp


def test_documentation_extent_is_supplied_as_fact_and_distinguished_from_count():
    with_counts = prompts.build_biological_plausibility_prompt(
        "U", "D", "1", "EV", documentation_extent="- Distinct articles: 3")
    assert "- Distinct articles: 3" in with_counts
    assert "these are facts, not" in with_counts
    assert "Ten papers restating one review" in with_counts
    # absent rather than fabricated when the engine supplied nothing
    assert "DOCUMENTATION EXTENT" not in prompts.build_biological_plausibility_prompt(
        "U", "D", "1", "EV")


def test_the_rating_and_the_appraisal_read_the_same_counts():
    """One source of truth. A rating and an appraisal reasoning from two different
    counts of one evidence base is a contradiction a reviewer finds first."""
    import inspect

    from backend.assessment import verdict_engine
    src = inspect.getsource(verdict_engine)
    assert 'ctx["documentation_extent"] = _counts_block(' in src
    assert "documentation_extent=ctx.get(\"documentation_extent\", \"\")" in src


# ── A.3.4 quantitative understanding ─────────────────────────────────────────

def test_qu_returns_a_per_characteristic_breakdown_and_names_the_binding_one():
    p = prompts.build_quantitative_understanding_prompt("U", "D", "1", "EV")
    assert '"by_characteristic"' in p
    assert '"limits_the_rating"' in p
    assert "quantified|partially characterised|qualitative only|not characterised" in p
    # an absent characteristic is rated, not skipped
    assert "not characterised" in p
    assert "rather than to a gap left blank" in p


# ── A.3.5 empirical support ──────────────────────────────────────────────────

def test_concordance_is_grouped_by_species_sex_and_life_stage():
    """A pattern holding in adult males and failing in juveniles is two findings;
    the species-only key loses the one a reader needs."""
    p = prompts.build_empirical_support_prompt("U", "D", "1", "recs")
    assert "GROUP THE ANALYSIS BY SPECIES + SEX + LIFE STAGE" in p
    assert '"by_group"' in p
    for field in ("species", "sex", "life_stage"):
        assert f'"{field}"' in p
    # an unreported sex is not a mixed-sex design
    assert "not evidence of a mixed-sex design" in p


def test_an_unresolvable_sampling_interval_is_untestable_not_violated():
    """Without the time-scale the two are indistinguishable, and the second was
    being scored as the first."""
    p = prompts.build_empirical_support_prompt(
        "U", "D", "1", "recs", time_scale="lag 2 h, measured; sampling 24 h")
    assert "lag 2 h, measured; sampling 24 h" in p
    assert "untestable, NOT violated" in p
    assert "could have detected the expected order" in p
    # absent when no time-scale was established, rather than asserted
    assert "TIME-SCALE OF THIS RELATIONSHIP" not in prompts.build_empirical_support_prompt(
        "U", "D", "1", "recs")


def test_evidence_mistaken_for_concordance_is_reported_separately():
    p = prompts.build_empirical_support_prompt("U", "D", "1", "recs")
    assert "OTHER EVIDENCE" in p
    assert "measuring only ONE of the two events" in p
    assert "not measured\n  in the same experiment" in p
    assert "would be unreviewable" in p


# ── the rows reach the reader ────────────────────────────────────────────────

def test_the_group_label_omits_what_was_never_reported():
    """An unreported sex is a property of the Methods, not of the group, so it is
    left out of the label rather than printed for every row — and never replaced
    with an assumed default."""
    assert group_label({"species": "Rattus norvegicus", "sex": "male",
                        "life_stage": "adult"}) == "Rattus norvegicus (male, adult)"
    assert group_label({"species": "Danio rerio",
                        "sex": "unspecified"}) == "Danio rerio"
    assert group_label({"species": "Mus musculus"}) == "Mus musculus"


def test_every_renderer_reads_by_group_and_falls_back_to_stored_rows():
    """Two renderers publish this table (the HTML report builder in app.py was
    replaced by the AOP-Wiki page). A stored record written before the change
    carries by_species and must keep rendering."""
    import inspect

    from backend.synthesis import aopwiki_page, report
    for mod in (aopwiki_page, report):
        src = inspect.getsource(mod)
        assert '.get("by_group") or' in src, mod.__name__
        assert "group_label" in src, mod.__name__
