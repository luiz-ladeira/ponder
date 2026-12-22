"""WP3 of PLAN_uncertainty_statements.md: no rating on the three applicability topics.

Acceptance (plan section 6): no rating on taxonomic, sex or life-stage applicability.
Each also gets an indirectness sentence the engine builds from statement metadata.
The model is a stub in every test.
"""

from __future__ import annotations

import json
import uuid

import pytest

from backend.assessment import prompts, topic_engine
from backend.assessment.topic_engine import run_topics
from backend.models import (
    EvaluationRecord, GroundedStatement, KeyEventStructure, KERDetailLevel,
    KERStructure, PassageSpan, StatementStatus,
)

AXES = ["taxonomic_applicability", "sex_applicability", "life_stage_applicability"]


class _Resp:
    def __init__(self, data):
        self.text = json.dumps(data)


class _Client:
    def __init__(self, payload):
        self.prompts = []
        outer = self

        class _M:
            def generate_content(self, **kw):
                outer.prompts.append(kw.get("contents", ""))
                return _Resp(payload)
        self.models = _M()


def _stmt(pmcid, system=None, override=None):
    return GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id="e", consideration_key="k", claim="c",
        span=PassageSpan(pmcid=pmcid, section_xpath="body/sec[1]/p[1]", paragraph_index=0,
                         char_start=0, char_end=20, verbatim_quote="verbatim test quote"),
        status=StatementStatus.ACCEPTED,
        paper_design={"system": system} if system else None, system_override=override)


def _record(axis, statements=()):
    return EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="U", short_name="U", description=""),
        downstream_ke=KeyEventStructure(id="d", title="D", short_name="D", description=""),
        topics_selected=[axis], statements=list(statements))


def _payload(rows, **extra):
    return {"overall_rating": "High", "narrative": "n", "no_evidence": False,
            "uncertainties": "", "rows": rows, **extra}


def _row(term, pmcid, **extra):
    return {"term": term, "evidence": "High", "references": [{"label": "A 2019", "pmcid": pmcid}],
            **extra}


@pytest.mark.parametrize("axis", AXES)
def test_no_rating_even_when_the_model_returns_one(axis):
    rec = _record(axis)
    run_topics(rec, client=_Client(_payload([_row("x", "PMC1")])))
    t = rec.topic_results[axis]
    assert t.rating is None and t.no_evidence is False and t.table_rows


def test_rating_table_and_prompt_field_are_gone():
    assert not hasattr(topic_engine, "_APPLICABILITY_RATINGS")
    for axis in ("taxonomic", "sex", "life stage"):
        assert "overall_rating" not in prompts.build_applicability_prompt(axis, "U", "D", "p")


@pytest.mark.parametrize("axis", AXES)
def test_indirectness_names_terms_resting_only_on_non_in_vivo_evidence(axis):
    stmts = [_stmt("PMC1", "VIT"), _stmt("PMC2", "ANI")]
    rec = _record(axis, stmts)
    rows = [_row("HepG2", "PMC1"), _row("Mus musculus", "PMC2")]
    run_topics(rec, client=_Client(_payload(rows)))
    t = rec.topic_results[axis]
    assert t.uncertainty_state == "text"
    assert "HepG2" in t.uncertainties and "in vitro" in t.uncertainties.lower()
    assert "Mus musculus" not in t.uncertainties


def test_system_override_wins_over_the_paper_system():
    rec = _record(AXES[0], [_stmt("PMC1", "ANI", override="SIL")])
    run_topics(rec, client=_Client(_payload([_row("Rattus norvegicus", "PMC1")])))
    assert "in silico" in rec.topic_results[AXES[0]].uncertainties.lower()


def test_out_of_declared_scope_row_adds_no_uncertainty():
    rec = _record(AXES[0], [_stmt("PMC1", "ANI")])
    rows = [_row("Danio rerio", "PMC1", out_of_declared_scope=True)]
    run_topics(rec, client=_Client(_payload(rows)))
    assert rec.topic_results[AXES[0]].uncertainties == ""


def test_paper_without_a_known_system_blocks_the_only_claim():
    rec = _record(AXES[0], [_stmt("PMC1", "VIT")])
    row = {**_row("Mus musculus", "PMC1"),
           "references": [{"pmcid": "PMC1"}, {"pmcid": "PMC2"}]}
    run_topics(rec, client=_Client(_payload([row])))
    assert "rests only" not in rec.topic_results[AXES[0]].uncertainties


def test_pmcid_match_ignores_case_and_spaces():
    rec = _record(AXES[0], [_stmt("PMC1", "VIT")])
    run_topics(rec, client=_Client(_payload([_row("HepG2", " pmc1")])))
    assert "in vitro" in rec.topic_results[AXES[0]].uncertainties


def test_engine_sentence_precedes_and_keeps_the_model_text():
    rec = _record(AXES[0], [_stmt("PMC1", "VIT")])
    run_topics(rec, client=_Client(_payload([_row("HepG2", "PMC1")], uncertainties="few species")))
    text = rec.topic_results[AXES[0]].uncertainties
    assert text.index("HepG2") < text.index("few species")


def test_direct_evidence_adds_no_sentence_and_no_filler():
    rec = _record(AXES[0], [_stmt("PMC1", "ANI")])
    run_topics(rec, client=_Client(_payload([_row("Mus musculus", "PMC1")])))
    t = rec.topic_results[AXES[0]]
    assert t.uncertainty_state == "none_identified" and t.uncertainties == ""
