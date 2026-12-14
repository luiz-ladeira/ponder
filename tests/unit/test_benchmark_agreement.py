"""ST-02 and ST-03. The agreement block, the clustering refusal, and the ceiling.

The synthetic tables here have answers computed by hand from the definitions, so
the module is checked against arithmetic rather than against itself.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.benchmark.agreement import (
    Grading, agreement_block, bowker_symmetry, gwet_ac2, krippendorff_alpha,
    raw_agreement, weighted_kappa,
)

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = Path("data/aop-wiki-snapshot.xml")


def _two_rater(pairs, cluster=None):
    out = []
    for i, (a, b) in enumerate(pairs):
        item = f"i{i}"
        out.append(Grading(item=item, rater="reference", level=a,
                           cluster=(cluster or item)))
        out.append(Grading(item=item, rater="ponder", level=b,
                           cluster=(cluster or item)))
    return out


# ── the coefficients, against hand arithmetic ────────────────────────────────

def test_perfect_agreement_gives_raw_one_and_kappa_one():
    g = _two_rater([("High", "High"), ("Low", "Low"), ("Moderate", "Moderate")])
    assert raw_agreement(g) == 1.0
    assert weighted_kappa(g) == 1.0


def test_a_constant_column_makes_the_coefficient_undefined_not_one():
    """Both raters answer Low everywhere: expected disagreement is 0, so 0/0."""
    g = _two_rater([("Low", "Low")] * 5)
    assert raw_agreement(g) == 1.0
    assert weighted_kappa(g) is None


def test_kappa_is_identical_with_and_without_not_specified_rows():
    """ST-02's acceptance. Not Specified has no ordinal position, so it is out."""
    base = [("High", "High"), ("Moderate", "Low"), ("Low", "Low"),
            ("High", "Moderate")]
    with_ns = base + [("Not Specified", "Low"), ("High", "Not Specified")]
    assert weighted_kappa(_two_rater(with_ns)) == weighted_kappa(_two_rater(base))
    assert krippendorff_alpha(_two_rater(with_ns)) == krippendorff_alpha(
        _two_rater(base))


def test_the_not_specified_rate_is_reported_separately():
    block = agreement_block(
        _two_rater([("High", "High"), ("Not Specified", "Low")]),
        rater_a="reference", rater_b="ponder", b=200)
    assert block.not_specified["count"] == 1
    assert block.not_specified["n"] == 4
    assert any("no ordinal position" in n for n in block.notes)


def test_a_degenerate_rater_is_named_even_where_the_coefficients_look_fine():
    """ST-09: a constant rater scores moderately on AC2 and carries no information."""
    pairs = [("High", "Low"), ("Moderate", "Low"), ("Low", "Low"),
             ("Moderate", "Low"), ("High", "Low")]
    block = agreement_block(_two_rater(pairs), rater_a="reference",
                            rater_b="ponder", b=200)
    assert block.degenerate_rater == ["ponder"]
    assert gwet_ac2(_two_rater(pairs)) is not None
    assert any("constant rater carries no information" in n for n in block.notes)


def test_the_signed_difference_shows_a_direction_a_coefficient_cannot():
    block = agreement_block(
        _two_rater([("Low", "Moderate"), ("Moderate", "High"), ("Low", "Moderate")]),
        rater_a="reference", rater_b="ponder", b=200)
    assert block.mean_signed_difference == pytest.approx(1.0)
    assert block.raw_agreement == 0.0


def test_bowker_is_defined_only_where_the_table_is_asymmetric():
    symmetric = _two_rater([("High", "Low"), ("Low", "High")])
    assert bowker_symmetry(symmetric, rater_a="reference",
                           rater_b="ponder")["statistic"] == pytest.approx(0.0)


# ── the clustering refusal ───────────────────────────────────────────────────

def _table(tmp_path, rows) -> Path:
    path = tmp_path / "bench.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["aop_id", "ker_id", "field",
                                                "reference_level", "ponder_level"])
        writer.writeheader()
        writer.writerows(rows)
    return path


def _row(aop, ker, ref, pon):
    return {"aop_id": aop, "ker_id": ker, "field": "evidence",
            "reference_level": ref, "ponder_level": pon}


def _run(*args):
    return subprocess.run([sys.executable, "scripts/benchmark_agreement.py", *args],
                          cwd=ROOT, capture_output=True, text=True)


def test_a_repeated_ker_without_cluster_adjustment_is_refused(tmp_path):
    """ST-02's acceptance. The same KER graded by two AOPs is one cluster."""
    table = _table(tmp_path, [_row("1", "302", "High", "High"),
                              _row("2", "302", "Moderate", "High"),
                              _row("3", "31", "Low", "Low")])
    result = _run("--field", "evidence", "--table", str(table), "--no-cluster")
    assert result.returncode == 1
    assert "not cluster-adjusted" in result.stderr
    assert "302" in result.stderr


def test_the_same_table_runs_when_the_variance_is_cluster_adjusted(tmp_path):
    table = _table(tmp_path, [_row("1", "302", "High", "High"),
                              _row("2", "302", "Moderate", "High"),
                              _row("3", "31", "Low", "Low"),
                              _row("4", "972", "Moderate", "Moderate")])
    result = _run("--field", "evidence", "--table", str(table),
                  "--out", str(tmp_path / "out.json"), "--bootstrap", "200")
    assert result.returncode == 0, result.stderr
    payload = json.loads((tmp_path / "out.json").read_text())
    assert payload["cluster"] == "key event relationship id"
    assert payload["block"]["n_clusters"] == 3
    assert "convenience quantity" in payload["construct_note"]


def test_a_prose_only_field_is_refused_with_the_reason(tmp_path):
    table = _table(tmp_path, [_row("1", "302", "High", "High")])
    result = _run("--field", "biological_plausibility", "--table", str(table))
    assert result.returncode == 1
    assert "human arm" in result.stderr


def test_a_missing_analysis_plan_is_refused(tmp_path):
    table = _table(tmp_path, [_row("1", "302", "High", "High")])
    result = _run("--field", "evidence", "--table", str(table),
                  "--plan", str(tmp_path / "absent.md"))
    assert result.returncode == 1
    assert "pre-registration" in result.stderr


def test_the_criterion_fails_closed_on_a_degenerate_rater(tmp_path):
    table = _table(tmp_path, [_row(str(i), f"k{i}", lv, "Low")
                              for i, lv in enumerate(
                                  ["High", "Moderate", "Low", "High", "Moderate"])])
    result = _run("--field", "evidence", "--table", str(table),
                  "--criterion-lower-bound", "0.40", "--bootstrap", "200",
                  "--out", str(tmp_path / "out.json"))
    assert result.returncode == 1
    payload = json.loads((tmp_path / "out.json").read_text())
    assert payload["criterion"]["passed"] is False
    assert any("Marginal clause" in w for w in payload["criterion"]["why"])


# ── ST-03, the ceiling ───────────────────────────────────────────────────────

@pytest.mark.skipif(not (ROOT / SNAPSHOT).exists(),
                    reason="pinned AOP-Wiki snapshot not present")
def test_reference_consistency_regenerates_identically(tmp_path):
    out = tmp_path / "reference_consistency.json"
    first = subprocess.run(
        [sys.executable, "scripts/reference_consistency.py", "--out", str(out)],
        cwd=ROOT, capture_output=True, text=True)
    assert first.returncode == 0, first.stderr
    payload = json.loads(out.read_text())
    assert payload["fields"]["evidence"]["n_kers_graded_more_than_once"] > 0
    assert len(payload["readings"]) == 3
    check = subprocess.run(
        [sys.executable, "scripts/reference_consistency.py", "--out", str(out),
         "--check"], cwd=ROOT, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr


@pytest.mark.skipif(not (ROOT / "docs/benchmark/reference_consistency.json").exists(),
                    reason="committed ceiling file absent")
def test_the_committed_ceiling_carries_its_snapshot_and_both_readings():
    payload = json.loads(
        (ROOT / "docs/benchmark/reference_consistency.json").read_text())
    assert len(payload["snapshot"]["sha256"]) == 64
    assert payload["snapshot"]["release"]
    joined = " ".join(payload["readings"])
    assert "inflates" in joined and "deflates" in joined
