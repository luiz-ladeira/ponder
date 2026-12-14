"""
NO-10 and NR-03: the JSON-LD context, generated from the vocabulary.

Two rules decide what is in here.

**Generated, not written.** Every Ponder SKOS scheme in ``backend.vocab.terms``
becomes a context entry with its concepts, so a term added there appears in the
context with no edit here. A hand-maintained context drifts from the
vocabulary, and the drift is invisible until an export validates against the
wrong list.

**Borrowed where a vocabulary already exists.** AOP entities are typed with
AOPO (NR-03) and identified with identifiers.org (NR-02); provenance is PROV-O;
licensing and citation are Dublin Core and schema.org. Ponder's own namespace
covers only what nobody else defines: its statuses, its levels, its catalogue.

AOPO IRIs come from a VERIFIED list, pinned at ``tests/fixtures/aopo/
aopo_names.json`` (the AOPO source repository, commit 6ed751d). What that
verification does and does not cover is recorded in the fixture itself: every
IRI used here is present in that copy; four of them are additionally indexed by
OLS4; the OBO Foundry release could not be compared, because
``purl.obolibrary.org`` is not reachable from the sandbox this was pinned in.

The prefix inconsistencies NR-03 asks to be documented are in
:data:`PREFIX_NOTES`, which the context test asserts is non-empty.
"""

from __future__ import annotations

import json
from pathlib import Path

from backend.vocab.terms import SCHEMES

#: AOPO, the Adverse Outcome Pathway Ontology. The namespace AOPWikiRDF uses.
AOPO = "http://aopkb.org/aop_ontology#"

#: Ponder's own namespace, for terms no published vocabulary defines.
PONDER = "https://ponder.example.org/ns#"

PREFIXES: dict[str, str] = {
    "aopo": AOPO,
    "dcterms": "http://purl.org/dc/terms/",
    "prov": "http://www.w3.org/ns/prov#",
    "schema": "https://schema.org/",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "obo": "http://purl.obolibrary.org/obo/",
    "identifiers": "https://identifiers.org/",
    "ponder": PONDER,
}

#: AOPO terms used for typing, each present in the pinned AOPO copy.
AOPO_TYPES: dict[str, str] = {
    "AdverseOutcomePathway": "aopo:AdverseOutcomePathway",
    "KeyEvent": "aopo:KeyEvent",
    "KeyEventRelationship": "aopo:KeyEventRelationship",
    "MolecularInitiatingEvent": "aopo:MolecularInitiatingEvent",
    "AdverseOutcome": "aopo:AdverseOutcome",
}

#: AOPO properties used for linking, each present in the pinned AOPO copy.
AOPO_PROPERTIES: dict[str, str] = {
    "has_key_event": "aopo:has_key_event",
    "has_key_event_relationship": "aopo:has_key_event_relationship",
    "has_upstream_key_event": "aopo:has_upstream_key_event",
    "has_downstream_key_event": "aopo:has_downstream_key_event",
    "has_molecular_initiating_event": "aopo:has_molecular_initiating_event",
    "has_adverse_outcome": "aopo:has_adverse_outcome",
    "has_evidence": "aopo:has_evidence",
    "has_confidence": "aopo:has_confidence",
}

#: NR-03: the prefix inconsistencies in AOPWikiRDF, written down rather than
#: silently normalised. Ponder uses the left column; the right column is what a
#: reader will meet in the published RDF.
PREFIX_NOTES: tuple[tuple[str, str], ...] = (
    ("obo: http://purl.obolibrary.org/obo/",
     "AOPWikiRDF carries two GO namespaces, the OBO purl and a second base; "
     "Ponder writes GO terms under the OBO purl only."),
    ("obo:CHEBI_",
     "AOPWikiRDF spells ChEBI under more than one base, and one of them reads "
     "as a typo ('chebio:'); Ponder writes CHEBI under the OBO purl."),
    ("http://id.nlm.nih.gov/mesh/",
     "MeSH bases differ between AOPWikiRDF releases; Ponder pins the NLM base."),
    ("aopo: http://aopkb.org/aop_ontology#",
     "AOPO is published under aopkb.org, not under an OBO purl, and the OBO "
     "Foundry entry redirects there."),
)

#: Entity kind → the identifiers.org namespace and the AOPO type it takes.
ENTITY_TYPES: dict[str, dict[str, str]] = {
    "aop": {"type": "aopo:AdverseOutcomePathway", "namespace": "aop"},
    "key_event": {"type": "aopo:KeyEvent", "namespace": "aop.events"},
    "relationship": {"type": "aopo:KeyEventRelationship",
                     "namespace": "aop.relationships"},
    "stressor": {"type": "ponder:Stressor", "namespace": "aop.stressor"},
}


def _scheme_terms() -> dict[str, dict]:
    """One context entry per vocabulary scheme, with its concepts as SKOS."""
    entries: dict[str, dict] = {}
    for key, scheme in SCHEMES.items():
        entries[key] = {"@id": f"ponder:{key}", "@type": "@vocab"}
        for concept in scheme.concepts:
            # A notation may contain spaces ("Not Specified"), which is legal in
            # a JSON-LD term definition and is what the data holds.
            entries[f"{key}:{concept.notation}"] = f"ponder:{key}/{_slug(concept.notation)}"
    return entries


def _slug(notation: str) -> str:
    return "".join(ch if ch.isalnum() else "-" for ch in notation.strip()).strip("-").lower()


def context() -> dict:
    """The JSON-LD ``@context``, generated from the vocabulary."""
    ctx: dict = dict(PREFIXES)
    ctx.update({
        "id": "@id", "type": "@type",
        "title": "dcterms:title",
        "description": "dcterms:description",
        "identifier": "dcterms:identifier",
        "licence": {"@id": "dcterms:license", "@type": "@id"},
        "created": {"@id": "dcterms:created", "@type": "xsd:dateTime"},
        "source": {"@id": "dcterms:source", "@type": "@id"},
        "wasGeneratedBy": {"@id": "prov:wasGeneratedBy", "@type": "@id"},
        "wasDerivedFrom": {"@id": "prov:wasDerivedFrom", "@type": "@id"},
        "wasAttributedTo": {"@id": "prov:wasAttributedTo", "@type": "@id"},
        "generatedAtTime": {"@id": "prov:generatedAtTime", "@type": "xsd:dateTime"},
        "citation": {"@id": "schema:citation", "@type": "@id"},
        "measures": {"@id": "ponder:measures", "@type": "@id"},
        "detectionTechnology": "ponder:detectionTechnology",
        "endpoint": "ponder:endpoint",
        "testSystem": "ponder:testSystem",
        "authority": {"@id": "ponder:authority", "@type": "@vocab"},
        "polarity": {"@id": "ponder:polarity", "@type": "@vocab"},
        "relevance": {"@id": "ponder:relevance", "@type": "@vocab"},
        "quote": "ponder:quote",
        "prefLabel": "skos:prefLabel",
        "notation": "skos:notation",
        "exactMatch": {"@id": "skos:exactMatch", "@type": "@id"},
    })
    ctx.update(AOPO_PROPERTIES)
    ctx.update(_scheme_terms())
    return ctx


def document(graph: list[dict], *, licence: str, attribution: str = "",
             generated_at: str = "", source: str = "") -> dict:
    """A JSON-LD document: the context, the graph, and the licence on the root.

    The licence is NOT optional. NF-06 says exports carry licence and
    provenance, and an export without one is the case the whole third-party
    section of the plan exists to prevent.
    """
    if not (licence or "").strip():
        raise ValueError("an export carries its licence; none was given")
    root = {
        "@context": context(),
        "@graph": graph,
        "licence": licence,
    }
    if attribution:
        root["attribution"] = attribution
    if generated_at:
        root["generatedAtTime"] = generated_at
    if source:
        root["source"] = source
    return root


def verified_aopo_names(fixture: Path | None = None) -> dict:
    """The pinned AOPO name list the context's IRIs were checked against."""
    path = fixture or (Path(__file__).resolve().parents[2] / "tests" / "fixtures"
                       / "aopo" / "aopo_names.json")
    return json.loads(path.read_text(encoding="utf-8"))
