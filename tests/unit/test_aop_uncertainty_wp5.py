"""WP5 of the uncertainty-statements plan: AOP-level uncertainty (items 13-19, decision C)."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agent import aop_orchestrator as orch
from backend.agent.aop_synthesis import AopSynthesisAgent
from backend.assessment import aop_prompts as P
from backend.assessment.essentiality import EssentialityCall, assess_essentiality
from backend.models.aop import KeEssentialityEvidence
from backend.models.evaluation import TopicResult
from backend.models.xsd_types import ConfidenceLevel
from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop
from tests.unit.test_aop_layer import _child_record

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def record():
    snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
    return orch.build_record_from_structure(fetch_aop("42", snap), snapshot=snap)


def _children(record, specs):
    """specs: {ker_id: dict(bp=, emp=, qu=)}; links are pointed at the children."""
    out = {}
    for link in record.ker_links:
        kw = specs[link.ker_id]
        child = _child_record(link.ker_id, record.ke(link.upstream_ke_id),
                              record.ke(link.downstream_ke_id), **kw)
        link.evaluation_id = child.id
        out[child.id] = child
    return out


class _Recorder:
    def __init__(self, payload=None):
        self.prompts: dict[str, str] = {}
        self.payload = payload or {"claims": [], "uncertainties": "MODEL TEXT"}

    def __call__(self, prompt):
        for marker in ("Overall Assessment of the AOP", "Domain of Applicability",
                       "Weight of Evidence Summary", "Known Modulating Factors",
                       "Quantitative Considerations", "Potential Applications"):
            if f"## Section: {marker}" in prompt:
                self.prompts[marker] = prompt
        return dict(self.payload)


# ── 13: essentiality ──────────────────────────────────────────────────────────

def _rows(record, with_data=1):
    ids = [ke.id for ke in record.key_events]
    return [KeEssentialityEvidence(ke_id=i, ke_title=f"KE {i}", study_type="knock-out",
                                   what_was_manipulated="x", observed_impact="y",
                                   statement_ids=["s"]) for i in ids[:with_data]]


def test_essentiality_floor_has_no_publication_bias_sentence(record):
    ess = assess_essentiality(
        record, collector=lambda r: _rows(record),
        rater=lambda rub, rows: EssentialityCall(ConfidenceLevel.LOW, "r", ""))
    low = ess.uncertainties.lower()
    for banned in ("published", "publication", "open access"):
        assert banned not in low
    # "none found", with counts
    assert "none found" in low or "no retrieved study" in low
    assert "1 of 3" in ess.uncertainties


def test_essentiality_prompt_allows_none_found_with_counts():
    p = P.build_aop_essentiality_rating_prompt("<table>")
    assert "Do not write 'none'" not in p
    assert "none found" in p and "count" in p.lower()


# ── 14, 19: no uncertainties asked ────────────────────────────────────────────

def test_overall_and_applications_prompts_ask_for_no_uncertainties():
    assert '"uncertainties"' not in P.build_aop_overall_description_prompt("t", "x", "d")
    assert '"uncertainties"' not in P.build_aop_potential_applications_prompt("t", "w")


def test_other_prompts_allow_empty_uncertainties():
    p = P.build_aop_modulating_factors_prompt("t", "m")
    assert '"uncertainties"' in p and "empty" in p.lower()


def test_agent_drops_model_uncertainties_where_none_are_asked(record):
    rec = _Recorder()
    out = AopSynthesisAgent(rec).compose(record, {})
    assert out["aop_overall_description"].uncertainties == ""
    assert out["potential_applications"].uncertainties == ""
    assert out["aop_known_modulating_factors"].uncertainties == "MODEL TEXT"


# ── 15: domain coverage ───────────────────────────────────────────────────────

def test_domain_prompt_names_kers_lacking_taxon_or_life_stage_evidence(record):
    ch = _children(record, {"1688": {}, "1689": {}})
    first = next(iter(ch.values()))
    first.topic_results = {
        "taxonomic_applicability": TopicResult(topic_key="taxonomic_applicability",
                                               kind="applicability", narrative="human",
                                               table_rows=[{"taxon": "human"}]),
        "life_stage_applicability": TopicResult(topic_key="life_stage_applicability",
                                                kind="applicability", no_evidence=True),
    }
    rec = _Recorder()
    AopSynthesisAgent(rec).compose(record, ch)
    p = rec.prompts["Domain of Applicability"]
    assert "Coverage" in p
    assert "KER 1688" in p and "life stage" in p.lower()
    assert "KER 1689" in p and "taxonomic" in p.lower()


# ── 16: weight of evidence ────────────────────────────────────────────────────

def test_woe_gives_counts_not_specified_and_weakest_ker_and_no_dominant_item(record):
    ch = _children(record, {"1688": dict(bp="High", emp="Low", qu="Not Specified"),
                            "1689": dict(bp="Moderate", emp="Moderate", qu="Low")})
    rec = _Recorder()
    out = AopSynthesisAgent(rec).compose(record, ch)
    p = rec.prompts["Weight of Evidence Summary"]
    assert "dominant" not in p.lower()
    assert "publication" not in p.lower()
    tr = out["aop_weight_of_evidence"]
    u = tr.uncertainties
    assert "empirical support" in u and "Low 1" in u and "Moderate 1" in u
    assert "Not Specified, total across the three considerations: 1" in u
    assert "weakest" in u.lower() and "1688" in u
    assert "dominant" not in u.lower()
    assert tr.rating is None
    assert tr.extra["rating_counts"]["empirical_support"]["Low"] == 1
    assert tr.extra["weakest_kers"] == ["1688"]
    # the same facts are given to the model
    assert "1688" in p and "Not Specified" in p


def test_woe_counts_unassessed_relationships_apart(record):
    ch = _children(record, {"1688": dict(), "1689": dict()})
    ch.pop(next(iter(ch)))        # one child is missing from the store
    out = AopSynthesisAgent(_Recorder()).compose(record, ch)
    assert "1 of 2 relationships not assessed" in out["aop_weight_of_evidence"].uncertainties


# ── 18: quantitative ──────────────────────────────────────────────────────────

def test_quantitative_prompt_counts_kers_that_supply_numbers(record):
    from backend.models.evaluation import QuantitativeFinding
    ch = _children(record, {"1688": {}, "1689": {}})
    first = next(iter(ch.values()))
    first.quantitative_findings = [QuantitativeFinding.model_construct()]
    rec = _Recorder()
    AopSynthesisAgent(rec).compose(record, ch)
    assert "1 of 2 relationships supply quantitative inputs" in \
        rec.prompts["Quantitative Considerations"]


def _summary(record, specs, mutate=None):
    ch = _children(record, specs)
    if mutate:
        mutate(list(ch.values()))
    from backend.agent.aop_synthesis import rating_summary
    return rating_summary(record, ch)


def test_failed_calls_are_not_findings_and_never_weakest(record):
    def fail(kids):
        c = kids[0].tailored_bh.biological_plausibility
        c.rating, c.abstention_kind = ConfidenceLevel("Not Specified"), "call_failed"
        c = kids[0].tailored_bh.empirical_support
        c.rating, c.abstention_kind = ConfidenceLevel("Not Specified"), "unparseable"
    out = _summary(record, {"1688": dict(bp="High", emp="High"),
                            "1689": dict(bp="Moderate", emp="Moderate")}, fail)
    assert out["counts"]["biological_plausibility"]["Not Specified"] == 0
    assert out["weakest"] == ["1689"]
    assert "2 rating(s) did not complete" in out["text"]


def test_weakest_ignores_not_specified_and_quantitative(record):
    out = _summary(record, {"1688": dict(bp="High", emp="High", qu="Not Specified"),
                            "1689": dict(bp="Low", emp="High", qu="High")})
    assert out["weakest"] == ["1689"]


def test_missing_quantitative_axis_counts_as_not_specified(record):
    def drop(kids):
        kids[0].tailored_bh.quantitative_understanding = None
    out = _summary(record, {"1688": {}, "1689": {}}, drop)
    assert out["counts"]["quantitative_understanding"]["Not Specified"] == 1


def test_no_ker_links_gives_not_assessed_text(record):
    from backend.agent.aop_synthesis import rating_summary
    record.ker_links = []
    assert "not assessed" in rating_summary(record, {})["text"]


def test_tie_for_weakest_lists_every_tied_ker(record):
    out = _summary(record, {"1688": dict(bp="Low", emp="High"),
                            "1689": dict(bp="High", emp="Low")})
    assert sorted(out["weakest"]) == ["1688", "1689"]
    assert "KER 1688" in out["text"] and "KER 1689" in out["text"]


def test_failed_woe_call_keeps_failure_text_not_counts(record):
    ch = _children(record, {"1688": dict(bp="High"), "1689": dict(bp="Low")})

    def boom(prompt):
        if "## Section: Weight of Evidence Summary" in prompt:
            raise RuntimeError("down")
        return {"claims": [], "uncertainties": ""}
    woe = AopSynthesisAgent(boom).compose(record, ch)["aop_weight_of_evidence"]
    assert woe.extra.get("failed") and "not produced" in woe.uncertainties
    assert "weakest_kers" not in woe.extra
