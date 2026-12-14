"""The Handbook tables on the AOP assessment screen (NH-05, NH-06, NH-17).

Table 6 is the concordance table: every value in it must be present in a
study record, because the model never estimates one. Table 7 is the
modulating-factor table: two relationships sharing a factor produce one row
naming both.

Tables 1, 2, 3 and 5 are checked for the two properties the AOP screen rests
on \u2014 one row per relationship with a read-only call, one AOP row for
essentiality, and no aggregate confidence anywhere.
"""
from __future__ import annotations

from backend.models.aop import (
    Adjacency,
    AopEssentiality,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeEssentialityEvidence,
    KeyEventRole,
    LinkStatus,
)
from backend.models.evaluation import (
    EvaluationRecord,
    PassageSpan,
    StudyEvidenceRecord,
    TopicResult,
)
from backend.models.xsd_types import (
    ConfidenceLevel,
    KERStructure,
    KeyEventStructure,
)
from backend.synthesis.aop_tables import (
    build_table1,
    build_table2,
    build_table3,
    build_table5,
    build_table6,
    build_table7,
    table6_values,
)


def _ke(ke_id, title, role, level):
    return AopKeyEvent(
        structure=KeyEventStructure(id=ke_id, title=title, short_name=title[:40],
                                    description=f"{title}.",
                                    biological_organization_level=level),
        role=role)


def _span(quote):
    return PassageSpan(pmcid="PMC1", section_xpath="body/sec[1]/p[1]",
                       paragraph_index=0, char_start=0, char_end=len(quote),
                       verbatim_quote=quote)


def _study(ker_eval_id, pmcid, *, species="rat", up_dose=None, dn_dose=None,
           up_time=None, dn_time=None, up_incidence=None, dn_incidence=None,
           up_arm="", dn_arm="", stressor="ketoconazole"):
    return StudyEvidenceRecord(
        id=f"s-{pmcid}-{ker_eval_id}", evaluation_id=ker_eval_id,
        species=species, stressor=stressor, pmcid=pmcid,
        up_arm=up_arm, dn_arm=dn_arm, same_experiment=True,
        up_effect=True, dn_effect=True,
        up_dose=up_dose, up_dose_span=_span(up_dose) if up_dose else None,
        dn_dose=dn_dose, dn_dose_span=_span(dn_dose) if dn_dose else None,
        up_time=up_time, up_time_span=_span(up_time) if up_time else None,
        dn_time=dn_time, dn_time_span=_span(dn_time) if dn_time else None,
        up_incidence=up_incidence,
        up_incidence_span=_span(up_incidence) if up_incidence else None,
        dn_incidence=dn_incidence,
        dn_incidence_span=_span(dn_incidence) if dn_incidence else None)


def _child(eval_id, ker_id, *, bp=None, es=None, studies=(), factors=()):
    topics = {}
    if bp is not None:
        topics["biological_plausibility"] = TopicResult(
            topic_key="biological_plausibility", kind="rated", rating=bp,
            narrative="The structural basis is established.",
            uncertainties="None material.")
    if es is not None:
        topics["empirical_support"] = TopicResult(
            topic_key="empirical_support", kind="rated", rating=es,
            narrative="Dose and temporal concordance in two species.",
            uncertainties="One discordant study.")
    if factors:
        topics["modulating_factors"] = TopicResult(
            topic_key="modulating_factors", kind="prose",
            narrative="Reported factors.", table_rows=list(factors))
    return EvaluationRecord(
        id=eval_id, ker_id=ker_id, version=3, aop_wiki_snapshot_version="test",
        ker_structure=KERStructure(id=ker_id, upstream_ke_id="k1",
                                   downstream_ke_id="k2"),
        upstream_ke=KeyEventStructure(id="k1", title="Up", short_name="Up",
                                      description="."),
        downstream_ke=KeyEventStructure(id="k2", title="Dn", short_name="Dn",
                                        description="."),
        topic_results=topics, study_records=list(studies))


def _record():
    mie = _ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = _ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = _ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    links = [
        AopKerLink(ker_id="1688", upstream_ke_id="k1", downstream_ke_id="k2",
                   adjacency=Adjacency.ADJACENT, evaluation_id="e1",
                   status=LinkStatus.DONE,
                   title="Inhibition of CYP17 leads to Reduced testosterone synthesis"),
        AopKerLink(ker_id="1689", upstream_ke_id="k2", downstream_ke_id="k3",
                   adjacency=Adjacency.NON_ADJACENT, evaluation_id="e2",
                   status=LinkStatus.DONE,
                   title="Reduced testosterone synthesis leads to Impaired fertility"),
    ]
    return AopEvaluationRecord(
        id="aop-eval-1", aop_id="42",
        title="CYP17 inhibition leading to impaired fertility",
        key_events=[mie, mid, ao], ker_links=links,
        essentiality=AopEssentiality(
            confidence=ConfidenceLevel.MODERATE,
            rationale="Knock-down of the upstream event prevents the outcome.",
            uncertainties="No stop-exposure study for the middle event.",
            evidence=[KeEssentialityEvidence(
                ke_id="k2", ke_title="Reduced testosterone synthesis",
                study_type="knock-out", what_was_manipulated="Cyp17a1",
                observed_impact="The outcome did not occur.",
                statement_ids=["s1"])]))


# ── NH-05: Table 6 ───────────────────────────────────────────────────────────

def _children_with_studies():
    return {
        "e1": _child("e1", "1688", studies=[
            _study("e1", "PMC100", up_dose="10 mg/kg", dn_dose="10 mg/kg",
                   up_time="7 d", dn_time="14 d", up_arm="10 mg/kg, 28 d",
                   dn_arm="10 mg/kg, 28 d")]),
        "e2": _child("e2", "1689", studies=[
            _study("e2", "PMC100", up_dose="10 mg/kg", dn_dose="30 mg/kg",
                   dn_incidence="4/10", up_arm="10 mg/kg, 28 d",
                   dn_arm="10 mg/kg, 28 d"),
            _study("e2", "PMC200", species="mouse", up_dose="50 mg/kg",
                   dn_dose="50 mg/kg")]),
    }


def test_every_value_in_table_6_comes_from_a_study_record():
    record, children = _record(), _children_with_studies()
    table = build_table6(record, children)
    recorded = set()
    for child in children.values():
        for study in child.study_records:
            for field in ("up_dose", "dn_dose", "up_time", "dn_time",
                          "up_incidence", "dn_incidence"):
                value = getattr(study, field)
                if value:
                    recorded.add(value)
    emitted = table6_values(table)
    assert emitted, "the table emitted no values at all"
    assert set(emitted) <= recorded


def test_table_6_has_a_column_group_per_key_event_and_a_row_per_arm():
    table = build_table6(_record(), _children_with_studies())
    assert [k["id"] for k in table["key_events"]] == ["k1", "k2", "k3"]
    assert len(table["rows"]) == 2            # PMC100 one arm, PMC200 one arm
    rat = [r for r in table["rows"] if r["species"] == "rat"][0]
    assert rat["cells"]["k1"]["dose"]["value"] == "10 mg/kg"
    assert rat["cells"]["k3"]["incidence"]["value"] == "4/10"


def test_an_unmeasured_event_is_reported_as_not_reported_not_as_a_value():
    table = build_table6(_record(), _children_with_studies())
    mouse = [r for r in table["rows"] if r["species"] == "mouse"][0]
    assert mouse["cells"]["k2"]["time"]["reported"] is False
    assert mouse["cells"]["k2"]["time"]["value"] is None


def test_two_records_disagreeing_keep_both_values():
    table = build_table6(_record(), _children_with_studies())
    rat = [r for r in table["rows"] if r["species"] == "rat"][0]
    # e1 recorded 10 mg/kg downstream for k2; e2 recorded 10 mg/kg upstream for
    # the same event, and 30 mg/kg downstream for k3.
    assert rat["cells"]["k2"]["dose"]["value"] == "10 mg/kg"
    assert rat["cells"]["k3"]["dose"]["value"] == "30 mg/kg"


def test_each_row_names_the_evaluation_it_rests_on():
    table = build_table6(_record(), _children_with_studies())
    for row in table["rows"]:
        assert row["rests_on"]
        for provenance in row["rests_on"]:
            assert provenance["evaluation_id"]
            assert provenance["evaluation_version"] == 3


def test_table_6_is_empty_when_no_relationship_is_assessed():
    record = _record()
    for link in record.ker_links:
        link.evaluation_id = None
        link.status = LinkStatus.PENDING
    assert build_table6(record, {})["rows"] == []


# ── NH-06: Table 7 ───────────────────────────────────────────────────────────

def _children_with_factors():
    shared = {"factor": "Thyroid status", "details": "Hypothyroid animals",
              "effect_on_ker": "Steeper response", "references": "Smith 2019"}
    return {
        "e1": _child("e1", "1688", factors=[shared]),
        "e2": _child("e2", "1689", factors=[
            {"factor": "thyroid status  ", "details": "Hypothyroid animals",
             "effect_on_ker": "Earlier onset", "references": ["Jones 2021"]},
            {"factor": "Age", "details": "Juveniles only",
             "effect_on_ker": "Larger effect", "references": "Lee 2020"}]),
    }


def test_two_kers_sharing_a_factor_produce_one_row_naming_both():
    table = build_table7(_record(), _children_with_factors())
    factors = [row["factor"] for row in table["rows"]]
    assert factors == ["Age", "Thyroid status"]
    shared = [r for r in table["rows"] if r["factor"] == "Thyroid status"][0]
    assert shared["kers"] == ["1688", "1689"]
    assert sorted(shared["references"]) == ["Jones 2021", "Smith 2019"]
    assert [e["ker_id"] for e in shared["effects"]] == ["1688", "1689"]


def test_a_factor_reported_once_names_one_relationship():
    table = build_table7(_record(), _children_with_factors())
    age = [r for r in table["rows"] if r["factor"] == "Age"][0]
    assert age["kers"] == ["1689"]


def test_differently_named_factors_are_never_merged():
    children = {
        "e1": _child("e1", "1688", factors=[{"factor": "Hypothyroidism"}]),
        "e2": _child("e2", "1689", factors=[{"factor": "Low thyroid hormone"}]),
    }
    table = build_table7(_record(), children)
    assert len(table["rows"]) == 2


# ── Tables 1, 2, 3 and 5 ─────────────────────────────────────────────────────

def _children_with_calls():
    return {"e1": _child("e1", "1688", bp=ConfidenceLevel.HIGH,
                         es=ConfidenceLevel.MODERATE),
            "e2": _child("e2", "1689", bp=ConfidenceLevel.LOW,
                         es=ConfidenceLevel.LOW)}


def test_tables_1_and_3_have_one_row_per_ker_read_only():
    record, children = _record(), _children_with_calls()
    for table in (build_table1(record, children), build_table3(record, children)):
        assert len(table["rows"]) == 2
        for row in table["rows"]:
            assert row["editable"] is False
            assert "KER page" in row["edit_note"]
            assert row["evaluation_version"] == 3
            assert row["rationale"]


def test_table_2_has_exactly_one_row_for_the_whole_aop():
    table = build_table2(_record())
    assert len(table["rows"]) == 1
    row = table["rows"][0]
    assert row["scope"] == "the entire AOP"
    assert row["call"] == "Moderate"
    assert row["evidence"][0]["ke_id"] == "k2"
    assert "rating" not in row["evidence"][0]


def test_table_5_summarises_without_rolling_up():
    table = build_table5(_record(), _children_with_calls())
    assert [r["biological_plausibility"] for r in table["rows"]] == ["High", "Low"]
    assert table["essentiality_call"] == "Moderate"
    assert "No AOP-wide confidence value" in table["note"]
    assert not any(key.startswith("overall") for key in table)


def test_an_unassessed_relationship_still_gets_a_row_saying_so():
    record = _record()
    record.ker_links[1].evaluation_id = None
    record.ker_links[1].status = LinkStatus.PENDING
    table = build_table1(record, {"e1": _child("e1", "1688",
                                               bp=ConfidenceLevel.HIGH)})
    pending = table["rows"][1]
    assert pending["call"] == "Not Specified"
    assert pending["assessed"] is False
    assert "not assessed yet" in pending["status_note"]
