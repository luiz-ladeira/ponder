"""The tables the AOP assessment screen is made of (NH-17, NH-05, NH-06).

Six tables, built from records that already exist and never from a fresh model
call:

``table1`` / ``table3``
    Annex 1\u2019s biological-plausibility and empirical-support tables, one row
    per relationship. The call and its rationale are COPIED from the child KER
    evaluation and are read-only here \u2014 a relationship is rated on its own
    page, by the KER engine, and a second editable copy at AOP level is a
    second verdict with no rubric behind it.
``table2``
    Annex 1\u2019s essentiality table, with exactly ONE row for the whole AOP.
    Handbook \u00a74B puts the call at AOP level and Annex 1 footnote 5 asks for
    one rationale; the per-key-event manipulation evidence sits beneath it and
    carries no rating of its own, which is a property of the model classes in
    ``backend.models.aop`` and not a convention here.
``table5``
    The \u00a74C summary: every relationship\u2019s two calls side by side with the
    single essentiality call. It summarises; it does not roll up. There is no
    AOP-wide High/Moderate/Low anywhere in this module, and a test asserts the
    absence over the rendered payload.
``table6`` (NH-05)
    The concordance table. Every value is lifted verbatim from a
    ``StudyEvidenceRecord`` field \u2014 dose, time, incidence \u2014 with the span
    that grounds it. Nothing is computed, nothing is converted, nothing is
    estimated: :func:`table6_values` returns every value the table emits so a
    test can assert that each one is present in the records.
``table7`` (NH-06)
    Known modulating factors, gathered from each relationship\u2019s own
    modulating-factors table (``TopicResult.table_rows`` of the
    ``modulating_factors`` topic, \u00a73I). One row per factor: two
    relationships sharing a factor produce ONE row naming both, because the
    AOP-level question is which factors modulate this pathway, and the same
    factor reported twice reads as two.

Each row carries the child evaluation id and version it rests on, which is the
NH-17 acceptance clause and also the only way a reader can tell a table built
before a re-assessment from one built after it.
"""
from __future__ import annotations

import re
from typing import Any

from backend.export.source_licence import (
    for_source_paper, locator, quote_for_release)
from backend.models.aop import AopEvaluationRecord, AopKerLink

#: Handbook anchors, quoted the way the rest of the codebase quotes them.
HANDBOOK_ANCHORS = {
    "table1": "Annex 1, item 1 (p.45) \u2014 biological plausibility of the KER",
    "table2": "Annex 1, item 2; \u00a74B and Annex 1 footnote 5 \u2014 essentiality, "
              "one call for the whole AOP",
    "table3": "Annex 1, item 3 (p.47) \u2014 empirical support for the KER",
    "table5": "\u00a74C \u2014 weight-of-evidence summary (narrative; no AOP-level "
              "confidence call)",
    "table6": "\u00a74C \u2014 concordance of empirical observations across the "
              "pathway",
    "table7": "\u00a74D \u2014 known modulating factors",
}


def _child(children: dict, link: AopKerLink):
    return children.get(link.evaluation_id) if link.evaluation_id else None


def _provenance(link: AopKerLink, child) -> dict:
    """What this row rests on. Present on every row, including an empty one."""
    return {
        "ker_id": link.ker_id,
        "evaluation_id": link.evaluation_id or "",
        "evaluation_version": int(getattr(child, "version", 0) or 0),
        "assessed": link.is_assessed(),
        "status_note": link.status_note(),
        "adjacency": link.adjacency.value,
        "origin": link.origin.value,
    }


def _topic(child, key: str):
    if child is None:
        return None
    return (getattr(child, "topic_results", {}) or {}).get(key)


def _call_row(record: AopEvaluationRecord, link: AopKerLink, child,
              topic_key: str) -> dict:
    topic = _topic(child, topic_key)
    up, dn = record.link_endpoints(link)
    return {
        **_provenance(link, child),
        "title": link.title or (f"{up.title} leads to {dn.title}"
                                if up and dn else ""),
        "upstream": up.title if up else link.upstream_ke_id,
        "downstream": dn.title if dn else link.downstream_ke_id,
        "call": (topic.rating.value if topic is not None and topic.rating
                 else "Not Specified"),
        "rationale": (topic.narrative if topic is not None else ""),
        "uncertainties": (topic.uncertainties if topic is not None else ""),
        "editable": False,
        "edit_note": "Assessed on the KER page; read-only here.",
    }


def build_table1(record: AopEvaluationRecord, children: dict) -> dict:
    rows = [_call_row(record, link, _child(children, link),
                      "biological_plausibility")
            for link in record.ker_links]
    return {"id": "table1", "title": "Biological plausibility of each KER",
            "anchor": HANDBOOK_ANCHORS["table1"], "rows": rows}


def build_table3(record: AopEvaluationRecord, children: dict) -> dict:
    rows = [_call_row(record, link, _child(children, link), "empirical_support")
            for link in record.ker_links]
    return {"id": "table3", "title": "Empirical support for each KER",
            "anchor": HANDBOOK_ANCHORS["table3"], "rows": rows}


def build_table2(record: AopEvaluationRecord) -> dict:
    """Essentiality: ONE row, for the AOP.

    The per-key-event evidence travels beneath the row as evidence and not as
    rows of their own, because a row per key event is a rating per key event
    the moment anybody reads a column header.
    """
    ess = record.essentiality
    evidence = [{
        "ke_id": item.ke_id,
        "ke_title": item.ke_title,
        "study_type": item.study_type,
        "what_was_manipulated": item.what_was_manipulated,
        "observed_impact": item.observed_impact,
        "statement_ids": list(item.statement_ids),
        "has_no_data": item.has_no_data,
        "discordant": item.discordant,
    } for item in ess.evidence]
    return {
        "id": "table2",
        "title": "Essentiality of the key events",
        "anchor": HANDBOOK_ANCHORS["table2"],
        "rows": [{
            "aop_id": record.aop_id,
            "scope": "the entire AOP",
            "call": ess.confidence.value,
            "rationale": ess.rationale,
            "uncertainties": ess.uncertainties,
            "kes_without_data": ess.kes_without_data(),
            "abstention_kind": ess.abstention_kind or "",
            "evidence": evidence,
            "evaluation_id": "",
            "evaluation_version": 0,
            "rests_on": "the AOP record itself (\u00a74B is an AOP-level call)",
        }],
    }


def build_table5(record: AopEvaluationRecord, children: dict) -> dict:
    """The \u00a74C summary. Two calls per relationship, one essentiality call.

    Deliberately carries no aggregate. The Handbook integrates the component
    calls through narrative, and a column holding a single High/Moderate/Low
    for the pathway is the KER-level roll-up repeated one layer up.
    """
    rows = []
    for link in record.ker_links:
        child = _child(children, link)
        bp = _topic(child, "biological_plausibility")
        es = _topic(child, "empirical_support")
        up, dn = record.link_endpoints(link)
        rows.append({
            **_provenance(link, child),
            "title": link.title or (f"{up.title} leads to {dn.title}"
                                    if up and dn else ""),
            "biological_plausibility": (bp.rating.value if bp is not None
                                        and bp.rating else "Not Specified"),
            "empirical_support": (es.rating.value if es is not None
                                  and es.rating else "Not Specified"),
        })
    return {
        "id": "table5",
        "title": "Summary of the weight of evidence",
        "anchor": HANDBOOK_ANCHORS["table5"],
        "rows": rows,
        "essentiality_call": record.essentiality.confidence.value,
        "note": ("Handbook \u00a74C integrates these calls in narrative. No "
                 "AOP-wide confidence value is produced, here or anywhere "
                 "else in Ponder."),
    }


# ── NH-05: Table 6, the concordance table ────────────────────────────────────

#: The three concordance dimensions, with the ``StudyEvidenceRecord`` field
#: each is read from for the upstream and the downstream event.
_DIMENSIONS = (("dose", "up_dose", "dn_dose", "up_dose_span", "dn_dose_span"),
               ("time", "up_time", "dn_time", "up_time_span", "dn_time_span"),
               ("incidence", "up_incidence", "dn_incidence",
                "up_incidence_span", "dn_incidence_span"))


def _cell(study, value_field: str, span_field: str, effect: bool,
          licence=None) -> dict:
    """One cell, verbatim, or an explicit absence.

    ``value`` is the stored string and nothing else: no rounding, no unit
    conversion, no \u201cabout\u201d. A missing value is reported as missing,
    because a blank cell in a concordance table is read as \u201cnot measured\u201d
    and an invented one is read as a measurement.
    """
    value = getattr(study, value_field, None)
    span = getattr(study, span_field, None)
    return {
        "value": value if value else None,
        "reported": bool(value),
        "effect": bool(effect),
        # ``verbatim_quote`` is the span's stored text, never regenerated
        # (``PassageSpan``). The cell shows the value and the sentence it was
        # read from, so a reader can check the number without leaving the row.
        "span_quote": (quote_for_release(getattr(span, "verbatim_quote", ""), licence)
                       if span is not None else ""),
        "pmcid": study.pmcid,
        # QL-2: where to verify the full quote at its source (the cell shows a
        # cut quote unless the licence allows it in full).
        "locator": (locator(span) if span is not None
                    and getattr(span, "verbatim_quote", "") else None),
    }


def build_table6(record: AopEvaluationRecord, children: dict) -> dict:
    """Dose, time and incidence per key event, per study.

    One row per (study, experimental arm) pair, one column group per key
    event. A key event that is the downstream end of one relationship and the
    upstream end of the next is filled from whichever record measured it, and
    a disagreement between two records is kept as two values rather than
    reconciled: reconciling is estimating.
    """
    order = {ke.id: index for index, ke in enumerate(record.key_events)}
    rows: dict[tuple, dict] = {}
    for link in record.ker_links:
        child = _child(children, link)
        if child is None:
            continue
        for study in getattr(child, "study_records", []) or []:
            licence = for_source_paper(
                study.pmcid, getattr(child, "articles_metadata", None)).licence
            key = (study.pmcid, study.species or "", study.sex or "",
                   study.life_stage or "", study.stressor or "",
                   study.up_arm or "", study.dn_arm or "")
            row = rows.setdefault(key, {
                "pmcid": study.pmcid,
                "species": study.species or "",
                "sex": study.sex or "",
                "life_stage": study.life_stage or "",
                "stressor": study.stressor or "",
                "up_arm": study.up_arm or "",
                "dn_arm": study.dn_arm or "",
                "n_subjects": study.n_subjects or "",
                "same_experiment": study.same_experiment,
                "domain_scope": study.domain_scope or "",
                "cells": {},
                "rests_on": [],
            })
            provenance = _provenance(link, child)
            if provenance not in row["rests_on"]:
                row["rests_on"].append(provenance)
            for ke_id, effect, which in (
                    (link.upstream_ke_id, study.up_effect, "up"),
                    (link.downstream_ke_id, study.dn_effect, "dn")):
                if not ke_id:
                    continue
                cell = row["cells"].setdefault(ke_id, {})
                for name, up_field, dn_field, up_span, dn_span in _DIMENSIONS:
                    field = up_field if which == "up" else dn_field
                    span = up_span if which == "up" else dn_span
                    new = _cell(study, field, span, effect, licence)
                    old = cell.get(name)
                    if old is None or (not old["reported"] and new["reported"]):
                        cell[name] = new
                    elif (old["reported"] and new["reported"]
                            and old["value"] != new["value"]):
                        # Two records measured the same event in the same arm
                        # and disagree. Both are shown; picking one is a
                        # judgement nobody made.
                        old.setdefault("also", [])
                        if new["value"] not in old["also"]:
                            old["also"].append(new["value"])
    ordered = sorted(rows.values(),
                     key=lambda r: (r["species"], r["pmcid"], r["up_arm"]))
    return {
        "id": "table6",
        "title": "Concordance of empirical observations across the pathway",
        "anchor": HANDBOOK_ANCHORS["table6"],
        "key_events": [{"id": ke.id, "title": ke.title, "role": ke.role.value,
                        "order": order.get(ke.id, 0)}
                       for ke in record.key_events],
        "rows": ordered,
        "note": ("Every value is copied verbatim from a study record field "
                 "with its own verified span. Ponder does not estimate, "
                 "convert or interpolate a value for this table; an event "
                 "with no measurement in a study is shown as not reported."),
    }


def table6_values(table: dict) -> list[str]:
    """Every value the table shows, for the test that none was invented."""
    out: list[str] = []
    for row in table.get("rows", []):
        for cell in row.get("cells", {}).values():
            for dimension in cell.values():
                if dimension.get("value"):
                    out.append(dimension["value"])
                out.extend(dimension.get("also", []))
    return out


# ── NH-06: Table 7, modulating factors ───────────────────────────────────────

def _factor_key(name: str) -> str:
    """What makes two factors the same factor.

    Case and surrounding punctuation only. Not a synonym table: deciding that
    \u201chypothyroidism\u201d and \u201clow thyroid hormone\u201d are one factor is a
    judgement, and a merge nobody can see is worse than two rows.
    """
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


def build_table7(record: AopEvaluationRecord, children: dict) -> dict:
    """One row per modulating factor, naming every relationship that reports it."""
    merged: dict[str, dict[str, Any]] = {}
    for link in record.ker_links:
        child = _child(children, link)
        topic = _topic(child, "modulating_factors")
        if topic is None:
            continue
        for raw in topic.table_rows or []:
            name = str(raw.get("factor") or "").strip()
            if not name:
                continue
            key = _factor_key(name)
            row = merged.setdefault(key, {
                "factor": name,
                "details": [],
                "effects": [],
                "references": [],
                "kers": [],
                "rests_on": [],
            })
            detail = str(raw.get("details") or "").strip()
            effect = str(raw.get("effect_on_ker") or "").strip()
            if detail and detail not in row["details"]:
                row["details"].append(detail)
            if effect:
                entry = {"ker_id": link.ker_id, "effect": effect}
                if entry not in row["effects"]:
                    row["effects"].append(entry)
            for ref in _references(raw.get("references")):
                if ref not in row["references"]:
                    row["references"].append(ref)
            if link.ker_id not in row["kers"]:
                row["kers"].append(link.ker_id)
            provenance = _provenance(link, child)
            if provenance not in row["rests_on"]:
                row["rests_on"].append(provenance)
    rows = sorted(merged.values(), key=lambda r: r["factor"].lower())
    return {
        "id": "table7",
        "title": "Known modulating factors",
        "anchor": HANDBOOK_ANCHORS["table7"],
        "rows": rows,
        "note": ("A factor reported by more than one relationship is one row "
                 "naming each of them. Factors are matched on their name; "
                 "two differently named factors are never merged."),
    }


def _references(raw) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [r.strip() for r in re.split(r"[;\n]", raw) if r.strip()]
    if isinstance(raw, (list, tuple)):
        return [str(r).strip() for r in raw if str(r).strip()]
    return [str(raw)]


__all__ = ["HANDBOOK_ANCHORS", "build_table1", "build_table2", "build_table3",
           "build_table5", "build_table6", "build_table7", "table6_values"]
