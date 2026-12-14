"""The AOP assessment screen\u2019s payload, in Handbook order 4A\u20134G (NH-17).

One function builds the whole screen, server-side, because the ordering is a
Handbook fact and a front end that assembles sections in its own order will
eventually assemble them in a different one. \u00a74 of the Developers\u2019
Handbook runs:

    4A  Domain of applicability
    4B  Essentiality of the key events
    4C  Weight of evidence summary
    4D  Known modulating factors
    4E  Quantitative considerations
    4F  Considerations for potential applications
    4G  References

Three properties this payload is built to carry, each of which is an
acceptance clause rather than a nicety:

1. **No AOP-wide confidence call exists anywhere in it.** \u00a74C integrates the
   component calls in narrative; the only rated AOP topic is essentiality
   (\u00a74B). :func:`aop_wide_call_fields` walks the finished payload looking
   for one, and returns what it finds, so the test is over the thing that is
   actually sent rather than over the code that built it.
2. **Every block names the KER evaluation it rests on, with its version.**
   A block whose child evaluation has been re-assessed since is marked
   ``stale`` \u2014 not refreshed, because refreshing silently would change what
   a reader is looking at while they look at it.
3. **A KER call is read-only here.** Each row says so and says where it is
   editable. The KER page is where a relationship is assessed; an editable
   copy at AOP level is a second verdict with no rubric behind it.

The independence banner (NH-22) and the source labels (NA-21) come from Phase
3\u2019s ``policy_text`` and ``source_labels`` modules. Where those are not yet
present, this module says so in the payload rather than inventing wording:
a banner Ponder wrote for itself is exactly the claim NH-22 exists to stop.
"""
from __future__ import annotations

import logging

from backend.assessment.aop_structure_rules import validate_structure
from backend.models.aop import AopEvaluationRecord
from backend.synthesis.aop_tables import (
    build_table1,
    build_table2,
    build_table3,
    build_table5,
    build_table6,
    build_table7,
)

log = logging.getLogger(__name__)

#: ``(section, label, topic key)`` in the Handbook's own order. 4G has no
#: topic: its references are assembled from what the other sections cite.
SECTION_ORDER: tuple[tuple[str, str, str], ...] = (
    ("4A", "Domain of applicability", "aop_domain_of_applicability"),
    ("4B", "Essentiality of the key events", "key_event_essentiality"),
    ("4C", "Weight of evidence summary", "aop_weight_of_evidence"),
    ("4D", "Known modulating factors", "aop_known_modulating_factors"),
    ("4E", "Quantitative considerations", "aop_quantitative_considerations"),
    ("4F", "Considerations for potential applications", "potential_applications"),
    ("4G", "References", ""),
)

#: Which tables belong under which section.
_SECTION_TABLES: dict[str, tuple[str, ...]] = {
    "4B": ("table2",),
    "4C": ("table1", "table3", "table5", "table6"),
    "4D": ("table7",),
}

_FALLBACK_BANNER = (
    "Ponder is an independent research tool. It is not AOP-Wiki, not the "
    "OECD, and not affiliated with either; nothing it produces is review, "
    "endorsement or approval by any body.")


def independence_banner() -> dict:
    """The fixed independence statement (NH-22), from the module that owns it."""
    try:
        from backend.synthesis import policy_text

        for name in ("INDEPENDENCE_STATEMENT", "independence_statement"):
            value = getattr(policy_text, name, None)
            if callable(value):
                return {"text": value(), "source": "policy_text (NH-22)"}
            if isinstance(value, str) and value.strip():
                return {"text": value, "source": "policy_text (NH-22)"}
    except ImportError:
        pass
    return {"text": _FALLBACK_BANNER,
            "source": "fallback \u2014 NH-22's policy_text is not present in "
                      "this build, so this wording is Ponder's own and must "
                      "be replaced by the fixed statement before release"}


def source_label(obj) -> dict:
    """The NA-21 source and status label for one record, when available."""
    try:
        from backend.synthesis import source_labels

        builder = getattr(source_labels, "label_for", None)
        if callable(builder):
            return {"label": builder(obj), "source": "source_labels (NA-21)"}
    except ImportError:
        pass
    ref = getattr(obj, "source_ref", None)
    return {"label": "", "source": "source_labels (NA-21) not present",
            "has_source_ref": ref is not None}


def _topic_block(record: AopEvaluationRecord, key: str) -> dict:
    topic = (record.aop_topic_results or {}).get(key)
    if topic is None:
        return {"present": False, "rating": None, "narrative": "",
                "uncertainties": "", "statement_ids": []}
    return {
        "present": True,
        # Only essentiality is rated, and the registry is what says so.
        "rating": topic.rating.value if topic.rating else None,
        "narrative": topic.narrative,
        "uncertainties": topic.uncertainties,
        "statement_ids": list(topic.supporting_statement_ids),
    }


def _rests_on(record: AopEvaluationRecord, children: dict) -> list[dict]:
    """Every child evaluation this screen reads, with its version and staleness."""
    out = []
    for link in record.ker_links:
        child = children.get(link.evaluation_id) if link.evaluation_id else None
        out.append({
            "ker_id": link.ker_id,
            "evaluation_id": link.evaluation_id or "",
            "evaluation_version": int(getattr(child, "version", 0) or 0),
            "assessed": link.is_assessed(),
            "status_note": link.status_note(),
            "stale": _is_stale(link, child),
            "ratings_stale": bool(getattr(child, "ratings_stale", False)),
        })
    return out


def _is_stale(link, child) -> bool:
    """True when the child evaluation has moved on from what the AOP copied.

    The AOP record keeps each relationship's three ratings beside the link so
    the panel renders without loading every child. A re-assessment rewrites
    the child and leaves that copy behind, so the comparison is between the
    copy and the record \u2014 which is the only place the difference exists.
    """
    if child is None:
        return False
    if getattr(child, "ratings_stale", False):
        return True
    copied = dict(link.ratings or {})
    if not copied:
        return False
    for key, value in copied.items():
        topic = (getattr(child, "topic_results", {}) or {}).get(key)
        current = topic.rating.value if topic is not None and topic.rating else None
        if current is not None and str(value) != str(current):
            return True
    return False


def _references(record: AopEvaluationRecord, children: dict) -> list[dict]:
    """\u00a74G: what the sections above actually cite.

    Assembled from the child evaluations' article metadata, de-duplicated by
    PMCID. NH-14 narrows this further to what the AOP page itself cites; until
    it lands, this is the union of the citeable material behind the blocks on
    this screen, and says so.
    """
    seen: dict[str, dict] = {}
    for link in record.ker_links:
        child = children.get(link.evaluation_id) if link.evaluation_id else None
        for article in (getattr(child, "articles_metadata", []) or []):
            key = str(article.get("pmcid") or article.get("pmid") or
                      article.get("doi") or article.get("title") or "")
            if not key:
                continue
            entry = seen.setdefault(key, {**article, "cited_by_kers": []})
            if link.ker_id not in entry["cited_by_kers"]:
                entry["cited_by_kers"].append(link.ker_id)
    return sorted(seen.values(), key=lambda a: str(a.get("title", "")))


def build_assessment_view(record: AopEvaluationRecord, children: dict,
                          *, stale_authored: list[dict] | None = None) -> dict:
    """The whole screen, in Handbook order, from records only."""
    tables = {
        "table1": build_table1(record, children),
        "table2": build_table2(record),
        "table3": build_table3(record, children),
        "table5": build_table5(record, children),
        "table6": build_table6(record, children),
        "table7": build_table7(record, children),
    }
    rests_on = _rests_on(record, children)
    sections = []
    for number, label, topic_key in SECTION_ORDER:
        block = {
            "section": number,
            "label": label,
            "topic_key": topic_key,
            "tables": [tables[name] for name in _SECTION_TABLES.get(number, ())],
            "rests_on": rests_on,
        }
        if topic_key:
            block.update(_topic_block(record, topic_key))
        else:
            block.update({"present": True, "rating": None, "narrative": "",
                          "uncertainties": "", "statement_ids": [],
                          "references": _references(record, children)})
        sections.append(block)
    structure = validate_structure(record)
    return {
        "aop_eval_id": record.id,
        "aop_id": record.aop_id,
        "title": record.title,
        "origin": record.origin.value,
        "version": record.version,
        "snapshot_version": record.snapshot_version,
        "banner": independence_banner(),
        "source_label": source_label(record),
        "sections": sections,
        "tables": tables,
        "rests_on": rests_on,
        "stale_kers": [r for r in rests_on if r["stale"]],
        "stale_authored": list(stale_authored or []),
        "structure": structure.as_dict(),
        "ker_calls_editable_here": False,
        "ker_calls_edit_location": (
            "Each relationship is assessed on its own KER page; the calls "
            "shown here are read-only copies of that assessment."),
        "essentiality_is_the_only_rated_topic": True,
    }


#: Keys that would hold an AOP-wide confidence call if one existed. Checked by
#: name over the finished payload, because the clause is about what reaches
#: the screen and not about which function produced it.
_FORBIDDEN_KEYS = ("overall_confidence", "aop_confidence", "overall_rating",
                   "aop_rating", "overall_woe", "aop_woe", "confidence_overall",
                   "rolled_up", "rollup")


def aop_wide_call_fields(payload) -> list[str]:
    """Any AOP-wide High/Moderate/Low in this payload, by path. Empty is the rule.

    Essentiality is exempt: \u00a74B's single call IS an AOP-level confidence
    value, and it is the only one the Handbook defines.
    """
    found: list[str] = []

    def walk(node, path: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                here = f"{path}.{key}" if path else key
                if any(bad in key.lower() for bad in _FORBIDDEN_KEYS):
                    found.append(here)
                walk(value, here)
        elif isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, f"{path}[{index}]")

    walk(payload, "")
    return found


__all__ = ["SECTION_ORDER", "aop_wide_call_fields", "build_assessment_view",
           "independence_banner", "source_label"]
