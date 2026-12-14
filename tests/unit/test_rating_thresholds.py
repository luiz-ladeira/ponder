"""NL-64. The acceptance criteria, and the rule that they fail closed.

The behaviour under test is mostly refusal, which is deliberate: the clause this
replaces could be satisfied by a campaign that measured nothing, because its
comparator came from the campaign itself.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.eval.metrics import AxisRun, stability_block
from backend.eval.thresholds import ThresholdError, evaluate, load

PLAN = Path(__file__).resolve().parents[2] / "docs/benchmark/rating_thresholds.json"
AXES = ("biological_plausibility", "empirical_support", "quantitative_understanding")


def _campaign(*, k_kers: int, n: int, agreeing: bool = True,
              parse_failures: int = 0) -> dict:
    """A synthetic campaign with a known answer.

    ``agreeing`` True: every replicate of a KER publishes the same level, so
    concordance is 1.0 and the bootstrap interval is [1, 1]. ``agreeing`` False:
    one replicate per KER dissents, so concordance is the known
    1 - 2(n-1)/(n(n-1)) = 1 - 2/n.
    """
    runs: list[AxisRun] = []
    failures_left = parse_failures
    for axis in AXES:
        for i in range(k_kers):
            base = ("Low", "Moderate", "High")[i % 3]
            for j in range(n):
                kind = None
                level = base
                if not agreeing and j == n - 1:
                    level = "Moderate" if base != "Moderate" else "Low"
                if failures_left and axis == AXES[0] and j == 0:
                    level, kind, failures_left = "Not Specified", "unparseable", failures_left - 1
                runs.append(AxisRun(ker_id=f"K{i}", axis=axis, run_id=f"r{j}",
                                    level=level, abstention_kind=kind,
                                    vote_levels=(level, level, level)))
    report = {"axes": {}, "sign_test": {}}
    for axis in AXES:
        block = stability_block(runs, axis=axis, b=200).to_dict()
        block["paired_delta"] = {"lo": 0.0, "hi": 0.0, "point": 0.0}
        report["axes"][axis] = block
        report["sign_test"][axis] = {"n_pairs": k_kers, "n_discordant": 0, "up": 0,
                                     "down": 0, "p_value": None, "direction": "none"}
    return report


def test_the_committed_plan_loads_and_names_its_four_criteria():
    spec = load(PLAN)
    assert set(spec["criteria"]) == {"C1", "C2", "C3", "C4"}
    assert spec["design"]["K"] == 20 and spec["design"]["n_per_ker"] == 5
    assert spec["design"]["cluster"] == "key event relationship"


def test_the_plan_refuses_a_file_with_no_estimand(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema": "ponder.rating_thresholds/1",
                               "design": {}, "criteria": {}, "stopping_rule": {}}))
    with pytest.raises(ThresholdError):
        load(bad)


def test_a_thin_slice_fails_closed_rather_than_passing(tmp_path):
    spec = load(PLAN)
    result = evaluate(spec, _campaign(k_kers=4, n=5), arm="baseline")
    c1 = [c for c in result.criteria if c.id.startswith("C1")]
    assert all(not c.passed for c in c1)
    assert all("FAIL CLOSED" in c.reason for c in c1)
    assert result.passed is False


def test_an_unmeasured_baseline_fails_c2_rather_than_waiving_it():
    spec = load(PLAN)
    assert spec["baseline"]["biological_plausibility"]["concordance"] == "UNMEASURED"
    result = evaluate(spec, _campaign(k_kers=20, n=5), arm="replacement")
    c2 = [c for c in result.criteria if c.id.startswith("C2")]
    assert all(not c.passed for c in c2)
    assert all("named blank" in c.reason for c in c2)


def test_the_baseline_arm_is_not_asked_to_beat_itself():
    spec = load(PLAN)
    result = evaluate(spec, _campaign(k_kers=20, n=5), arm="baseline")
    c2 = [c for c in result.criteria if c.id.startswith("C2")]
    assert all(c.passed for c in c2)
    assert all("IS the baseline" in c.reason for c in c2)


def test_a_sized_perfectly_reproducible_baseline_passes_every_criterion():
    """The known-answer case: concordance 1.0, no parse failure, no shift."""
    spec = load(PLAN)
    result = evaluate(spec, _campaign(k_kers=20, n=5), arm="baseline")
    assert result.passed is True, [c.reason for c in result.criteria if not c.passed]
    c1 = [c for c in result.criteria if c.id.startswith("C1")][0]
    assert c1.value == 1.0


def test_an_arm_below_the_absolute_floor_fails_c1_even_as_the_baseline():
    """Concordance 1 - 2/5 = 0.60 by construction, against a floor of 0.80."""
    spec = load(PLAN)
    measurement = _campaign(k_kers=20, n=5, agreeing=False)
    assert measurement["axes"][AXES[0]]["pooled_concordance"]["point"] == pytest.approx(0.6)
    result = evaluate(spec, measurement, arm="baseline")
    c1 = [c for c in result.criteria if c.id.startswith("C1")]
    assert all(not c.passed for c in c1)
    assert result.passed is False


def test_c4_is_pooled_over_axes_and_four_parse_failures_fail_it():
    """300 observations. 3 failures sit exactly at the 0.01 ceiling and pass;
    4 give a rate of 0.0133 and fail. Per axis the ceiling would be unattainable:
    100 observations with ZERO failures still bound at 0.036."""
    spec = load(PLAN)
    assert evaluate(spec, _campaign(k_kers=20, n=5, parse_failures=3),
                    arm="baseline").passed is True
    result = evaluate(spec, _campaign(k_kers=20, n=5, parse_failures=4),
                      arm="baseline")
    c4 = [c for c in result.criteria if c.id == "C4"][0]
    assert c4.slice_n == 300
    assert c4.passed is False
    assert any("Per-axis parse-failure rates" in n for n in result.notes)


def test_a_missing_sign_test_fails_c3_rather_than_being_skipped():
    spec = load(PLAN)
    measurement = _campaign(k_kers=20, n=5)
    measurement.pop("sign_test")
    result = evaluate(spec, measurement, arm="baseline")
    c3 = [c for c in result.criteria if c.id.startswith("C3")][0]
    assert c3.passed is False and "not optional" in c3.reason


def test_a_measurement_with_no_axis_fails_closed():
    spec = load(PLAN)
    result = evaluate(spec, {"axes": {}}, arm="baseline")
    assert result.passed is False
    assert result.criteria == []


def test_the_plan_records_why_weighted_kappa_is_forbidden():
    spec = load(PLAN)
    forbidden = spec["forbidden_statistics"]
    assert "no ordinal position" in forbidden["weighted_kappa"]
    assert "constant axis" in forbidden["weighted_kappa"]
    assert "abstention-flip" in forbidden["bare_max_ordinal_distance"]
