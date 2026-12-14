"""Structural validation of an assembled AOP (NH-03).

One fixture per rule, each breaking exactly that rule, and one valid fixture
that produces no violation at all \u2014 which is the harder half: a validator
nobody can satisfy gets switched off.

The fixtures are built in code rather than as XML because the rules are about
the ASSEMBLED record, and the assembly is what an author produces in Ponder.
"""
from __future__ import annotations

import pytest

from backend.assessment.aop_structure_rules import (
    Severity,
    validate_structure,
)
from backend.models.aop import (
    Adjacency,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeyEventRole,
)
from backend.models.xsd_types import KeyEventStructure


def ke(ke_id: str, title: str, role: KeyEventRole, level: str | None) -> AopKeyEvent:
    return AopKeyEvent(
        structure=KeyEventStructure(
            id=ke_id, title=title, short_name=title[:40],
            description=f"{title}, described.",
            biological_organization_level=level),
        role=role)


def link(ker_id: str, up: AopKeyEvent, dn: AopKeyEvent, *,
         title: str | None = None) -> AopKerLink:
    return AopKerLink(
        ker_id=ker_id, upstream_ke_id=up.id, downstream_ke_id=dn.id,
        adjacency=Adjacency.ADJACENT,
        title=title if title is not None else f"{up.title} leads to {dn.title}")


def record(kes, links, *, title="Enzyme inhibition leading to reduced fertility",
           short_name="Enzyme inhibition to infertility") -> AopEvaluationRecord:
    return AopEvaluationRecord(id="aop-eval-1", aop_id="42", title=title,
                               short_name=short_name,
                               key_events=kes, ker_links=links)


def _valid():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    return record([mie, mid, ao],
                  [link("r1", mie, mid), link("r2", mid, ao)])


# ── the valid fixture ────────────────────────────────────────────────────────

def test_a_valid_aop_produces_no_violation():
    report = validate_structure(_valid())
    assert report.violations == []
    assert report.valid() is True


# ── one failing fixture per rule ─────────────────────────────────────────────

def test_a_key_event_off_the_mie_to_ao_path_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    stranded = ke("k4", "Altered liver weight", KeyEventRole.KE, "Organ")
    report = validate_structure(record([mie, mid, ao, stranded],
                                       [link("r1", mie, mid), link("r2", mid, ao)]))
    assert report.rules_fired() == {"path"}
    violation = report.errors()[0]
    assert violation.elements == ("k4",)
    assert "do not lie on a path" in violation.message


def test_a_cycle_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    links = [link("r1", mie, mid), link("r2", mid, ao), link("r3", ao, mid)]
    report = validate_structure(record([mie, mid, ao], links))
    assert "cycle" in report.rules_fired()
    assert "loop" in [v for v in report.errors() if v.rule == "cycle"][0].message


def test_two_initiating_events_whose_branches_never_meet_are_flagged():
    mie1 = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mie2 = ke("k2", "Activation of AhR", KeyEventRole.MIE, "Molecular")
    ao1 = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    ao2 = ke("k4", "Hepatic steatosis", KeyEventRole.AO, "Organ")
    report = validate_structure(record(
        [mie1, mie2, ao1, ao2],
        [link("r1", mie1, ao1), link("r2", mie2, ao2)]))
    assert "divergence" in report.rules_fired()
    assert "convergence" in report.rules_fired()


def test_two_outcomes_sharing_an_upstream_event_are_not_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao1 = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    ao2 = ke("k4", "Reduced population growth", KeyEventRole.AO, "Population")
    report = validate_structure(record(
        [mie, mid, ao1, ao2],
        [link("r1", mie, mid), link("r2", mid, ao1), link("r3", mid, ao2)]))
    assert report.violations == []


def test_a_key_event_with_no_level_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, None)
    ao = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    report = validate_structure(record([mie, mid, ao],
                                       [link("r1", mie, mid), link("r2", mid, ao)]))
    assert report.rules_fired() == {"level"}
    assert "states no level" in report.errors()[0].message


def test_an_adverse_outcome_below_organ_level_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Reduced testosterone synthesis", KeyEventRole.AO, "Cellular")
    report = validate_structure(record([mie, ao], [link("r1", mie, ao)]))
    assert report.rules_fired() == {"level"}
    assert "organ level or above" in report.errors()[0].message


def test_a_relationship_not_titled_x_leads_to_y_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Impaired fertility", KeyEventRole.AO, "Individual")
    report = validate_structure(record(
        [mie, ao], [link("r1", mie, ao, title="CYP17 and fertility")]))
    assert report.rules_fired() == {"ker_title"}
    assert "X leads to Y" in report.errors()[0].message


def test_a_title_naming_the_wrong_pair_is_a_warning_not_an_error():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Impaired fertility", KeyEventRole.AO, "Individual")
    report = validate_structure(record(
        [mie, ao],
        [link("r1", mie, ao, title="Something else leads to another thing")]))
    assert [v.severity for v in report.violations] == [Severity.WARNING]
    assert report.valid() is True


def test_an_over_long_short_name_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Impaired fertility", KeyEventRole.AO, "Individual")
    mie.structure.short_name = "x" * 200
    report = validate_structure(record([mie, ao], [link("r1", mie, ao)]))
    assert report.rules_fired() == {"short_name"}
    assert "AOP-Wiki allows 80" in report.errors()[0].message


def test_a_title_outside_the_template_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Impaired fertility", KeyEventRole.AO, "Individual")
    report = validate_structure(record([mie, ao], [link("r1", mie, ao)],
                                       title="CYP17 and fertility"))
    assert report.rules_fired() == {"title_template"}


def test_an_aop_with_no_initiating_event_or_outcome_is_flagged():
    a = ke("k1", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    b = ke("k2", "Reduced spermatocyte number", KeyEventRole.KE, "Tissue")
    report = validate_structure(record([a, b], [link("r1", a, b)]))
    assert report.rules_fired() == {"path"}
    assert len(report.errors()) == 2


# ── export readiness, which is the narrower question ─────────────────────────

def test_export_readiness_names_the_unassessed_relationships():
    from backend.assessment.aop_structure_rules import readiness_blockers

    valid = _valid()
    blockers = readiness_blockers(valid)
    assert any("not assessed" in b for b in blockers)
    assert all("template" not in b for b in blockers)


def test_a_fully_assessed_valid_aop_is_export_ready():
    from backend.assessment.aop_structure_rules import readiness_blockers
    from backend.models.aop import LinkStatus

    valid = _valid()
    for index, lk in enumerate(valid.ker_links):
        lk.status = LinkStatus.DONE
        lk.evaluation_id = f"e-{index}"
    assert readiness_blockers(valid) == []
