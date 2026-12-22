"""Key event components: object, process and action (NH-12).

The AOP-Wiki XSD is the authority here and it is in this repository. Under
``key-event`` it defines ``biological-events/biological-event`` with three
attributes (``reference/aop-wiki.xsd``, lines 304-317)::

    <xs:attribute name="object-id"  type="guid" use="optional" />
    <xs:attribute name="process-id" type="guid" use="optional" />
    <xs:attribute name="action-id"  type="guid" use="required" />

So the action is REQUIRED and the other two are optional. That is the first
rule enforced below, and it is a schema rule rather than a Ponder preference:
an event component without an action does not describe a change in anything.

The second rule is Ponder's. The three terms are references to the snapshot's
own document-level vocabularies — ``<biological-object>``, ``<biological-
process>`` and ``<biological-action>``, each a ``biological-term-type`` with a
source and a source-id — so a component is built by LOOKUP, never by a model
writing a CURIE. A model-emitted ``GO:0006915`` looks exactly like a resolved
term and is the kind of error nothing downstream can detect: it exports as an
ontology annotation, it is indexed as one, and it is wrong. Every term here
therefore arrives through :class:`ComponentVocabulary`, which can only return
terms that are in a pinned vocabulary, and an unresolved term is a refusal.

"A fixed list" for the action, concretely: the list of ``<biological-action>``
terms in the loaded AOP-Wiki snapshot. Pinning it to the snapshot rather than
to a constant in this file means the list moves when the release moves, and
that a term is accepted here if and only if an export can reference it.
"""
from __future__ import annotations

import logging
from collections.abc import Iterable

from pydantic import BaseModel, Field

from .xsd_types import BiologicalTermRef

log = logging.getLogger(__name__)

#: The three slots, in the XSD's own order.
COMPONENT_SLOTS: tuple[str, ...] = ("object", "process", "action")


class ComponentRejected(ValueError):
    """A component the save path refuses, with the reason a person reads."""


class ComponentTerm(BaseModel):
    """One resolved vocabulary term.

    ``term_id`` is the snapshot's GUID for the term, which is what the XML
    export writes into ``object-id`` / ``process-id`` / ``action-id``.
    ``source`` and ``source_id`` are the ontology the term came from and its
    identifier there, kept beside the label rather than instead of it: a label
    alone cannot be de-duplicated and an identifier alone cannot be read.
    """
    term_id: str
    name: str
    source: str | None = None
    source_id: str | None = None

    def as_term_ref(self) -> BiologicalTermRef:
        return BiologicalTermRef(name=self.name, source=self.source,
                                 source_id=self.source_id)


class EventComponent(BaseModel):
    """One ``biological-event`` of a key event: action, and optionally what it acts on."""
    action: ComponentTerm
    process: ComponentTerm | None = None
    object: ComponentTerm | None = None

    def label(self) -> str:
        """The component as a reader sees it, in AOP-Wiki's own word order."""
        parts = [t.name for t in (self.object, self.process) if t is not None]
        parts.append(self.action.name)
        return ", ".join(parts)


class ComponentVocabulary:
    """The terms a component may reference, by slot.

    Built from a pinned source — the loaded snapshot, or an ontology subset
    (OD-09 A) — and never from model output. ``resolve`` is deliberately the
    only way in: a caller that wants a term it cannot resolve has found a gap
    in the vocabulary, which is a different problem from a typo and is treated
    as one.
    """

    def __init__(self, terms: dict[str, Iterable[ComponentTerm]] | None = None,
                 *, release: str = "") -> None:
        self.release = release
        self._by_slot: dict[str, dict[str, ComponentTerm]] = {
            slot: {} for slot in COMPONENT_SLOTS}
        for slot, items in (terms or {}).items():
            for term in items:
                self.add(slot, term)

    def add(self, slot: str, term: ComponentTerm) -> None:
        if slot not in COMPONENT_SLOTS:
            raise ValueError(f"unknown component slot: {slot}")
        table = self._by_slot[slot]
        for key in self._keys(term):
            table[key] = term

    @staticmethod
    def _keys(term: ComponentTerm) -> list[str]:
        """Every string a caller may legitimately hold this term by.

        The GUID, the ontology identifier and the label, lower-cased. Not a
        fuzzy match: a near-miss resolving to a neighbouring term is the
        failure this module exists to prevent.
        """
        keys = [term.term_id, term.name.strip().lower()]
        if term.source_id:
            keys.append(term.source_id.strip().lower())
            if term.source:
                keys.append(f"{term.source.strip().lower()}:"
                            f"{term.source_id.strip().lower()}")
        return [k for k in keys if k]

    def resolve(self, slot: str, value: str | None) -> ComponentTerm | None:
        if not value:
            return None
        return self._by_slot[slot].get(str(value).strip().lower()) \
            or self._by_slot[slot].get(str(value).strip())

    def actions(self) -> list[ComponentTerm]:
        """The fixed action list, as the editor's picker shows it."""
        seen: dict[str, ComponentTerm] = {}
        for term in self._by_slot["action"].values():
            seen[term.term_id] = term
        return sorted(seen.values(), key=lambda t: t.name.lower())

    def size(self, slot: str) -> int:
        return len({t.term_id for t in self._by_slot[slot].values()})


def vocabulary_from_snapshot(snapshot, *, release: str = "") -> ComponentVocabulary:
    """Index the snapshot's three document-level component vocabularies.

    Reads the parsed tree the snapshot already holds, and re-parses the file
    only when it does not expose one. NA-19's source adapter is where this
    belongs once it lands; until it does, this function is the one place that
    knows the element names, so moving it later is a move and not a rewrite.
    """
    from lxml import etree

    root = getattr(snapshot, "_root", None)
    if root is None:
        root = etree.parse(str(getattr(snapshot, "path", snapshot))).getroot()
    vocab = ComponentVocabulary(
        release=release or str(getattr(snapshot, "version", "")))
    wanted = {"biological-object": "object",
              "biological-process": "process",
              "biological-action": "action"}
    for el in root.iter():
        tag = el.tag.split("}")[-1] if "}" in el.tag else el.tag
        slot = wanted.get(tag)
        if slot is None:
            continue
        guid = el.get("id")
        name = _child_text(el, "name")
        if not guid or not name:
            continue
        vocab.add(slot, ComponentTerm(
            term_id=guid, name=name,
            source=_child_text(el, "source"),
            source_id=_child_text(el, "source-id")))
    log.info("component vocabulary: %d objects, %d processes, %d actions",
             vocab.size("object"), vocab.size("process"), vocab.size("action"))
    return vocab


def _child_text(el, tag: str) -> str | None:
    for child in el:
        name = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        if name == tag and (child.text or "").strip():
            return child.text.strip()
    return None


def validate_component(raw: dict, vocabulary: ComponentVocabulary) -> EventComponent:
    """One component, or a refusal naming what could not be resolved.

    ``raw`` carries whatever the editor sent: ``{"action": ..., "process":
    ..., "object": ...}``, each a GUID, an ontology identifier or a label. The
    two refusals the task names are here, and both are refusals rather than
    repairs: a component is a claim about biology, and the repair for a term
    nobody could resolve is a person choosing one.
    """
    if not isinstance(raw, dict):
        raise ComponentRejected("A key event component must be an object with "
                                "an action, and optionally a process and an object.")
    action_in = raw.get("action") or raw.get("action_id") or raw.get("action-id")
    if not action_in or not str(action_in).strip():
        raise ComponentRejected(
            "This component has no action. The AOP-Wiki schema requires one "
            "on every key event component (reference/aop-wiki.xsd, "
            "biological-event/@action-id): without it the component does not "
            "say what happened to the object or process.")
    action = vocabulary.resolve("action", action_in)
    if action is None:
        raise ComponentRejected(
            f"\u201c{action_in}\u201d is not an action in the loaded AOP-Wiki "
            f"release ({vocabulary.release or 'release not recorded'}). The "
            f"action comes from that fixed list, so that what is stored here "
            f"is what an export can reference.")
    resolved: dict[str, ComponentTerm | None] = {"process": None, "object": None}
    for slot in ("process", "object"):
        given = raw.get(slot) or raw.get(f"{slot}_id") or raw.get(f"{slot}-id")
        if not given or not str(given).strip():
            continue
        term = vocabulary.resolve(slot, given)
        if term is None:
            article = "an" if slot == "object" else "a"
            raise ComponentRejected(
                f"\u201c{given}\u201d did not resolve to {article} {slot} term in "
                f"the pinned vocabulary. A {slot} term is taken from an ontology "
                f"lookup and never from text a model wrote: an identifier that "
                f"nobody resolved exports as an annotation and reads as one.")
        resolved[slot] = term
    return EventComponent(action=action, process=resolved["process"],
                          object=resolved["object"])


def validate_components(raw: Iterable[dict] | None,
                        vocabulary: ComponentVocabulary) -> list[EventComponent]:
    """Every component, refusing the whole list on the first bad one.

    Whole-list rather than best-effort: a key event saved with two of its
    three components is a key event that silently says something different
    from what the author wrote.
    """
    out: list[EventComponent] = []
    for index, item in enumerate(list(raw or []), start=1):
        try:
            out.append(validate_component(item, vocabulary))
        except ComponentRejected as exc:
            raise ComponentRejected(f"Component {index}: {exc}") from exc
    return out


__all__ = ["COMPONENT_SLOTS", "ComponentRejected", "ComponentTerm",
           "ComponentVocabulary", "EventComponent", "validate_component",
           "validate_components", "vocabulary_from_snapshot"]
