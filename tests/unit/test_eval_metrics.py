"""The replicate-agreement statistics, against synthetic data with a known answer.

Every case here has an answer that can be worked out by hand, which is the point:
a measurement instrument whose own arithmetic is only checked against its own
output measures itself.
"""
from __future__ import annotations

import pytest

from backend.eval.metrics import (
    AxisRun, abstention_flips, clopper_pearson, exact_sign_test, fleiss_kappa,
    jaccard, ker_cluster_bootstrap, max_ordinal_distance, modal_level,
    modal_reproduction, one_sided_lower_bound, pairwise_concordance,
    stability_block, variance_components,
)

AXIS = "biological_plausibility"


def _runs(ker: str, levels, *, kinds=None, votes=None):
    kinds = kinds or [None] * len(levels)
    votes = votes or [()] * len(levels)
    return [AxisRun(ker_id=ker, axis=AXIS, run_id=f"r{i + 1}", level=lv,
                    abstention_kind=kind, vote_levels=tuple(v))
            for i, (lv, kind, v) in enumerate(zip(levels, kinds, votes))]


# ── point estimators ─────────────────────────────────────────────────────────

def test_concordance_of_three_high_and_two_moderate_is_four_tenths():
    """10 pairs, 3 High-High and 1 Moderate-Moderate agree: 4/10."""
    assert pairwise_concordance(["High"] * 3 + ["Moderate"] * 2) == pytest.approx(0.4)


def test_modal_reproduction_counts_the_mode_not_the_majority():
    assert modal_reproduction(["High", "High", "Moderate", "Low", "Low"]) == 0.4


def test_a_tie_between_adjacent_levels_resolves_downward():
    """The same asymmetry rating_vote.combine applies: over-claiming costs more."""
    assert modal_level(["High", "High", "Moderate", "Moderate"])[0] == "Moderate"


def test_not_specified_has_no_ordinal_position():
    assert max_ordinal_distance(["Low", "Low", "Low", "Low", "Not Specified"]) == 0


def test_an_abstention_flip_is_counted_where_the_ordinal_distance_is_blind():
    """ST-10. The most consequential instability the 20-run study found."""
    runs = _runs("302", ["Low"] * 4 + ["Not Specified"],
                 kinds=[None] * 4 + ["model_abstained"])
    assert max_ordinal_distance([r.level for r in runs]) == 0
    assert abstention_flips(runs) == 1


def test_a_failed_call_is_excluded_from_agreement_and_counted_separately():
    runs = _runs("302", ["High", "High", "Not Specified"],
                 kinds=[None, None, "call_failed"])
    block = stability_block(runs, axis=AXIS, b=200)
    assert block.n_runs == 2
    assert block.call_failure_count == 1
    assert block.per_ker["302"]["modal_rate"] == 1.0


def test_a_parse_failure_is_reported_as_its_own_rate():
    runs = _runs("302", ["High", "High", "Not Specified"],
                 kinds=[None, None, "unparseable"])
    block = stability_block(runs, axis=AXIS, b=200)
    assert block.parse_failure_rate["count"] == 1
    assert block.parse_failure_rate["n"] == 3


# ── intervals ────────────────────────────────────────────────────────────────

def test_five_of_five_supports_only_a_probability_above_about_0_55():
    """0.05 ** (1/5) = 0.5493. Perfect agreement at n=5 is not certainty."""
    assert one_sided_lower_bound(0, 5) == pytest.approx(0.549, abs=5e-4)
    assert one_sided_lower_bound(0, 3) == pytest.approx(0.368, abs=5e-4)
    assert one_sided_lower_bound(0, 20) == pytest.approx(0.861, abs=5e-4)


def test_clopper_pearson_on_five_of_five_is_wide():
    lo, hi = clopper_pearson(5, 5)
    assert lo == pytest.approx(0.478, abs=2e-3)
    assert hi == 1.0


def test_the_bootstrap_resamples_kers_and_says_how_many_there_were():
    result = ker_cluster_bootstrap(
        {"a": ["High"] * 5, "b": ["Low"] * 5}, pairwise_concordance, b=200)
    assert result["point"] == 1.0
    assert result["n_clusters"] == 2
    assert "coarse grid" in result["note"]


def test_a_single_cluster_yields_no_interval():
    result = ker_cluster_bootstrap({"a": ["High"] * 5}, pairwise_concordance, b=50)
    assert result["lo"] is None and result["hi"] is None


# ── the statistics that must refuse ──────────────────────────────────────────

def test_kappa_is_undefined_on_a_constant_axis_and_returns_none():
    value, note = fleiss_kappa({"a": ["Low"] * 5, "b": ["Low"] * 5})
    assert value is None
    assert "constant" in note


def test_a_constant_axis_is_flagged_untested_not_reproducible():
    runs = _runs("a", ["Low"] * 5) + _runs("b", ["Low"] * 5)
    block = stability_block(runs, axis=AXIS, b=200)
    assert block.constant is True
    assert block.pooled_concordance["point"] == 1.0
    assert any("UNTESTED" in n for n in block.notes)


# ── between arms ─────────────────────────────────────────────────────────────

def test_the_sign_test_reports_direction_whatever_the_p_value():
    result = exact_sign_test([("Low", "Moderate"), ("Low", "Moderate"),
                              ("Moderate", "Moderate")])
    assert result["up"] == 2 and result["down"] == 0
    assert result["direction"] == "higher"
    assert result["ties_dropped"] == 1
    assert result["p_value"] == pytest.approx(0.5)


def test_jaccard_of_disjoint_sets_is_zero_and_of_empty_sets_is_none():
    assert jaccard([1, 2], [3, 4]) == 0.0
    assert jaccard([], []) is None


# ── variance decomposition ───────────────────────────────────────────────────

def test_without_vote_members_the_decomposition_is_not_identified():
    runs = _runs("a", ["High"] * 5) + _runs("b", ["Low", "Low", "Moderate"])
    result = variance_components(runs, axis=AXIS)
    assert result["identified"] is False
    assert result["within_run"]["concordance"] is None
    assert "NOT identified" in result["note"]


def test_with_vote_members_the_rating_stage_share_is_estimable():
    """Members unanimous within every run, runs splitting between runs.

    Within-run concordance is 1.0 by construction, between-run is 0.5 over two
    runs of one KER, so the share of disagreement attributable to the rating
    stage is 0.0: everything that moved, moved upstream of the rating call.
    """
    runs = _runs("a", ["High", "Moderate"],
                 votes=[("High", "High", "High"),
                        ("Moderate", "Moderate", "Moderate")])
    result = variance_components(runs, axis=AXIS)
    assert result["identified"] is True
    assert result["within_run"]["concordance"] == 1.0
    assert result["between_run"]["concordance"] == 0.0
    assert result["disagreement_share_from_rating_stage"] == pytest.approx(0.0)
