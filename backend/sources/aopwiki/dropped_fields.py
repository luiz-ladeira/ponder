"""
NA-08: the fields the parser read past, each with a reader.

The XSD declares them (``schema/aop-wiki.xsd``) and the parser built its
structures without them, so the information was in the snapshot and absent from
every Ponder record. Measured on the pinned snapshot, the loss is not small:
1,636 non-empty ``references``, 605 non-empty ``measurement-methodology``
(parsed and then discarded at the display layer), 331 adverse-outcome
``examples``, 288 ``evidence-collection-strategy`` and 132 AOP
``development-strategy``.

Three of the fields NA-08 names — ``associated-tests``, ``regulatory-relevance``
and a ``contributors`` element — have ZERO occurrences in that snapshot. They
are optional in the XSD and the wiki's export never populates them today. They
get readers anyway, because "the field is always empty" and "nothing reads the
field" are indistinguishable until one of them is written down, and a reader is
how this one is.

Each reader is a pure function of an element. Nothing here builds a model, so
the Phase 3 lane can add the model fields without this module changing.
"""

from __future__ import annotations

from lxml import etree

#: The AOP-Wiki XML namespace map the snapshot parser uses.
_NS = {"a": "http://www.aopkb.org/aop-xml"}


def _find(el, tag: str):
    """A child by tag, with the namespace and without it. ``None`` when absent."""
    if el is None:
        return None
    found = el.find(f"a:{tag}", _NS)
    return found if found is not None else el.find(tag)


def _text(el, tag: str) -> str:
    child = _find(el, tag)
    if child is None:
        return ""
    return "".join(child.itertext()).strip()


def _children_text(el, container: str, item: str) -> tuple[str, ...]:
    """The text of every ``item`` inside ``container``, in document order."""
    holder = _find(el, container)
    if holder is None:
        return ()
    out = []
    for child in holder:
        tag = child.tag.split("}")[-1] if isinstance(child.tag, str) else ""
        if tag == item:
            text = "".join(child.itertext()).strip()
            if text:
                out.append(text)
    return tuple(out)


# ── key event ─────────────────────────────────────────────────────────────────

def ke_references(el) -> str:
    """``<references>`` on a key event. 1,636 non-empty in the pinned snapshot."""
    return _text(el, "references")


def ke_associated_tests(el) -> str:
    """``<associated-tests>`` on a key event (``aop-wiki.xsd:307``).

    Zero occurrences in the pinned snapshot: optional in the schema and never
    populated by the export today. The reader exists so that the day it is
    populated, Ponder reads it instead of discovering the gap.
    """
    return _text(el, "associated-tests")


def ke_measurement_methodology(el) -> str:
    """``<measurement-methodology>``. 605 non-empty in the pinned snapshot.

    Already parsed before NA-08 and then dropped at the display layer, which is
    the one failure mode worse than not parsing it: the record carried it and
    no reader ever showed it.
    """
    return _text(el, "measurement-methodology")


def ke_biological_events(el) -> tuple[dict, ...]:
    """``<biological-events>`` (``aop-wiki.xsd:308-320``), for NO-03.

    Each event carries ``action-id`` (required), ``object-id`` and
    ``process-id`` (both optional), as GUIDs into the snapshot's vocabulary.
    They are returned as found; resolving a GUID to a term is the ontology
    layer's job, not the parser's.
    """
    holder = _find(el, "biological-events")
    if holder is None:
        return ()
    out = []
    for child in holder:
        tag = child.tag.split("}")[-1] if isinstance(child.tag, str) else ""
        if tag != "biological-event":
            continue
        out.append({
            "action_id": child.get("action-id") or "",
            "object_id": child.get("object-id") or "",
            "process_id": child.get("process-id") or "",
        })
    return tuple(out)


# ── AOP ───────────────────────────────────────────────────────────────────────

def aop_development_strategy(el) -> str:
    """``<development-strategy>`` on an AOP. 132 non-empty in the pinned snapshot."""
    return _text(el, "development-strategy")


def aop_coaches(el) -> tuple[str, ...]:
    """``<coaches>/<coach>`` on an AOP (``aop-wiki.xsd:433``).

    599 ``<coaches>`` elements in the pinned snapshot, every one of them empty
    of text at the container level — the names, when present, are in the
    ``<coach>`` children, which is why the reader descends instead of taking
    the container's text.
    """
    return _children_text(el, "coaches", "coach")


def aop_contributors(el) -> tuple[str, ...]:
    """Who worked on an AOP, from the elements the XSD actually declares.

    There is NO ``<contributors>`` element in ``aop-wiki.xsd``. What exists is
    ``<authors>`` and ``<point-of-contact>`` (lines 431-432) and ``<coaches>``
    (433). Rather than read a field that does not exist, this returns the three
    that do, each labelled, so a caller that wanted "contributors" gets the
    people and not an empty string.
    """
    out = []
    poc = _text(el, "point-of-contact")
    if poc:
        out.append(f"point-of-contact: {poc}")
    authors = _text(el, "authors")
    if authors:
        out.append(f"authors: {authors}")
    out.extend(f"coach: {c}" for c in aop_coaches(el))
    return tuple(out)


# ── adverse outcome ───────────────────────────────────────────────────────────

def ao_examples(el) -> tuple[str, ...]:
    """``<adverse-outcome>/<examples>``. 331 non-empty in the pinned snapshot.

    One AOP may declare several adverse outcomes, so this returns one string per
    outcome rather than concatenating them: a reader cannot otherwise tell which
    outcome an example belongs to.
    """
    return tuple(
        text for text in (_text(ao, "examples") for ao in _adverse_outcomes(el))
        if text)


def ao_regulatory_relevance(el) -> tuple[str, ...]:
    """``<adverse-outcome>/<regulatory-relevance>`` (``aop-wiki.xsd:476``).

    Zero occurrences in the pinned snapshot; optional in the schema. Read for
    the same reason as ``associated-tests``.
    """
    return tuple(
        text for text in
        (_text(ao, "regulatory-relevance") for ao in _adverse_outcomes(el))
        if text)


def _adverse_outcomes(el) -> list:
    if el is None:
        return []
    found = el.findall("a:adverse-outcome", _NS)
    return found if found else el.findall("adverse-outcome")


# ── KER ───────────────────────────────────────────────────────────────────────

def ker_references(el) -> str:
    """``<references>`` on a relationship (``aop-wiki.xsd:546``)."""
    return _text(el, "references")


def ker_evidence_collection_strategy(el) -> str:
    """``<evidence-collection-strategy>``. 288 non-empty in the pinned snapshot."""
    return _text(el, "evidence-collection-strategy")


#: Every field NA-08 names, and the function that reads it. The test asserts
#: that this table is complete and that each entry is callable, so a field
#: added to NA-08 without a reader fails rather than being forgotten.
READERS: dict[str, object] = {
    "ke.references": ke_references,
    "ke.associated-tests": ke_associated_tests,
    "ke.measurement-methodology": ke_measurement_methodology,
    "ke.biological-events": ke_biological_events,
    "aop.development-strategy": aop_development_strategy,
    "aop.coaches": aop_coaches,
    "aop.contributors": aop_contributors,
    "ao.examples": ao_examples,
    "ao.regulatory-relevance": ao_regulatory_relevance,
    "ker.references": ker_references,
    "ker.evidence-collection-strategy": ker_evidence_collection_strategy,
}
