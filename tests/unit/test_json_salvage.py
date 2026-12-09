"""JSON salvage: a readable reply must not be discarded on a technicality.

Each test names the loss it prevents, measured in the 20-run study.
"""

from __future__ import annotations

import json

import pytest

from backend.assessment.json_salvage import finish_reason_of, parse_json_payload


def test_clean_json_is_parsed_unchanged():
    r = parse_json_payload('{"rating": "High", "narrative": "ok"}')
    assert r.kind == "clean" and r.payload["rating"] == "High"
    assert r.note == "" and r.lost_tail is False


def test_literal_newlines_in_a_string_are_recovered():
    """THE defect: strict JSON forbids a raw newline inside a string, but the
    prompts ask for multi-paragraph prose inside a JSON string. 10 of the 20 study
    runs carried a 23-33 word templated KER description for exactly this reason,
    while the other 10 carried 377-556 words of real prose."""
    prose = "First paragraph.\n\nSecond paragraph with a tab\there."
    raw = json.dumps({"narrative": prose})
    # un-escape the control characters, as a model emitting real prose does
    raw = raw.replace("\\n", "\n").replace("\\t", "\t")
    with pytest.raises(ValueError):
        json.loads(raw)                      # strict parser rejects it outright
    r = parse_json_payload(raw)
    assert r.kind == "control_chars"
    assert r.payload["narrative"] == prose   # nothing discarded
    assert "strict=False" in r.note


def test_markdown_fence_is_stripped():
    r = parse_json_payload('```json\n{"a": 1}\n```')
    assert r.kind == "fenced" and r.payload == {"a": 1}


def test_truncated_statement_array_keeps_the_valid_prefix():
    """40 of 45 statements are worth more than zero. The old parser returned []."""
    raw = '{"statements": [{"claim": "a"}, {"claim": "b"}, {"claim": "c'
    r = parse_json_payload(raw, list_key="statements", finish_reason="MAX_TOKENS")
    assert r.kind == "truncated"
    assert r.recovered == 2
    assert [s["claim"] for s in r.payload["statements"]] == ["a", "b"]
    assert r.lost_tail is True


def test_a_truncated_count_is_described_as_a_floor():
    """A salvaged count must never read as a total."""
    raw = '{"statements": [{"claim": "a"}, {"claim": "b'
    r = parse_json_payload(raw, list_key="statements", finish_reason="MAX_TOKENS")
    assert "floor, not a total" in r.note
    assert "output-token ceiling" in r.note


def test_truncation_without_a_stop_reason_is_still_salvaged():
    raw = '{"records": [{"n": 1}, {"n": 2}, {"n"'
    r = parse_json_payload(raw, list_key="records")
    assert r.recovered == 2 and r.lost_tail is True
    assert "ended mid-value" in r.note


def test_empty_reply_at_the_ceiling_is_reported_as_truncated_not_unparseable():
    """The distinction matters: one says raise the budget, the other says fix the
    prompt."""
    assert parse_json_payload("", finish_reason="MAX_TOKENS").kind == "truncated"
    assert parse_json_payload("").kind == "unparseable"


def test_unrecoverable_reply_reports_that_nothing_was_recovered():
    r = parse_json_payload("I cannot answer that.", list_key="statements")
    assert r.kind == "unparseable"
    assert r.payload == {} and not r
    assert "nothing could be recovered" in r.note


def test_finish_reason_survives_a_response_with_no_candidates():
    class _Empty:
        candidates: list = []

    class _One:
        class _C:
            finish_reason = "MAX_TOKENS"
        candidates = [_C()]

    assert finish_reason_of(_Empty()) is None
    assert finish_reason_of(object()) is None
    assert finish_reason_of(_One()) == "MAX_TOKENS"


def test_salvage_result_is_falsey_when_empty():
    assert not parse_json_payload("")
    assert parse_json_payload('{"a": 1}')


# ── the call sites ───────────────────────────────────────────────────────────

def test_extraction_calls_ask_for_more_than_the_provider_floor():
    """8192 never meant anything: the provider floors max_tokens at 16384. A whole
    paper's statements have to fit one reply, and a paper can yield 12."""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    for rel in ("backend/assessment/assessor.py", "backend/assessment/study_extractor.py"):
        text = (root / rel).read_text(encoding="utf-8")
        budgets = [int(m) for m in re.findall(r"max_output_tokens=(\d+)", text)]
        assert budgets, f"no max_output_tokens found in {rel}"
        assert max(budgets) >= 32768, f"{rel} extraction budget is only {max(budgets)}"


def test_no_call_site_parses_a_reply_with_bare_strict_json():
    """Every JSON reply goes through the salvage path; a bare json.loads on a model
    reply is the bug this step exists to remove."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    offenders = []
    for rel in ("backend/assessment/topic_engine.py", "backend/assessment/verdict_engine.py",
                "backend/assessment/assessor.py", "backend/assessment/study_extractor.py"):
        for i, line in enumerate((root / rel).read_text(encoding="utf-8").splitlines(), 1):
            if "json.loads(" in line and "strict=False" not in line and "resp" in line:
                offenders.append(f"{rel}:{i}")
    assert offenders == [], f"strict json.loads on a model reply at: {offenders}"
