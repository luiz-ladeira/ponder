"""LLM-07. The harness runs offline, in CI, against recorded replies.

Two things are checked here and nothing else: that a comparison the harness
should refuse is refused, and that a deterministic quantity which moves is named
rather than averaged into a delta. The sampled quantities are checked in
`tests/unit/test_eval_metrics.py`, against synthetic data with a known answer.

No model is called. `make eval` is the live path and it refuses to start without
a configured provider rather than degrading to a stub, because a stub's agreement
is not a measurement.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.eval.arms import ArmMismatch, arm_from_fingerprint, check_comparable
from backend.eval.frozen import FrozenFixture, compare_invariants, invariants

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/eval"
REPLIES = ROOT / "tests/fixtures/eval_replies.json"


def _fixtures():
    return [FrozenFixture.load(p) for p in sorted(FIXTURES.glob("KER*.json"))]


pytestmark = pytest.mark.skipif(
    not list(FIXTURES.glob("KER*.json")) or not REPLIES.exists(),
    reason="frozen fixtures or recorded replies absent")


# ── arm identity ─────────────────────────────────────────────────────────────

def test_an_arm_is_the_triple_and_its_id_covers_more_than_the_triple():
    fixture = _fixtures()[0]
    arm = arm_from_fingerprint(fixture.fingerprint)
    assert set(arm.triple) == {"prompt_bundle_sha", "models", "caps"}
    assert len(arm.arm_id) == 12


def test_two_arms_sharing_a_bundle_sha_with_different_prompts_are_refused():
    """LLM-08 blocks this item for exactly this reason."""
    base = dict(_fixtures()[0].fingerprint)
    a = arm_from_fingerprint({**base, "prompt_bundle_sha": "same",
                              "prompt_hashes": {"verdict": "v1:aaa"}})
    b = arm_from_fingerprint({**base, "prompt_bundle_sha": "same",
                              "prompt_hashes": {"verdict": "v1:bbb"}})
    with pytest.raises(ArmMismatch, match="not covering every"):
        check_comparable(a, b)


def test_comparing_an_arm_with_itself_is_refused():
    arm = arm_from_fingerprint(_fixtures()[0].fingerprint)
    with pytest.raises(ArmMismatch, match="nothing differs"):
        check_comparable(arm, arm)


# ── deterministic invariance ─────────────────────────────────────────────────

def test_the_same_fixture_yields_identical_invariants():
    for fixture in _fixtures():
        assert compare_invariants(invariants(fixture), invariants(fixture)) == []


def test_a_moved_invariant_is_named_not_absorbed_into_a_delta():
    fixture = _fixtures()[0]
    before = invariants(fixture)
    after = dict(before)
    after["selected_ids"] = before["selected_ids"][:-1]
    moved = compare_invariants(before, after)
    assert [m["quantity"] for m in moved] == ["selected_ids"]


# ── the harness, end to end ──────────────────────────────────────────────────

def _run(*args, out: Path):
    return subprocess.run(
        [sys.executable, "scripts/eval_harness.py",
         "--arm-a", "ARM_A_ARCHIVED_2026-10-23",
         "--arm-b", "ARM_B_SYNTHETIC_INSTRUMENT_CHECK",
         "--k", "5", "--bootstrap", "200", "--out", str(out), *args],
        cwd=ROOT, capture_output=True, text=True)


def test_the_harness_writes_a_report_over_at_least_three_fixtures(tmp_path):
    out = tmp_path / "eval_report.json"
    result = _run(out=out)
    assert result.returncode == 0, result.stderr
    report = json.loads(out.read_text())
    assert report["N_fixtures"] >= 3
    assert report["k"] == 5
    assert report["arms"]["A"]["id"] != report["arms"]["B"]["id"]
    assert set(report["arms"]["A"]) >= {"prompt_bundle_sha", "models", "caps"}
    assert report["deterministic_invariance"]["passed"] is True
    for axis, block in report["axes"].items():
        assert block["arm_a"]["n_kers"] >= 3
        assert "delta_concordance" in block
        assert "sign_test" in block


def test_the_report_carries_per_axis_agreement_and_a_guarded_kappa(tmp_path):
    out = tmp_path / "eval_report.json"
    assert _run(out=out).returncode == 0
    report = json.loads(out.read_text())
    qu = report["axes"]["quantitative_understanding"]["arm_a"]
    assert qu["constant"] is True
    assert qu["fleiss"]["value"] is None
    assert "constant" in qu["fleiss"]["note"]
    # Biological plausibility abstained on one replicate of KER302, so the rated
    # counts per KER are 4, 5, 5, 5 and Fleiss's kappa is not defined on the
    # collection at all. It is returned as None with the reason, not as a number.
    bp = report["axes"]["biological_plausibility"]["arm_a"]
    assert bp["fleiss"]["value"] is None
    assert "equal number of ratings" in bp["fleiss"]["note"]
    assert bp["not_specified_rate"]["count"] == 1
    assert bp["pooled_concordance"]["point"] is not None


def test_fewer_than_three_fixtures_is_refused(tmp_path):
    only_one = tmp_path / "fixtures"
    only_one.mkdir()
    source = sorted(FIXTURES.glob("KER*.json"))[0]
    (only_one / source.name).write_text(source.read_text())
    result = _run("--fixtures", str(only_one), out=tmp_path / "r.json")
    assert result.returncode == 1
    assert "at least three" in result.stderr


def test_the_live_rater_refuses_without_a_provider_key(tmp_path, monkeypatch):
    """A harness that silently falls back to a stub publishes a stub's agreement."""
    import os

    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    result = subprocess.run(
        [sys.executable, "scripts/eval_harness.py",
         "--arm-a", "a", "--arm-b", "b", "--rater", "live",
         "--out", str(tmp_path / "r.json")],
        cwd=ROOT, capture_output=True, text=True, env=env)
    assert result.returncode != 0
    assert "needs a configured provider key" in result.stderr
