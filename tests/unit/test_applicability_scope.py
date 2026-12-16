"""Applicability and domain of applicability, to Handbook A.3.7 / A.3.9
(plan step 4.5).

The thing this step adds is a distinction the assessment could not previously
make: between a group the AOP-Wiki authors placed inside the relationship's scope
and a group nobody had considered. ``KeyEventStructure.applicability`` carried
those terms all along and was read nowhere.
"""
from __future__ import annotations

from backend.assessment import prompts
from backend.assessment.topic_engine import _declared_terms, _systems_block
from backend.models import (
    EvaluationRecord, KERDetailLevel, KERStructure, KeyEventStructure,
)
from backend.models.evaluation import PaperSystem
from backend.models.xsd_types import (
    ApplicabilityRecord, LifeStageApplicability, SexApplicability,
    TaxonomyApplicability,
)


def _ke(title, applicability=None, source=None):
    extra = {"source": source} if source else {}
    return KeyEventStructure(id=title.lower(), title=title, short_name=title,
                             description="", applicability=applicability, **extra)


def _record(up_app=None, dn_app=None, source=None):
    return EvaluationRecord(
        id="e1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=_ke("KEup", up_app, source), downstream_ke=_ke("KEdown", dn_app, source),
    )


# ── the declared terms reach the prompt ──────────────────────────────────────

def test_both_key_events_declared_terms_are_rendered():
    """A relationship cannot apply where either of its events does not, so the
    narrower of the two bounds the KER and both must be visible. Only terms a
    user declared on their own (Ponder-authored) key events are read: the
    AOP-Wiki serves as structure only, so its applicability terms never reach
    a prompt."""
    up = ApplicabilityRecord(
        taxonomy=[TaxonomyApplicability(taxonomy_id="tax-1", evidence="High",
                                       taxonomy_name="Rattus norvegicus",
                                       taxonomy_source_id="10116")],
        sex=[SexApplicability(sex="Male", evidence="High")])
    dn = ApplicabilityRecord(
        life_stage=[LifeStageApplicability(life_stage="Adult", evidence="High")])
    rendered = _declared_terms(_record(up, dn, source="user"))

    assert "Rattus norvegicus" in rendered and "10116" in rendered
    assert "Male" in rendered
    assert "Adult" in rendered
    assert "Upstream key event" in rendered and "Downstream key event" in rendered


def test_aopwiki_applicability_terms_never_reach_the_prompt():
    up = ApplicabilityRecord(
        taxonomy=[TaxonomyApplicability(taxonomy_id="tax-1", evidence="High",
                                       taxonomy_name="Rattus norvegicus",
                                       taxonomy_source_id="10116")],
        sex=[SexApplicability(sex="Male", evidence="High")])
    assert _declared_terms(_record(up, up)) == ""


def test_no_declared_terms_reads_as_unstated_not_unrestricted():
    """The common case. Silence in AOP-Wiki says nothing about which groups the
    relationship holds in, and must not be read as a licence to include every
    group — the wording carrying that is load-bearing and must not be softened."""
    assert _declared_terms(_record()) == ""

    p = prompts.build_applicability_prompt("taxonomic", "U", "D", "passages")
    assert "Read that as UNSTATED, not as unrestricted" in p
    assert "not a licence" in p

    d = prompts.build_domain_of_applicability_prompt("U", "D", "t", "s", "l")
    assert "UNSTATED, not unrestricted" in d
    assert "rather than as universal" in d


def test_a_group_outside_the_declared_terms_is_flagged_not_absorbed():
    p = prompts.build_applicability_prompt(
        "taxonomic", "U", "D", "passages", declared_terms="taxa: Rattus norvegicus")
    assert "out_of_declared_scope=true" in p
    assert "must not be folded silently into the table" in p


# ── conservation is three questions ──────────────────────────────────────────

def test_every_row_answers_structure_function_and_regulation_separately():
    p = prompts.build_applicability_prompt("taxonomic", "U", "D", "passages")
    assert "CONSERVATION IS THREE QUESTIONS, NOT ONE" in p
    for field in ("structure", "function", "regulation"):
        assert f'"{field}":"conserved|not conserved|unknown"' in p
    # unknown is an answer, not a reason to drop the row
    assert "unknown is the correct" in p
    assert "not a reason to omit the row" in p


def test_the_page_shows_all_three_answers_and_marks_an_extension():
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html

    rec = _record()
    from backend.models.evaluation import TopicResult
    rec.topic_results["taxonomic_applicability"] = TopicResult(
        topic_key="taxonomic_applicability", kind="applicability", narrative="n",
        uncertainties="u", no_evidence=False,
        table_rows=[{"term": "Danio rerio", "evidence": "Moderate",
                     "structure": "conserved", "function": "conserved",
                     "regulation": "unknown", "basis": "conservation only",
                     "out_of_declared_scope": True,
                     "references": [{"label": "Doe 2020", "pmcid": "PMC9"}]}],
    )
    html = build_aopwiki_page_html(rec)
    assert "Structure / function / regulation" in html
    assert "S: conserved" in html and "R: unknown" in html
    assert "beyond declared scope" in html
    assert "conservation only" in html


# ── the three domains stay apart ─────────────────────────────────────────────

def test_the_domain_prompt_separates_declared_demonstrated_and_plausible():
    """A reader asking where this has been shown and a reader asking where it
    might hold need different answers; one merged domain answers neither."""
    d = prompts.build_domain_of_applicability_prompt("U", "D", "t", "s", "l")
    assert "THREE DOMAINS, REPORTED SEPARATELY" in d
    for key in ("declared_domain", "demonstrated_domain", "plausible_domain",
                "extends_beyond_declared"):
        assert f'"{key}"' in d
    # the demonstrated domain is what a regulatory application rests on
    assert "usually the narrowest" in d
    # a plausible domain resting on unknown regulation is weaker than one that is not
    assert "which of the three conservation questions is unanswered" in d


# ── the systems register ─────────────────────────────────────────────────────

def test_the_systems_register_is_deduplicated_for_the_prompt():
    rec = _record()
    rec.paper_systems = [
        PaperSystem(pmcid="PMC1", species="Rattus norvegicus", sex="male",
                    life_stage="adult", test_system="in vivo"),
        PaperSystem(pmcid="PMC1", species="Rattus norvegicus", sex="male",
                    life_stage="adult", test_system="in vivo"),
        PaperSystem(pmcid="PMC2", species="Danio rerio", test_system="in vivo"),
    ]
    block = _systems_block(rec)
    assert block.count("Rattus norvegicus") == 1
    assert "sex=male" in block and "life-stage=adult" in block
    assert "Danio rerio" in block
