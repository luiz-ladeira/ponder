"""The failure ledger: no failure may masquerade as a finding (plan step 1.2).

Each test corresponds to a conflation the 20-run study found in the records.
"""

from __future__ import annotations

import json

import pytest

from backend.assessment.failure_ledger import (
    build_unread_papers, classify, completeness_sentence, compute_completeness,
    failure_counts, record_failure,
)
from backend.llm_provider import LLMCallExhausted, LLMProviderError, LLMTransientError


class _Rec:
    """The slice of an EvaluationRecord the ledger touches."""

    def __init__(self, **kw):
        self.failures = []
        self.unread_papers = []
        self.completeness = None
        self.pmcids_retrieved = kw.get("pmcids_retrieved", [])
        self.prisma_counts = kw.get("prisma_counts", {})
        self.articles_metadata = kw.get("articles_metadata", [])
        self.statements = kw.get("statements", [])


# ── classification ───────────────────────────────────────────────────────────

def test_rate_limit_is_distinguished_from_an_upstream_error():
    """68 of 70 paper-level failures in the study were 429s. 'The run asked too
    fast' is a statement about the run; a 500 is a statement about the record.
    Conflating them is what let both be read as absent literature."""
    assert classify(LLMTransientError("429 rate_limit_error")) == "rate_limited"
    assert classify(LLMTransientError("503 UNAVAILABLE")) == "upstream_error"
    assert classify(None, status=429) == "rate_limited"
    assert classify(None, status=500) == "unrenderable"
    assert classify(None, status=404) == "no_fulltext"


def test_exhausted_call_keeps_the_underlying_cause():
    """An exhausted retry must not flatten to 'upstream_error': the cause decides
    whether the fix is to slow down or to stop asking for that paper."""
    exc = LLMCallExhausted("gave up", attempts=4,
                           last_error=LLMTransientError("429 rate_limit_error"))
    assert classify(exc) == "rate_limited"


def test_unparseable_and_truncated_are_separate_kinds():
    assert classify(json.JSONDecodeError("Expecting value", "", 0)) == "unparseable"
    assert classify(RuntimeError("stopped at MAX_TOKENS")) == "truncated"


def test_an_unclassifiable_error_keeps_its_exception_name():
    rec = _Rec()
    entry = record_failure(rec, stage="extraction", target="PMC1", exc=KeyError("statements"))
    assert entry.kind == "error"
    assert entry.exception_class == "KeyError"


def test_record_failure_captures_the_attempt_count():
    rec = _Rec()
    exc = LLMCallExhausted("x", attempts=4, last_error=LLMTransientError("429"))
    entry = record_failure(rec, stage="extraction", target="PMC9", exc=exc)
    assert entry.attempts == 4
    assert failure_counts(rec) == {"rate_limited": 1}


# ── the unread list ──────────────────────────────────────────────────────────

def test_unread_list_carries_enough_detail_to_judge_by_hand():
    """A count of unread papers cannot be judged; a title can."""
    rec = _Rec(
        pmcids_retrieved=[],
        articles_metadata=[{"pmcid": "PMC1", "title": "AhR dimerisation kinetics",
                            "journal": "Tox Sci", "year": "2021"}],
    )
    record_failure(rec, stage="fulltext", target="PMC1", kind="unrenderable",
                   message="HTTP 500")
    unread = build_unread_papers(rec, queued_pmcids=["PMC1"])
    assert len(unread) == 1
    u = unread[0]
    assert (u.pmcid, u.kind) == ("PMC1", "unrenderable")
    assert u.title == "AhR dimerisation kinetics" and u.journal == "Tox Sci" and u.year == "2021"
    assert u.url.endswith("PMC1")


def test_a_paper_that_was_read_and_proposed_nothing_is_not_called_unread():
    """The opposite conflation: a genuine finding about a paper must not be
    reported as a failure of the run."""
    rec = _Rec(pmcids_retrieved=["PMC1", "PMC2"])
    unread = build_unread_papers(rec, queued_pmcids=["PMC1", "PMC2"])
    assert unread == []


def test_never_requested_papers_are_marked_as_such():
    """The walk stops once the full-text target is met; those papers were not
    lost, they were never asked for."""
    rec = _Rec(pmcids_retrieved=["PMC1"])
    unread = build_unread_papers(rec, queued_pmcids=["PMC1", "PMC2", "PMC3"])
    assert {u.pmcid: u.kind for u in unread} == {"PMC2": "not_requested", "PMC3": "not_requested"}


def test_an_indexed_paper_whose_extraction_failed_is_unread():
    """This is the case that masqueraded as absent literature: the body was read,
    the extraction call died, and the record said the paper proposed nothing."""
    rec = _Rec(pmcids_retrieved=["PMC1"])
    record_failure(rec, stage="extraction", target="PMC1",
                   exc=LLMTransientError("429 rate_limit_error"))
    unread = build_unread_papers(rec, queued_pmcids=["PMC1"])
    assert [(u.pmcid, u.kind) for u in unread] == [("PMC1", "rate_limited")]


# ── completeness ─────────────────────────────────────────────────────────────

def test_partial_is_set_above_the_threshold_and_not_below():
    rec = _Rec(pmcids_retrieved=[f"PMC{i}" for i in range(57)])
    comp = compute_completeness(rec, queued=60, threshold_fraction=0.05)
    assert comp.unread == 3
    assert comp.fraction_unread == pytest.approx(0.05)
    assert comp.partial is False          # 5% is not ABOVE the 5% threshold

    rec2 = _Rec(pmcids_retrieved=[f"PMC{i}" for i in range(54)])
    comp2 = compute_completeness(rec2, queued=60, threshold_fraction=0.05)
    assert comp2.unread == 6 and comp2.partial is True


def test_accept_as_complete_survives_a_recount():
    """An acceptance recorded earlier must not be silently revoked when the
    completeness figure is recomputed."""
    from datetime import datetime, timezone
    rec = _Rec(pmcids_retrieved=[f"PMC{i}" for i in range(50)])
    compute_completeness(rec, queued=60, threshold_fraction=0.05)
    assert rec.completeness.partial is True
    rec.completeness.accepted_as_complete_by = "admin@ponder.test"
    rec.completeness.accepted_as_complete_at = datetime.now(timezone.utc)
    comp = compute_completeness(rec, queued=60, threshold_fraction=0.05)
    assert comp.partial is False
    assert comp.accepted_as_complete_by == "admin@ponder.test"
    assert comp.unread == 10              # the papers are still counted, just not blocking


def test_completeness_sentence_names_causes_never_some():
    rec = _Rec(pmcids_retrieved=[f"PMC{i}" for i in range(57)])
    record_failure(rec, stage="fulltext", target="PMCa", kind="unrenderable", message="500")
    record_failure(rec, stage="extraction", target="PMCb",
                   exc=LLMTransientError("429 rate_limit_error"))
    compute_completeness(rec, queued=60, threshold_fraction=0.05)
    s = completeness_sentence(rec)
    assert "57 of 60" in s
    assert "rate limited" in s and "unrenderable" in s
    assert "some" not in s.lower()


def test_sentence_reports_an_override_with_who_made_it():
    from datetime import datetime, timezone
    rec = _Rec(pmcids_retrieved=[f"PMC{i}" for i in range(50)])
    compute_completeness(rec, queued=60)
    rec.completeness.accepted_as_complete_by = "a.reviewer"
    rec.completeness.accepted_as_complete_at = datetime.now(timezone.utc)
    rec.completeness.accepted_as_complete_note = "remaining papers are off-topic"
    compute_completeness(rec, queued=60)
    s = completeness_sentence(rec)
    assert "authorised reviewer" in s and "off-topic" in s   # step 5: no person in the sentence
