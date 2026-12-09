"""The two conditional second reads (plan step 4.2).

Both are driven by the FIRST read's own output rather than by a fixed slice of the
corpus: the concordance re-read fires only where both key events were measured, and
the missed pass only where the dossier proposed nothing. What they jointly buy is
the PRISMA accounting the Handbook asks for — every paper read ends in exactly one
bucket, where "silent" used to be an invisible residue.
"""
from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

from backend.assessment.assessor import KERAssessor
from backend.models import (
    EvaluationRecord, KERDetailLevel, KERStructure, KeyEventStructure,
    PassageSpan, StudyEvidenceRecord,
)
from backend.retrieval.jats import Paragraph


def _para(pmcid, idx, text):
    return Paragraph(pmcid=pmcid, section_xpath="body/sec[1]", section_title="Methods",
                     paragraph_index=idx, text=text, unit_kind="paragraph")


def _record():
    return EvaluationRecord(
        id="e1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="KEup", short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", title="KEdown", short_name="d", description=""),
    )


def _study(pmcid="PMC1", species="Rattus norvegicus", **kw):
    return StudyEvidenceRecord(id="s1", evaluation_id="e1", pmcid=pmcid,
                               species=species, **kw)


def _agent(paras):
    """A real KERAssessor with only the passage store populated.

    ``object.__new__`` skips the constructor (which wants an LLM client and
    settings) while keeping every class attribute, so the merge under test is the
    production method rather than a stand-in with the same name.
    """
    agent = object.__new__(KERAssessor)
    agent._ps = SimpleNamespace(_paragraphs=paras)
    return agent


# ── concordance re-read ──────────────────────────────────────────────────────

def test_only_papers_measuring_both_events_are_re_read():
    """A record with one arm cannot carry concordance, so re-reading its paper for
    concordance asks a question the data cannot answer.

    Measured is not affected: a study that measured the downstream event and found
    no change is still evidence about this relationship, and must stay in the
    population. A bare False with no measurement beside it is indistinguishable from
    an event nobody looked at, and must not.
    """
    both = _study(pmcid="PMC1", up_effect=True, dn_effect=True)
    up_only = _study(pmcid="PMC2", up_effect=True, dn_effect=False)
    measured_negative = _study(pmcid="PMC3", up_effect=True, dn_effect=False,
                               dn_incidence="0/10")
    assert KERAssessor._both_arms(both) is True
    assert KERAssessor._both_arms(up_only) is False
    assert KERAssessor._both_arms(measured_negative) is True


def test_the_re_read_fills_nulls_and_never_overwrites_a_verified_value():
    paras = [_para("PMC1", 0, "Rats dosed at 0.5 mg/kg; response seen at 24 h.")]
    rec = _record()
    span = PassageSpan(pmcid="PMC1", section_xpath="body/sec[1]", paragraph_index=0,
                       char_start=0, char_end=4, verbatim_quote="Rats")
    rec.study_records = [_study(up_effect=True, dn_effect=True,
                                up_dose="FIRST READ", up_dose_span=span)]
    payload = {"records": [{
        "species": "Rattus norvegicus", "same_experiment": True,
        # already verified by the first read → must be kept
        "up_dose": {"value": "0.5 mg/kg", "paragraph_index": 0, "sentence_index": 0},
        # null on the record → filled
        "dn_time": {"value": "24 h", "paragraph_index": 0, "sentence_index": 0},
        "dose_concordance": "one dose only",
    }]}
    out = KERAssessor._merge_concordance(_agent(paras), rec, "PMC1", payload)

    r = rec.study_records[0]
    assert r.up_dose == "FIRST READ"          # not overwritten
    assert r.dn_time == "24 h" and r.dn_time_span is not None
    assert r.dose_concordance == "one dose only"
    assert out["fields"] == 1 and out["records"] == 1


def test_a_value_the_re_read_cannot_ground_is_not_written():
    paras = [_para("PMC1", 0, "Rats dosed at 0.5 mg/kg.")]
    rec = _record()
    rec.study_records = [_study(up_effect=True, dn_effect=True)]
    payload = {"records": [{"species": "Rattus norvegicus",
                            "dn_time": {"value": "99 h", "paragraph_index": 0,
                                        "sentence_index": 0}}]}
    out = KERAssessor._merge_concordance(_agent(paras), rec, "PMC1", payload)
    assert rec.study_records[0].dn_time is None
    assert out["fields"] == 0


def test_separate_experiments_is_recorded_as_a_finding_not_a_gap():
    """Two arms in different cohorts do not establish a relationship between them,
    and the record has to say which it is."""
    paras = [_para("PMC1", 0, "Rats dosed at 0.5 mg/kg.")]
    rec = _record()
    rec.study_records = [_study(up_effect=True, dn_effect=True)]
    out = KERAssessor._merge_concordance(
        _agent(paras), rec, "PMC1",
        {"records": [{"species": "Rattus norvegicus", "same_experiment": False}]})
    assert out["separate_experiments"] == 1

    from backend.assessment.study_extractor import format_study_records
    rec.study_records[0].same_experiment = False
    assert "SEPARATE experiments" in format_study_records(rec.study_records)


# ── the contracts of the two prompts ─────────────────────────────────────────

def test_the_missed_pass_offers_the_explicit_negative_first():
    """A second read asked to find something will find something. The exit that
    keeps this pass honest is the confirmed negative, and it is offered as a
    first-class answer rather than a failure mode."""
    from backend.assessment import prompts
    p = prompts.build_missed_pass_prompt(
        up="U", dn="D", ker_id="1", ker_description="", pmcid="PMC1",
        paper_body="[§0 | x | M] (s0) A.", truncated=False, citation=None)
    assert "nothing_found_confirmed" in p
    assert "EITHER confirm that" in p
    assert "Never both." in p
    sysmsg = prompts.MISSED_PASS_SYSTEM
    assert "CORRECT and expected" in sysmsg
    assert "not manufacture" in sysmsg


def test_the_concordance_prompt_asks_for_one_experiment_not_the_paper():
    from backend.assessment import prompts
    p = prompts.build_concordance_reread_prompt(
        up="U", dn="D", ker_id="1", pmcid="PMC1",
        paper_body="[§0 | x | M] (s0) A.", truncated=False, citation=None,
        recorded="- [PMC1] rat: KEup(affected=True)")
    assert "one cohort, one" in p and "not the paper as a whole" in p
    assert "same_experiment=false" in p
    assert "ALREADY RECORDED FROM THIS PAPER" in p      # told what is on file
    assert "- [PMC1] rat: KEup(affected=True)" in p


# ── PRISMA accounting ────────────────────────────────────────────────────────

def test_every_paper_read_lands_in_exactly_one_bucket():
    """The acceptance criterion for this step, read off the source: a paper is
    contributing, confirmed empty, failed-unread, or unaccounted — and the last one
    is a number a reader can see rather than a silence."""
    import inspect
    src = inspect.getsource(KERAssessor)
    for key in ("papers_read", "papers_contributing",
                "papers_nothing_found_confirmed", "papers_failed_unread",
                "papers_unaccounted"):
        assert f'prisma_counts["{key}"]' in src, key
    # a failed paper is never counted as silent: it was not read at all
    assert 'outcomes[pmcid] = "failed"' in src
    assert 'outcomes[pmcid] = "contributed" if accepted_here else "silent"' in src


def test_a_reply_claiming_both_outcomes_is_not_resolved_by_preference():
    """nothing_found_confirmed is honoured only when the reply also proposed
    nothing. An incoherent reply stays unaccounted rather than being read in
    whichever direction is convenient."""
    import inspect
    src = inspect.getsource(KERAssessor._missed_pass)
    assert 'payload.get("nothing_found_confirmed") and not items' in src
