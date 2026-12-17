"""Sharded evidence gather (Phase 4, default OFF): split/merge/dedup + equivalence.

The single-agent _gather is the reference. Sharded gather splits the corpus into N
parallel agents by ranked pmcid (whole papers) and merges accepted statements; the
merged accepted set must be >= the single-agent set per rated axis.
"""

from __future__ import annotations

import uuid

import pytest

from backend import llm_types as types

from backend.assessment.assessor import KERAssessor
from backend.retrieval.jats import Paragraph
from backend.retrieval.passage_store import PassageStore
from backend.models import EvaluationRecord, KERStructure, KERDetailLevel
from backend.models.xsd_types import KeyEventStructure

AXES = ["biological_plausibility", "empirical_support", "quantitative_understanding"]
QUOTE = "upstream event causes the downstream event"


# ── fake Gemini client: proposes a fixed add-batch turn 1, concludes turn 2 ──

class _Cand:
    def __init__(self, content): self.content = content; self.finish_reason = "STOP"


class _Resp:
    def __init__(self, cand): self.candidates = [cand]


class _Models:
    def __init__(self, adds): self.adds = adds
    def generate_content(self, **kw):
        contents = kw.get("contents", [])
        concluded = any(getattr(c, "role", None) == "model" for c in contents)
        if concluded:
            parts = [types.Part(text="done")]
        else:
            parts = [types.Part(function_call=types.FunctionCall(
                name="add_grounded_statement", args=dict(a))) for a in self.adds]
        return _Resp(_Cand(types.Content(role="model", parts=parts)))


class _Client:
    def __init__(self, adds): self.models = _Models(adds)


# ── fixtures ──────────────────────────────────────────────────────────────────

def _ke(i): return KeyEventStructure(id=i, title=f"KE {i}", short_name=i, description="desc")


def _record(pmcids):
    rec = EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="31", version=1, aop_wiki_snapshot_version="t",
        ker_structure=KERStructure(id="k", upstream_ke_id="ke1", downstream_ke_id="ke2",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=_ke("ke1"), downstream_ke=_ke("ke2"), statements=[],
        topics_selected=["biological_plausibility"],
    )
    rec.pmcids_retrieved = list(pmcids)
    return rec


def _corpus(n):
    paras = [Paragraph(pmcid=f"PMC{i}", section_xpath="body/sec[1]/p[1]",
                       section_title="Results", paragraph_index=0,
                       text=f"Study {i}: the {QUOTE} robustly in this model.")
             for i in range(1, n + 1)]
    adds = [{"pmcid": f"PMC{i}", "paragraph_index": 0, "section_xpath": "body/sec[1]/p[1]",
             "verbatim_quote": QUOTE, "consideration_key": AXES[(i - 1) % 3],
             "claim": f"claim {i}", "stance": "supports", "study_design_tier": 2,
             "study_type": "in vivo"} for i in range(1, n + 1)]
    return paras, adds


def _by_axis(stmts):
    out = {a: 0 for a in AXES}
    for s in stmts:
        if s.supports and s.consideration_key in out:
            out[s.consideration_key] += 1
    return out


@pytest.fixture(autouse=True)
def _caps(monkeypatch):
    import backend.assessment.assessor as A
    monkeypatch.setattr(A, "get_cap", lambda k: {"MAX_ITER": 5, "MAX_STMTS_PER_KEY": 30}.get(k, 30))


# ── tests ──────────────────────────────────────────────────────────────────────

def test_sharded_accepts_at_least_single_agent_per_axis():
    paras, adds = _corpus(6)
    pmcids = [f"PMC{i}" for i in range(1, 7)]

    rec1 = _record(pmcids)
    single = KERAssessor("x", PassageStore(paras), client=_Client(adds))
    s1: list = []
    single._gather(rec1, s1, None, None, None, target_per_key=30)
    single_axis = _by_axis(s1)

    rec2 = _record(pmcids)
    sharded = KERAssessor("x", PassageStore(paras), client=_Client(adds))
    s2: list = []
    sharded._sharded_gather(rec2, s2, None, None, None, target_per_key=30, n_shards=3)
    sharded_axis = _by_axis(s2)

    for a in AXES:
        assert sharded_axis[a] >= single_axis[a], (a, sharded_axis, single_axis)
    # every paper grounded exactly once in each mode → identical pmcid coverage
    assert {s.span.pmcid for s in s2} == {s.span.pmcid for s in s1} == set(pmcids)
    assert len(s2) == len(s1) == 6


def test_shards_partition_whole_papers_round_robin():
    """Each pmcid lands in exactly one shard; no paper split across shards."""
    paras, adds = _corpus(7)
    pmcids = [f"PMC{i}" for i in range(1, 8)]
    rec = _record(pmcids)
    a = KERAssessor("x", PassageStore(paras), client=_Client(adds))
    s: list = []
    a._sharded_gather(rec, s, None, None, None, target_per_key=30, n_shards=3)
    # 7 papers, 1 statement each, all accepted exactly once across all shards
    assert len(s) == 7
    assert sorted(st.span.pmcid for st in s) == sorted(pmcids)


def test_statements_duplicate_rule():
    from backend.models import GroundedStatement, PassageSpan, StatementStatus

    def mk(pmcid, key, claim, p_idx=0, cs=0, ce=20):
        return GroundedStatement(
            id=str(uuid.uuid4()), evaluation_id="e", consideration_key=key, claim=claim,
            span=PassageSpan(pmcid=pmcid, section_xpath="x", paragraph_index=p_idx,
                             char_start=cs, char_end=ce, verbatim_quote="q"),
            study_design_tier=2, supports=True, status=StatementStatus.PENDING)

    dup = KERAssessor._statements_duplicate
    # different pmcid → never a duplicate (even identical claim/span)
    assert not dup(mk("PMC1", "bp", "same claim"), mk("PMC2", "bp", "same claim"))
    # same pmcid + near-identical claim → duplicate (any key)
    assert dup(mk("PMC1", "bp", "The Claim."), mk("PMC1", "es", "the   claim."))
    # same pmcid + same key + overlapping span → duplicate
    assert dup(mk("PMC1", "bp", "c1", cs=0, ce=20), mk("PMC1", "bp", "c2", cs=10, ce=30))
    # same pmcid + same key + non-overlapping span + different claim → NOT duplicate
    assert not dup(mk("PMC1", "bp", "c1", cs=0, ce=10), mk("PMC1", "bp", "c2", cs=20, ce=30))
