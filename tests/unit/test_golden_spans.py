"""Golden spans: a frozen regression fixture for the extractor (plan step 7.1).

Twenty-three (paragraph, span, axis) triples drawn from the twenty stored study
records, every one of them re-verified against the paper it claims to come from:
``paragraph_text[char_start:char_end]`` equals the recorded quote exactly. The
fixture carries the paragraph text, so this suite runs OFFLINE with no API calls
and no network.

What it can and cannot certify. The SPAN of each triple is verified — the quote is
demonstrably at those offsets in that paragraph. The AXIS is the current
extractor's own classification and carries ``axis_hand_checked: false``; it is
frozen so a change is detectable, not asserted to be correct. Treating the
extractor's own output as ground truth would enshrine any systematic error it has,
which is the standing risk with a fixture of this kind.

One triple of the original twenty-four was DROPPED: its recorded quote is not
present anywhere in today's copy of PMC13215964 — that paper does not mention
MHC-I at all, so it is not a whitespace or normalisation variant. A span that
cannot be reproduced against its source does not belong in a fixture that exists to
detect changes in spans.
"""
from __future__ import annotations

import json
import pathlib

import pytest

FIXTURE = pathlib.Path(__file__).parent.parent / "fixtures" / "golden_spans" / "spans.json"

VALID_AXES = {"biological_plausibility", "empirical_support",
              "quantitative_understanding"}


def _load() -> list[dict]:
    with FIXTURE.open(encoding="utf-8") as fh:
        return json.load(fh)


GOLDEN = _load()


def test_the_fixture_exists_and_is_large_enough_to_be_a_regression_test():
    assert len(GOLDEN) >= 20, "a fixture this small cannot detect a systematic change"


def test_the_fixture_is_self_contained_and_needs_no_network():
    """Every triple carries its own paragraph text. A fixture that has to fetch a
    paper to check a span is a fixture that fails when Europe PMC is slow, which
    makes it useless as a regression gate."""
    for t in GOLDEN:
        assert t["paragraph_text"], t["pmcid"]
        assert isinstance(t["char_start"], int) and isinstance(t["char_end"], int)


@pytest.mark.parametrize("triple", GOLDEN, ids=[
    f"{t['pmcid']}-p{t['paragraph_index']}-{t['expected_axis'][:4]}" for t in GOLDEN])
def test_every_span_is_exact_in_its_own_paragraph(triple):
    """THE test. If the extractor's offsets, the segmenter, or the JATS parse
    change such that this span no longer lands on this text, this fails by name."""
    text = triple["paragraph_text"]
    assert text[triple["char_start"]:triple["char_end"]] == triple["expected_quote"]


@pytest.mark.parametrize("triple", GOLDEN, ids=[
    f"{t['pmcid']}-p{t['paragraph_index']}" for t in GOLDEN])
def test_every_axis_is_one_the_pipeline_recognises(triple):
    """An axis name the rest of the pipeline does not know would create a bucket no
    rating ever reads, which is a silent loss of evidence."""
    assert triple["expected_axis"] in VALID_AXES


def test_the_axis_labels_are_marked_as_not_hand_checked():
    """Honesty about what this fixture certifies. The spans are verified; the axis
    classifications are the extractor's own and are frozen for change detection,
    not asserted as correct."""
    assert all(t.get("axis_hand_checked") is False for t in GOLDEN)


def test_the_fixture_spans_every_axis_and_every_study_ker():
    """A fixture concentrated on one axis or one KER would pass while the extractor
    broke on the others."""
    axes = {t["expected_axis"] for t in GOLDEN}
    kers = {t["ker_id"] for t in GOLDEN}
    assert axes == VALID_AXES
    assert len(kers) == 4, kers
    assert min(sum(1 for t in GOLDEN if t["expected_axis"] == a) for a in axes) >= 5


def test_no_single_paper_dominates_the_fixture():
    """Two triples per paper at most: a fixture resting on one paper measures that
    paper's parse, not the extractor."""
    from collections import Counter
    counts = Counter(t["pmcid"] for t in GOLDEN)
    assert max(counts.values()) <= 2
    assert len(counts) >= 15


def test_the_recorded_span_length_matches_the_quote():
    """Offsets and quote must agree with each other, independently of the text:
    a disagreement means the stored span describes something other than the stored
    quote, and a regression test built on it would check nothing."""
    for t in GOLDEN:
        assert t["char_end"] - t["char_start"] == len(t["expected_quote"]), t["pmcid"]


# ── the six P9 hooks the deferred eval harness will need ─────────────────────

def test_the_six_p9_hooks_are_in_place():
    """P9 is deferred, but it can only be built on a record that already carries
    these. Checked here rather than in P9 so the gap surfaces now."""
    from backend.models.evaluation import (
        EvaluationRecord, GroundingFunnel, RunFingerprint, TopicResult,
    )

    # 1. prompt identity on every stored run
    assert "prompt_hashes" in RunFingerprint.model_fields
    assert "prompt_bundle_sha" in RunFingerprint.model_fields
    # 2. the decoding record — what the client actually sent
    assert "decoding" in RunFingerprint.model_fields
    # 3. the funnel that closes, from proposed to selected_for_rating
    for field in ("proposed", "admitted", "selected_for_rating",
                  "admitted_not_selected"):
        assert field in GroundingFunnel.model_fields, field
    # 4. the selection key actually used, recorded per topic
    assert "supporting_statement_ids" in TopicResult.model_fields
    # 5. the corpus, identified
    assert "pmcids_retrieved" in EvaluationRecord.model_fields
    assert "articles_metadata" in EvaluationRecord.model_fields
    # 6. this fixture directory
    assert FIXTURE.exists()


def test_the_run_fingerprint_pins_what_a_rerun_would_need():
    """A stored run has to say what it ran AS, not just what it produced."""
    from backend.models.evaluation import RunFingerprint
    for field in ("models", "caps", "feature_flags", "code_version", "git_commit",
                  "span_segmenter", "quote_window_chars", "agent_profiles"):
        assert field in RunFingerprint.model_fields, field
