"""WP2 of PLAN_uncertainty_statements.md: KER engine and prompts.

Acceptance (plan section 6): no empty-field fallback sentence. Also: optional
``uncertainties`` in the prompts, three-state storage, the process block, no
dominant item, the renamed class heading, and the data for the link from the KER
description to the uncertainties topic. The model is a stub in every test.
"""

from __future__ import annotations

import json
import uuid

from backend.assessment import prompts
from backend.assessment.topic_engine import (
    _append_uncertainty_classes, _qu_subtopic, run_topics,
)
from backend.assessment.verdict_engine import (
    RATED_AXES, _overall_uncertainties, derive_ratings,
)
from backend.models import (
    EvaluationRecord, GroundedStatement, KeyEventStructure, KERDetailLevel,
    KERStructure, PassageSpan, StatementStatus, TopicResult,
)

BP, EMP, QU = RATED_AXES


# ── fixtures ──────────────────────────────────────────────────────────────────

class _Resp:
    def __init__(self, data):
        self.text = json.dumps(data)


class _Models:
    """Returns ``payload`` for every call and keeps the prompts it was shown."""
    def __init__(self, payload, prompts_seen):
        self._payload, self._seen = payload, prompts_seen

    def generate_content(self, **kw):
        self._seen.append(kw.get("contents", ""))
        return _Resp(self._payload)


class _Client:
    def __init__(self, payload):
        self.prompts: list[str] = []
        self.models = _Models(payload, self.prompts)


def _span(pmcid, quote="verbatim test quote here"):
    return PassageSpan(pmcid=pmcid, section_xpath="body/sec[1]/p[1]", paragraph_index=0,
                       char_start=0, char_end=20, verbatim_quote=quote)


def _stmt(key, supports, pmcid="PMC1", quote="verbatim test quote here"):
    return GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id="e", consideration_key=key, claim="claim",
        span=_span(pmcid, quote), study_design_tier=2, supports=supports,
        status=StatementStatus.ACCEPTED)


def _record(statements=(), topics=None):
    return EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="U", short_name="U", description=""),
        downstream_ke=KeyEventStructure(id="d", title="D", short_name="D", description=""),
        topics_selected=topics or [], statements=list(statements))


def _evidence(n=3):
    out = []
    for key in (BP, EMP, QU):
        out += [_stmt(key, True, pmcid=f"PMC_{key[:3]}_{i}") for i in range(n)]
        out.append(_stmt(key, False, pmcid=f"PMC_{key[:3]}_ctr"))
    return out


_VERDICT = {"rating": "Moderate", "narrative": "n"}   # no "uncertainties" key


# ── three-state storage, no fallback sentence ─────────────────────────────────

def test_rated_axes_have_no_fallback_sentence_and_state_none_identified():
    rec = _record(_evidence())
    # both plausibility strands filled, so the engine has nothing to list
    derive_ratings(rec, api_key="x", client=_Client(
        {**_VERDICT, "link_evidence": "shown", "documentation_standing": "documented"}))
    for axis in (BP, EMP):
        tr = rec.topic_results[axis]
        assert tr.uncertainties == ""
        assert tr.uncertainty_state == "none_identified"
        # "none identified" carries counts so it is a finding, not a blank
        assert tr.uncertainty_counts == {"supporting": 3, "contradicting": 1}


def test_model_text_is_kept_and_state_is_text():
    rec = _record(_evidence())
    derive_ratings(rec, api_key="x",
                   client=_Client({**_VERDICT, "uncertainties": "no human data"}))
    tr = rec.topic_results[EMP]
    assert tr.uncertainties == "no human data"
    assert tr.uncertainty_state == "text"


def test_no_client_is_not_drafted_never_none_identified():
    rec = _record(_evidence())
    derive_ratings(rec, api_key="x", client=None)
    for axis in (BP, EMP, QU):
        tr = rec.topic_results[axis]
        assert tr.uncertainties == ""
        assert tr.uncertainty_state == "not_drafted"


def test_prose_topics_without_client_are_not_drafted():
    rec = _record(topics=["modulating_factors", "ker_description"])
    run_topics(rec, client=None)
    for key in ("modulating_factors", "ker_description"):
        tr = rec.topic_results[key]
        assert tr.uncertainties == ""
        assert tr.uncertainty_state == "not_drafted"


def test_prose_topic_with_empty_model_field_is_none_identified():
    rec = _record(topics=["ker_description"])
    run_topics(rec, client=_Client({"narrative": ["U leads to D."]}))
    tr = rec.topic_results["ker_description"]
    assert tr.uncertainties == ""
    assert tr.uncertainty_state == "none_identified"


def test_legacy_record_has_no_state():
    assert TopicResult(topic_key="x", kind="prose").uncertainty_state == ""


def test_overall_uncertainties_has_no_dominant_item_and_no_filler():
    assert _overall_uncertainties() == ""
    cr = type("C", (), {"uncertainties": "gap A"})()
    text = _overall_uncertainties(cr)
    assert "gap A" in text and "ominant" not in text


def test_synthesis_with_nothing_to_roll_up_has_no_filler():
    rec = _record(topics=["uncertainties_inconsistencies"])
    run_topics(rec, client=_Client({}), phase="synthesis")
    tr = rec.topic_results["uncertainties_inconsistencies"]
    assert tr.uncertainties == ""
    assert tr.uncertainty_state == "none_identified"


# ── topics that carry no statement (decisions A and B, items 4, 11) ───────────

def test_evidence_strategy_has_no_statement():
    rec = _record(topics=["evidence_strategy"])
    run_topics(rec, client=None)
    tr = rec.topic_results["evidence_strategy"]
    assert tr.uncertainties == ""
    assert tr.uncertainty_state == "not_applicable"


def test_qu_subsections_drop_the_uncertainties_field():
    for sub in ("response_response_relationship", "time_scale", "feedback_loops"):
        assert '"uncertainties"' not in prompts.build_qu_subtopic_prompt(sub, "U", "D", "ev")
    client = _Client({"narrative": "text", "uncertainties": "emitted anyway"})
    tr = _qu_subtopic("time_scale", "time_scale", {}, None, "U", "D", "ev", client, lambda m: None)
    assert tr.uncertainties == ""
    assert tr.uncertainty_state == "not_applicable"


def test_aops_referencing_has_no_fixed_text_and_the_sentence_moves_to_the_process_block():
    rec = _record(topics=["aops_referencing"])
    rec.ker_id = "custom-1"          # no wiki lookup, still a structural topic
    run_topics(rec, client=None, phase="all")
    tr = rec.topic_results["aops_referencing"]
    assert tr.uncertainties == ""
    assert tr.uncertainty_state == "not_applicable"
    assert any("AOP-Wiki" in s for s in rec.process_block.get("limits", []))


# ── prompts: optional field, no dominant item ─────────────────────────────────

def _all_ker_prompts():
    return {
        "bp": prompts.build_biological_plausibility_prompt("U", "D", "1", "ev"),
        "emp": prompts.build_empirical_support_prompt("U", "D", "1", "rec", evidence="ev"),
        "qu": prompts.build_quantitative_understanding_prompt("U", "D", "1", "ev"),
        "mod": prompts.build_modulating_factors_prompt("U", "D", "ev", ""),
        "syn": prompts.build_uncertainties_synthesis_prompt("U", "D", "- x: y"),
        "woe": prompts.build_overall_woe_prompt("U", "D", "High", "n", "High", "n", "High", "n"),
    }


def test_uncertainties_field_is_optional_in_every_ker_prompt():
    for name, text in _all_ker_prompts().items():
        assert "leave empty if none" in text.lower(), name


def test_no_dominant_wording_in_ker_prompts():
    for name, text in _all_ker_prompts().items():
        assert "dominant" not in text.lower(), name


def test_empirical_prompt_gets_supporting_and_contradicting_counts():
    p = prompts.build_empirical_support_prompt(
        "U", "D", "1", "rec", evidence_counts="3 supporting and 1 contradicting")
    assert "3 supporting and 1 contradicting" in p


def test_empirical_prompt_in_a_run_carries_the_stored_counts():
    client = _Client(_VERDICT)
    rec = _record(_evidence(3))
    derive_ratings(rec, api_key="x", client=client)
    emp_prompts = [p for p in client.prompts if "CONCORDANCE between the two KEs" in p]
    assert emp_prompts and all("3 supporting and 1 contradicting" in p for p in emp_prompts)
    assert rec.topic_results[EMP].extra["evidence_counts"] == {"supporting": 3,
                                                               "contradicting": 1}


# ── plausibility: the engine lists the unfilled strands ───────────────────────

def test_plausibility_unfilled_strands_are_listed_by_the_engine():
    rec = _record(_evidence())
    derive_ratings(rec, api_key="x", client=_Client(
        {**_VERDICT, "link_evidence": "the link is shown", "documentation_standing": ""}))
    tr = rec.topic_results[BP]
    assert tr.extra["unfilled_strands"] == ["documentation_standing"]
    assert "not characterised" in tr.uncertainties.lower()
    assert tr.uncertainty_state == "text"


def test_plausibility_prompt_tells_the_model_not_to_restate_unfilled_strands():
    p = prompts.build_biological_plausibility_prompt("U", "D", "1", "ev")
    assert "engine lists" in p.lower()


# ── quantitative understanding: only where numbers were extracted ─────────────

def test_qu_without_numbers_says_not_characterised_whatever_the_model_wrote():
    rec = _record(_evidence())
    derive_ratings(rec, api_key="x",
                   client=_Client({**_VERDICT, "uncertainties": "wide interval"}))
    tr = rec.topic_results[QU]
    assert "not characterised" in tr.uncertainties.lower()
    assert "wide interval" not in tr.uncertainties


def test_qu_with_numbers_keeps_the_model_statement_and_shows_the_numbers():
    stmts = _evidence()
    stmts.append(_stmt(QU, True, pmcid="PMC_NUM", quote="The EC50 was 2.5 µM in cells."))
    client = _Client({**_VERDICT, "uncertainties": "wide interval"})
    rec = _record(stmts)
    derive_ratings(rec, api_key="x", client=client)
    assert rec.topic_results[QU].uncertainties == "wide interval"
    qu_prompts = [p for p in client.prompts if "quantitative understanding of ONE KER" in p]
    assert qu_prompts and all("EC50" in p for p in qu_prompts)


# ── synthesis: heading, no section sign ───────────────────────────────────────

def test_class_heading_is_renamed_and_has_no_section_sign():
    text = _append_uncertainty_classes("n", {
        "by_class": [{"class": "biological_gap", "items": ["x"]}],
        "excluded_as_low_impact": [{"uncertainty": "y", "reason": "z"}]})
    assert "Uncertainties by class:" in text
    assert "§" not in text and "3G-ii" not in text and "Handbook" not in text


def test_applicability_indirectness_reaches_the_synthesis_and_nothing_else_is_added():
    rec = _record(topics=["taxonomic_applicability", "uncertainties_inconsistencies"])
    rec.topic_results["taxonomic_applicability"] = TopicResult(
        topic_key="taxonomic_applicability", kind="applicability",
        uncertainties="rat evidence only", uncertainty_state="text")
    client = _Client({"narrative": "s", "by_class": []})
    run_topics(rec, client=client, phase="synthesis")
    syn = [p for p in client.prompts if "Uncertainties and Inconsistencies" in p]
    assert syn and "rat evidence only" in syn[0]
    assert "study type" not in syn[0].lower()        # item 7 is not added


# ── process block ─────────────────────────────────────────────────────────────

def test_process_block_is_collected_from_the_run_not_from_the_model():
    rec = _record(_evidence(), topics=["ker_description"])
    rec.search_terms_used = ["term a", "term b"]
    rec.prisma_counts.update({"identified": 40, "fulltext_retrieved": 12,
                              "papers_failed_unread": 2, "rating_parse_failures": 1})
    derive_ratings(rec, api_key="x", client=_Client(_VERDICT))
    rec.topic_results[EMP].measurability_constraints = "no validated assay"
    run_topics(rec, client=_Client({"narrative": "d"}), phase="synthesis")
    pb = rec.process_block
    assert any("40" in s and "12" in s for s in pb["search"])
    assert any("2" in s for s in pb["retrieval"])
    assert any("1" in s for s in pb["failed_calls"])
    assert any("no validated assay" in s for s in pb["limits"])
    assert pb["vote"] is not None and pb["abstentions"] is not None
    # evidence-collection limits live here, not in a topic statement (decision B)
    assert any("Open Access" in s for s in pb["limits"])


def test_tool_failure_text_is_not_in_any_uncertainties_field():
    rec = _record(_evidence(), topics=["modulating_factors", "ker_description"])

    class _Boom:
        class models:
            @staticmethod
            def generate_content(**kw):
                raise RuntimeError("503 overloaded")

    derive_ratings(rec, api_key="x", client=_Boom())
    run_topics(rec, client=_Boom())
    for tr in rec.topic_results.values():
        assert "503" not in tr.uncertainties and "failed" not in tr.uncertainties.lower()
    assert any("503" in s or "call" in s.lower()
               for s in rec.process_block.get("failed_calls", []))


# ── link from the KER description to the uncertainties topic ──────────────────

def test_ker_description_carries_the_link_data():
    rec = _record(_evidence(),
                  topics=["ker_description", "uncertainties_inconsistencies"])
    rec.topic_results["modulating_factors"] = TopicResult(
        topic_key="modulating_factors", kind="prose", uncertainties="a gap",
        uncertainty_state="text")
    run_topics(rec, client=_Client({"narrative": ["d"], "by_class": []}),
               phase="synthesis")
    link = rec.topic_results["ker_description"].extra["uncertainties_link"]
    assert link["topic_key"] == "uncertainties_inconsistencies"
    assert link["state"] == rec.topic_results["uncertainties_inconsistencies"].uncertainty_state


def test_synthesis_runs_when_only_counter_evidence_is_on_record():
    rec = _record(_evidence(), topics=["uncertainties_inconsistencies"])
    rec.topic_results["x"] = TopicResult(
        topic_key="x", kind="prose", counter_statement_ids=["s1"], uncertainty_state="none_identified")
    run_topics(rec, client=_Client({"narrative": "n"}), phase="synthesis")
    tr = rec.topic_results["uncertainties_inconsistencies"]
    assert tr.counter_statement_ids == ["s1"] and not tr.no_evidence


def test_empty_synthesis_is_not_drafted_when_an_upstream_topic_was_not():
    rec = _record(topics=["uncertainties_inconsistencies"])
    rec.topic_results["x"] = TopicResult(
        topic_key="x", kind="prose", uncertainty_state="not_drafted")
    run_topics(rec, client=_Client({}), phase="synthesis")
    assert rec.topic_results["uncertainties_inconsistencies"].uncertainty_state == "not_drafted"
