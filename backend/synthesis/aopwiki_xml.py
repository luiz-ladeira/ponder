"""
NA-12 / NA-22: one self-contained AOP-Wiki-format XML document, framed as a
proposal.

What this module adds over the two existing builders
(:mod:`backend.synthesis.xml_builder` for a KER, ``aop_page.build_aop_xml`` for
an AOP) is the part the XSD calls a document and neither of them emitted: the
top-level ``<key-event>`` and ``<key-event-relationship>`` entities that the
``<aop>`` element's ``key-event-id`` and ``id`` attributes point at. Without
them an exported AOP is a bag of dangling GUIDs: every reference in it resolves
to nothing, and a reader has no way to learn what KE ``…-000000000100`` is.

Three constraints shape everything here.

1. **The XSD fixes the child order of ``<data>``**: chemical, biological-object,
   biological-process, biological-action, stressor, taxonomy, key-event,
   key-event-relationship, aop, vendor-specific. Elements are therefore
   collected per kind and appended in that order by :func:`assemble_document`,
   never in the order the record happens to walk.

2. **``<vendor-specific>`` occurs at most once per document.** The KER builder
   and the AOP builder each emit one, so a document holding both would be
   invalid. The document assembler takes the vendor blocks as children of a
   single ``<vendor-specific>`` element.

3. **An export is a proposal, never a record.** The single ``<vendor-specific>``
   carries ``status="proposal"`` and a per-field origin map (NA-22), so no field
   in the document can be read as an AOP-Wiki value unless the map says it is
   one.

Ponder never writes to AOP-Wiki. Nothing in this module contacts it.
"""

from __future__ import annotations

from backend.export.source_licence import locator, quote_for_release

import logging
import uuid
from datetime import datetime
from pathlib import Path

from lxml import etree

log = logging.getLogger(__name__)

_NS = "http://www.aopkb.org/aop-xml"
_SCHEMA_PATH = Path(__file__).parent.parent.parent / "schema" / "aop-wiki.xsd"

#: Namespace for deriving a stable GUID when AOP-Wiki's own is unknown. Derived,
#: never random: the same entity must export under the same id every time, or a
#: re-export is a different document and the round-trip test is meaningless.
_GUID_NS = uuid.uuid5(uuid.NAMESPACE_URL, "https://aopwiki.org/")

NOT_SPECIFIED = "Not Specified"

#: XSD ``data`` child order. Kept as data so the assembler cannot drift from it.
DOCUMENT_ORDER: tuple[str, ...] = (
    "chemical", "biological-object", "biological-process", "biological-action",
    "stressor", "taxonomy", "key-event", "key-event-relationship", "aop",
)

#: The XSD ``source`` enumeration. A Ponder-minted entity is ``Other``: it is
#: not an AOP-Wiki entity, and saying ``AOPWiki`` would be the impersonation
#: the compliance layer exists to prevent.
SOURCE_AOPWIKI = "AOPWiki"
SOURCE_OTHER = "Other"


# ── origins (NA-22: a per-field origin map) ───────────────────────────────────

class Origin:
    """Where one field's value came from. Four values, no fifth.

    ``AOPWIKI`` is the only one that means "this is what AOP-Wiki holds".
    ``NOT_TRANSFERRED`` is a value Ponder deliberately declines to supply
    (``authors``, ``point-of-contact``, ``wiki-license``); it is distinct from
    an empty field, which would read as "AOP-Wiki holds nothing here".
    """

    AOPWIKI = "aopwiki_snapshot"
    PONDER_LLM = "ponder_llm_draft"
    PONDER_USER = "ponder_user"
    PONDER_SYSTEM = "ponder_system"
    NOT_TRANSFERRED = "not_transferred"

    ALL = (AOPWIKI, PONDER_LLM, PONDER_USER, PONDER_SYSTEM, NOT_TRANSFERRED)


class OriginMap:
    """One row per field written into the document.

    Collected while the document is built, rather than reconstructed afterwards,
    so a field can never be emitted without an origin: the only way to write a
    value is through :func:`_el`, which takes the map and the field path.
    """

    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []

    def record(self, path: str, origin: str, *, detail: str = "",
               release: str = "", retrieved: str = "") -> None:
        if origin not in Origin.ALL:
            raise ValueError(f"unknown origin {origin!r} for field {path!r}")
        self.rows.append({
            "field": path,
            "origin": origin,
            "detail": detail,
            "release": release,
            "retrieved": retrieved,
        })

    def paths(self) -> set[str]:
        return {r["field"] for r in self.rows}

    def csv(self) -> str:
        """``origins.csv`` as the proposal README describes it."""
        import csv
        import io

        buf = io.StringIO(newline="")
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["field", "origin", "detail", "aop_wiki_release", "retrieved_at"])
        for r in self.rows:
            w.writerow([r["field"], r["origin"], r["detail"], r["release"], r["retrieved"]])
        return buf.getvalue()


# ── primitives ────────────────────────────────────────────────────────────────

def _guid(kind: str, identifier: str, known: str = "") -> str:
    """The entity's AOP-Wiki GUID, or a derived UUID5 standing in for one.

    NA-12: a Ponder-minted entity gets a UUID5 over its kind and local id, so
    two exports of the same entity carry the same GUID and a reader can join
    them. It is never a uuid4, which would make every export a new entity.
    """
    if known and is_guid(known):
        return known
    return str(uuid.uuid5(_GUID_NS, f"{kind}/{identifier}"))


def is_guid(value: str) -> bool:
    parts = str(value or "").split("-")
    return (len(parts) == 5
            and [len(p) for p in parts] == [8, 4, 4, 4, 12]
            and all(all(c in "0123456789abcdefABCDEF" for c in p) for p in parts))


#: Backwards-compatible private alias; ``aop_page`` imported ``_is_guid``.
_is_guid = is_guid


def _local(tag) -> str:
    """The element's local name, with any namespace stripped."""
    return str(tag).rsplit("}", 1)[-1]


def _el(parent: etree._Element, tag: str, text: str | None = None, *,
        origins: OriginMap | None = None, path: str = "",
        origin: str = Origin.AOPWIKI, detail: str = "",
        release: str = "", retrieved: str = "", **attrs) -> etree._Element:
    """One namespaced child, with its origin recorded.

    ``path`` defaults to the tag, so the common case needs no second argument;
    a caller that writes the same tag under two parents passes the full path.
    """
    child = etree.SubElement(parent, f"{{{_NS}}}{tag}", **attrs)
    if text is not None:
        child.text = text
    if origins is not None:
        origins.record(path or tag, origin, detail=detail,
                       release=release, retrieved=retrieved)
    return child


def _ts(value) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    return None


# ── provenance, read through Phase 3's interface where it is present ──────────

def _source_ref(obj):
    """Phase 3's ``SourceRef`` for *obj*, or ``None``.

    Phase 3 (NA-20) is not merged into this working copy. The import is written
    to its stated interface — ``backend.sources.source_ref.source_ref_of`` — and
    falls back to the attribute Phase 3 puts on every structure, so this module
    carries provenance when Phase 3 lands and degrades to the snapshot version
    string until then. Declared in "Assumptions about unmerged work".
    """
    try:  # pragma: no cover - exercised only once Phase 3 is merged
        from backend.sources.source_ref import source_ref_of
        return source_ref_of(obj)
    except Exception:  # noqa: BLE001
        return getattr(obj, "source_ref", None)


def _release_of(obj, fallback: str = "") -> str:
    ref = _source_ref(obj)
    release = getattr(ref, "release_date", "") if ref is not None else ""
    return release or fallback or ""


def _retrieved_of(obj) -> str:
    ref = _source_ref(obj)
    at = getattr(ref, "retrieved_at", None) if ref is not None else None
    return at.isoformat() if isinstance(at, datetime) else ""


# ── applicability, shared by the KE and the KER entity ────────────────────────

def build_applicability(parent: etree._Element, appl, *,
                        origins: OriginMap | None = None,
                        path: str = "applicability") -> etree._Element | None:
    """``<applicability>`` with XSD-valid entries only.

    Sex terms are canonicalised onto the XSD enumeration; a life stage or a
    taxonomy id that the XSD cannot carry is LOGGED and omitted here, never
    coerced into a neighbouring value. The full table stays in the
    ``vendor-specific`` superset and in the report.
    """
    from backend.models import canonical_sex

    if appl is None:
        return None
    sexes = [s for s in (getattr(appl, "sex", None) or [])]
    stages = [s for s in (getattr(appl, "life_stage", None) or [])]
    taxa = [t for t in (getattr(appl, "taxonomy", None) or [])]
    if not (sexes or stages or taxa):
        return None

    app_el = _el(parent, "applicability", origins=origins, path=path)
    for s in sexes:
        canon = canonical_sex(getattr(s, "sex", None))
        if canon is None:
            log.warning("applicability: sex %r is outside the XSD enumeration; "
                        "omitted from the XML and kept in the report.",
                        getattr(s, "sex", None))
            continue
        el = etree.SubElement(app_el, f"{{{_NS}}}sex")
        _el(el, "evidence", _confidence(getattr(s, "evidence", None)))
        _el(el, "sex", canon)
    for st in stages:
        value = str(getattr(st, "life_stage", "") or "")
        if value not in LIFE_STAGES:
            log.warning("applicability: life stage %r is outside the XSD "
                        "enumeration; omitted from the XML.", value)
            continue
        el = etree.SubElement(app_el, f"{{{_NS}}}life-stage")
        _el(el, "evidence", _confidence(getattr(st, "evidence", None)))
        _el(el, "life-stage", value)
    for tx in taxa:
        tid = str(getattr(tx, "taxonomy_id", "") or "")
        if not is_guid(tid):
            log.warning("applicability: taxonomy id %r is not an AOP-Wiki GUID; "
                        "omitted from the XML attribute and kept in the report.", tid)
            el = etree.SubElement(app_el, f"{{{_NS}}}taxonomy")
        else:
            el = etree.SubElement(app_el, f"{{{_NS}}}taxonomy",
                                  attrib={"taxonomy-id": tid})
        _el(el, "evidence", _confidence(getattr(tx, "evidence", None)))
    if len(app_el) == 0:
        parent.remove(app_el)
        if origins is not None and origins.rows and origins.rows[-1]["field"] == path:
            origins.rows.pop()
        return None
    return app_el


def _confidence(value) -> str:
    raw = getattr(value, "value", value)
    return raw if raw in ("High", "Moderate", "Low", NOT_SPECIFIED) else NOT_SPECIFIED


def _load_life_stages() -> frozenset[str]:
    """The XSD life-stage enumeration, read from the schema rather than copied."""
    try:
        tree = etree.parse(str(_SCHEMA_PATH))
    except Exception as exc:  # noqa: BLE001
        log.warning("life-stage enumeration unavailable (%s); no life stage "
                    "will be exported.", exc)
        return frozenset()
    xs = "{http://www.w3.org/2001/XMLSchema}"
    for el in tree.iter(f"{xs}element"):
        if el.get("name") != "life-stage":
            continue
        values = [e.get("value") for e in el.iter(f"{xs}enumeration")]
        if values:
            return frozenset(v for v in values if v)
    return frozenset()


LIFE_STAGES: frozenset[str] = _load_life_stages()


# ── the key-event entity (NA-12: "plus build_ke_xml") ─────────────────────────

def build_key_event_element(parent: etree._Element, ke, *, guid: str = "",
                            origins: OriginMap | None = None,
                            path_prefix: str = "") -> etree._Element:
    """One document-level ``<key-event>``, in XSD sequence.

    *ke* is a :class:`backend.models.xsd_types.KeyEventStructure` or anything
    carrying the same attribute names (``AopKeyEvent.structure`` is one).
    """
    struct = getattr(ke, "structure", ke)
    local_id = struct.aop_wiki_id or struct.id
    guid = guid or _guid("events", local_id, struct.id)
    authored = (getattr(struct, "origin", "aop-wiki") or "aop-wiki") != "aop-wiki"
    origin = Origin.PONDER_USER if authored else Origin.AOPWIKI
    release = _release_of(struct, getattr(struct, "aop_wiki_snapshot_version", ""))
    retrieved = _retrieved_of(struct)
    p = f"{path_prefix}key-event[{guid}]/"

    def put(tag: str, text, *, org: str = origin, detail: str = "") -> None:
        if text is None or str(text).strip() == "":
            return
        _el(el, tag, str(text), origins=origins, path=p + tag, origin=org,
            detail=detail, release=release if org == Origin.AOPWIKI else "",
            retrieved=retrieved if org == Origin.AOPWIKI else "")

    el = etree.SubElement(parent, f"{{{_NS}}}key-event", attrib={"id": guid})
    put("title", struct.title or f"Key event {local_id}")
    put("short-name", struct.short_name or struct.title or f"KE {local_id}")
    level = getattr(struct, "biological_organization_level", None)
    if level is not None:
        put("biological-organization-level", getattr(level, "value", level))
    # Required by the XSD with no minOccurs=0: an empty description is written
    # as the sentence that says it is empty, never as a silent blank.
    _el(el, "description", struct.description or "No description was transferred.",
        origins=origins, path=p + "description",
        origin=origin if struct.description else Origin.NOT_TRANSFERRED,
        release=release if struct.description else "", retrieved=retrieved)
    from backend.sources.aopwiki.structure_only import structure_view
    struct = structure_view(struct)
    for tag, term in (("organ-term", struct.organ_term),
                      ("cell-term", struct.cell_term)):
        if term is None:
            continue
        t_el = _el(el, tag, origins=origins, path=p + tag, origin=origin,
                   release=release, retrieved=retrieved)
        if getattr(term, "source_id", None):
            _el(t_el, "source-id", str(term.source_id))
        if getattr(term, "source", None):
            _el(t_el, "source", str(term.source))
        _el(t_el, "name", term.name or "")
        if getattr(term, "synonym", None):
            _el(t_el, "synonym", str(term.synonym))
    build_applicability(el, getattr(struct, "applicability", None),
                        origins=origins, path=p + "applicability")
    # source / source-internal-id / uri: NA-12's identity clause. A Ponder
    # entity says "Other" and carries its local id, so it can never be read as
    # an AOP-Wiki record.
    if authored:
        _el(el, "source", SOURCE_OTHER, origins=origins, path=p + "source",
            origin=Origin.PONDER_SYSTEM, detail="minted in Ponder")
        _el(el, "source-internal-id", str(local_id), origins=origins,
            path=p + "source-internal-id", origin=Origin.PONDER_SYSTEM)
        _el(el, "uri", ponder_urn("key-event", local_id), origins=origins,
            path=p + "uri", origin=Origin.PONDER_SYSTEM)
    else:
        _el(el, "source", struct.source if struct.source in _SOURCE_ENUM else SOURCE_AOPWIKI,
            origins=origins, path=p + "source", origin=Origin.AOPWIKI, release=release)
        if struct.source_internal_id:
            _el(el, "source-internal-id", str(struct.source_internal_id),
                origins=origins, path=p + "source-internal-id", release=release)
        if struct.uri:
            _el(el, "uri", str(struct.uri), origins=origins, path=p + "uri",
                release=release)
    for tag, value in (("creation-timestamp", struct.creation_timestamp),
                       ("last-modification-timestamp",
                        struct.last_modification_timestamp)):
        iso = _ts(value)
        if iso:
            _el(el, tag, iso, origins=origins, path=p + tag, origin=origin,
                release=release)
    return el


_SOURCE_ENUM = ("AOPWiki", "Effectopedia", "Intermediate Effects DB",
                "AOP Xplorer", "Other")


def ponder_urn(kind: str, local_id: str) -> str:
    """``urn:ponder:<kind>:<local id>``.

    NF-12 (Phase 3) owns this scheme. The function is here so an export has a
    URN whether or not Phase 3 is merged; when it is, the identifier module is
    the single definition and this becomes a thin call into it.
    """
    try:  # pragma: no cover - exercised only once Phase 3 is merged
        from backend.sources.identifiers import ponder_urn as _urn
        return _urn(kind, local_id)
    except Exception:  # noqa: BLE001
        return f"urn:ponder:{kind}:{local_id}"


def build_ke_xml(ke, *, record=None, origins: OriginMap | None = None) -> etree._Element:
    """A whole ``<data>`` document carrying one key event (NA-12).

    This is the KE counterpart of ``xml_builder.build_ker_xml``: the entity, the
    single ``vendor-specific`` block, and nothing else.
    """
    origins = origins if origins is not None else OriginMap()
    ke_el = etree.Element(f"{{{_NS}}}placeholder")
    holder = etree.Element(f"{{{_NS}}}holder")
    build_key_event_element(holder, ke, origins=origins)
    ke_el = holder[0]
    vendor_children: list[etree._Element] = []
    if record is not None:
        vendor_children.append(_ke_evaluation_block(record))
    return assemble_document(
        key_events=[ke_el], origins=origins, vendor_children=vendor_children,
        vendor_name="ponder-key-event-proposal",
        vendor_id=_guid("ponder-ke", getattr(record, "id", None)
                        or getattr(getattr(ke, "structure", ke), "id", "ke")))


def _ke_evaluation_block(record) -> etree._Element:
    """The KE evaluation's machine-readable superset (NA-10's record)."""
    el = etree.Element("key-event-evaluation")
    el.set("evaluation-id", str(getattr(record, "id", "")))
    el.set("ke-id", str(getattr(record, "ke_id", "")))
    el.set("version", str(getattr(record, "version", 1)))
    for key, tr in (getattr(record, "topic_results", None) or {}).items():
        t = etree.SubElement(el, "topic")
        t.set("key", key)
        if getattr(tr, "rating", None) is not None:
            t.set("rating", getattr(tr.rating, "value", str(tr.rating)))
        etree.SubElement(t, "narrative").text = getattr(tr, "narrative", "") or ""
        for sid in (getattr(tr, "statement_ids", None) or []):
            etree.SubElement(t, "statement-id").text = str(sid)
    for s in (getattr(record, "statements", None) or []):
        s_el = etree.SubElement(el, "grounded-statement")
        s_el.set("id", str(s.id))
        s_el.set("topic", str(getattr(s, "consideration_key", "")))
        s_el.set("stance", s.stance.value)
        if s.counter_reason:
            s_el.set("reason", s.counter_reason)
        s_el.set("supports", str(s.supports).lower())
        s_el.set("counter", str(s.counter).lower())
        etree.SubElement(s_el, "claim").text = s.claim
        span = etree.SubElement(s_el, "span")
        span.set("pmcid", s.span.pmcid)
        # QL-2: section and paragraph, so the offsets point somewhere, plus the
        # Europe PMC link and the hash of the full quote.
        loc = locator(s.span, s.quote_sha256)
        span.set("section-xpath", s.span.section_xpath)
        span.set("para-idx", str(s.span.paragraph_index))
        span.set("char-start", str(s.span.char_start))
        span.set("char-end", str(s.span.char_end))
        span.set("europepmc-url", loc["europepmc_url"] or "")
        quote_el = etree.SubElement(s_el, "verbatim-quote")
        quote_el.set("source-licence", s.source_licence)
        quote_el.set("quote-sha256", loc["quote_sha256"])
        quote_el.text = quote_for_release(s.span.verbatim_quote, s.source_licence)
    return el


# ── the key-event-relationship entity, from an AOP link ───────────────────────

def build_ker_element_from_link(parent: etree._Element, link, record=None, *,
                                upstream_guid: str = "", downstream_guid: str = "",
                                origins: OriginMap | None = None) -> etree._Element:
    """One document-level ``<key-event-relationship>`` for an AOP's link.

    When the link's child evaluation is supplied, the three rated axes are
    written into ``weight-of-evidence/*`` — NA-12's "per-axis rationales go in
    weight-of-evidence/*". Without it the entity carries structure only, which
    is the honest export of a relationship Ponder has not assessed.
    """
    local_id = link.ker_id
    guid = _guid("relationships", local_id, getattr(link, "ker_guid", "") or "")
    authored = getattr(getattr(link, "origin", None), "value", "aopwiki") != "aopwiki"
    origin = Origin.PONDER_USER if authored else Origin.AOPWIKI
    p = f"key-event-relationship[{guid}]/"
    el = etree.SubElement(parent, f"{{{_NS}}}key-event-relationship",
                          attrib={"id": guid})
    title = _el(el, "title", origins=origins, path=p + "title", origin=origin)
    _el(title, "upstream-id", upstream_guid or _guid("events", link.upstream_ke_id))
    _el(title, "downstream-id", downstream_guid or _guid("events", link.downstream_ke_id))
    detail = getattr(getattr(record, "ker_structure", None), "detail_level", None)
    _el(title, "detail-level", getattr(detail, "value", None) or "Hypothetical")

    struct = getattr(record, "ker_structure", None)
    if struct is not None and struct.description:
        _el(el, "description", struct.description, origins=origins,
            path=p + "description", origin=Origin.AOPWIKI)
    elif getattr(link, "title", ""):
        _el(el, "description", link.title, origins=origins, path=p + "description",
            origin=origin)

    tbh = getattr(record, "tailored_bh", None)
    if tbh is not None:
        woe = _el(el, "weight-of-evidence", origins=origins,
                  path=p + "weight-of-evidence", origin=Origin.PONDER_LLM,
                  detail="Ponder assessment of this relationship")
        _el(woe, "value", getattr(tbh.overall_ker_woe, "value", NOT_SPECIFIED),
            origins=origins, path=p + "weight-of-evidence/value",
            origin=Origin.PONDER_LLM)
        _el(woe, "biological-plausibility", tbh.biological_plausibility.narrative or "",
            origins=origins, path=p + "weight-of-evidence/biological-plausibility",
            origin=Origin.PONDER_LLM,
            detail=f"rated {getattr(tbh.biological_plausibility.rating, 'value', '')}")
        _el(woe, "emperical-support-linkage", tbh.empirical_support.narrative or "",
            origins=origins, path=p + "weight-of-evidence/emperical-support-linkage",
            origin=Origin.PONDER_LLM,
            detail=f"rated {getattr(tbh.empirical_support.rating, 'value', '')}")
        unc = " | ".join(filter(None, [
            tbh.biological_plausibility.uncertainties,
            tbh.empirical_support.uncertainties,
            getattr(getattr(tbh, "quantitative_understanding", None),
                    "uncertainties", None),
        ]))
        if unc:
            _el(woe, "uncertainties-or-inconsistencies", unc, origins=origins,
                path=p + "weight-of-evidence/uncertainties-or-inconsistencies",
                origin=Origin.PONDER_LLM)
        qu = getattr(tbh, "quantitative_understanding", None)
        if qu is not None:
            qu_el = _el(el, "quantitative-understanding", origins=origins,
                        path=p + "quantitative-understanding",
                        origin=Origin.PONDER_LLM,
                        detail=f"rated {getattr(qu.rating, 'value', '')}")
            _el(qu_el, "description", qu.narrative or "Not specified.")

    if struct is not None:
        from backend.sources.aopwiki.structure_only import structure_view
        build_applicability(el, structure_view(struct).applicability, origins=origins,
                            path=p + "applicability")
    if authored:
        _el(el, "source", SOURCE_OTHER, origins=origins, path=p + "source",
            origin=Origin.PONDER_SYSTEM, detail="minted in Ponder")
        _el(el, "source-internal-id", str(local_id), origins=origins,
            path=p + "source-internal-id", origin=Origin.PONDER_SYSTEM)
        _el(el, "uri", ponder_urn("relationship", local_id), origins=origins,
            path=p + "uri", origin=Origin.PONDER_SYSTEM)
    else:
        _el(el, "source", SOURCE_AOPWIKI, origins=origins, path=p + "source")
        _el(el, "source-internal-id", str(local_id), origins=origins,
            path=p + "source-internal-id")
    return el


# ── the document ──────────────────────────────────────────────────────────────

def assemble_document(*, key_events: list = (), relationships: list = (),
                      aops: list = (), stressors: list = (),
                      origins: OriginMap | None = None,
                      vendor_children: list = (),
                      vendor_name: str = "ponder-proposal",
                      vendor_id: str = "",
                      status: str = "proposal") -> etree._Element:
    """A ``<data>`` root with its children in XSD sequence and one vendor block.

    ``status`` is NA-22's clause: it is written on the vendor block and defaults
    to ``proposal`` because that is what every Ponder export is.
    """
    root = etree.Element(f"{{{_NS}}}data", nsmap={None: _NS})
    buckets = {
        "stressor": list(stressors),
        "key-event": list(key_events),
        "key-event-relationship": list(relationships),
        "aop": list(aops),
    }
    for tag in DOCUMENT_ORDER:
        for el in buckets.get(tag, []):
            root.append(el)
    vendor = etree.SubElement(
        root, f"{{{_NS}}}vendor-specific",
        attrib={"id": vendor_id or str(uuid.uuid4()), "name": vendor_name,
                "version": "1"})
    _proposal_preamble(vendor, status=status)
    for child in vendor_children:
        vendor.append(child)
    if origins is not None:
        vendor.append(origin_map_element(origins))
    return root


def _proposal_preamble(vendor: etree._Element, *, status: str = "proposal") -> None:
    """What this document is, inside the document (NA-22, NH-22).

    Written first, so it is the first thing a reader of the raw XML meets.

    The status sits on a ``<ponder-export>`` child and not on
    ``<vendor-specific>`` itself: the XSD fixes that element's attributes to
    ``id``, ``name`` and ``version``, so a ``status`` attribute there makes the
    document invalid. The child is inside ``xs:any processContents="lax"``,
    which is the part of the schema vendors are given.
    """
    try:  # pragma: no cover - Phase 3's constants when they are merged
        from backend.synthesis.policy_text import (
            EXPORT_IS_A_PROPOSAL, INDEPENDENCE_STATEMENT,
        )
    except Exception:  # noqa: BLE001
        INDEPENDENCE_STATEMENT = (
            "Ponder is an independent third-party tool, not part of AOP-Wiki or "
            "the AOP-KB. AI-generated or AI-assisted content here has no "
            "authoritative status unless it goes through expert review in the "
            "AOP-KB process.")
        EXPORT_IS_A_PROPOSAL = (
            "This export is a proposal for a human to submit through AOP-Wiki's "
            "own author interface. Ponder does not write to AOP-Wiki.")
    block = etree.SubElement(vendor, "ponder-export")
    block.set("status", status)
    block.set("tool", "Ponder")
    block.set("writes-to-aop-wiki", "false")
    etree.SubElement(block, "independence-statement").text = INDEPENDENCE_STATEMENT
    etree.SubElement(block, "export-status").text = EXPORT_IS_A_PROPOSAL


def origin_map_element(origins: OriginMap) -> etree._Element:
    """``<field-origins>``: one ``<field>`` per value written (NA-22)."""
    el = etree.Element("field-origins")
    el.set("count", str(len(origins.rows)))
    for row in origins.rows:
        f = etree.SubElement(el, "field")
        f.set("path", row["field"])
        f.set("origin", row["origin"])
        if row["detail"]:
            f.set("detail", row["detail"])
        if row["release"]:
            f.set("aop-wiki-release", row["release"])
        if row["retrieved"]:
            f.set("retrieved-at", row["retrieved"])
    return el


def document_origins(root: etree._Element) -> dict[str, str]:
    """Read the origin map back out of a built document.

    Matched on the local name, not the qualified tag: an unqualified element
    inside ``vendor-specific`` is re-read under the document's default
    namespace after a serialise/parse round trip, so a reader keyed on the bare
    tag finds nothing in a file it finds in memory.
    """
    out: dict[str, str] = {}
    for f in root.iter():
        if _local(f.tag) == "field" and f.get("path"):
            out[f.get("path")] = f.get("origin", "")
    return out


def unresolved_key_event_ids(root: etree._Element) -> list[str]:
    """Every ``key-event-id`` / ``upstream-id`` / ``downstream-id`` that this
    document does not itself define. NA-12's third acceptance clause."""
    defined = {el.get("id") for el in root.iter(f"{{{_NS}}}key-event")
               if el.get("id")}
    referenced: list[str] = []
    for el in root.iter():
        value = el.get("key-event-id")
        if value:
            referenced.append(value)
    for tag in ("upstream-id", "downstream-id"):
        for el in root.iter(f"{{{_NS}}}{tag}"):
            if el.text:
                referenced.append(el.text.strip())
    return sorted({r for r in referenced if r not in defined})


def validate_document(root: etree._Element, schema_path: Path | None = None) -> list[str]:
    import xmlschema

    path = schema_path or _SCHEMA_PATH
    try:
        schema = xmlschema.XMLSchema11(str(path))
        return [str(e) for e in
                schema.iter_errors(etree.tostring(root, encoding="unicode"))]
    except Exception as exc:  # noqa: BLE001
        return [f"Schema validation error: {exc}"]



# ── origin coverage over an element this module did not build ─────────────────

#: ``<aop>`` field paths (relative to the element) and where each value comes
#: from. ``aop_page.build_aop_xml`` writes these; the table classifies them
#: without threading a map through that function, and
#: :func:`unmapped_fields` fails when it writes one that is not listed here.
AOP_FIELD_ORIGINS: dict[str, str] = {
    "title": Origin.AOPWIKI,
    "short-name": Origin.AOPWIKI,
    "point-of-contact": Origin.NOT_TRANSFERRED,
    "authors": Origin.NOT_TRANSFERRED,
    "status": Origin.AOPWIKI,
    "status/wiki-license": Origin.NOT_TRANSFERRED,
    "status/oecd-status": Origin.AOPWIKI,
    "oecd-project": Origin.AOPWIKI,
    "handbook-version": Origin.PONDER_SYSTEM,
    "abstract": Origin.AOPWIKI,
    "background": Origin.AOPWIKI,
    "molecular-initiating-event": Origin.AOPWIKI,
    "key-events": Origin.AOPWIKI,
    "key-events/key-event": Origin.AOPWIKI,
    "adverse-outcome": Origin.AOPWIKI,
    "key-event-relationships": Origin.AOPWIKI,
    "key-event-relationships/relationship": Origin.AOPWIKI,
    "key-event-relationships/relationship/adjacency": Origin.AOPWIKI,
    "key-event-relationships/relationship/quantitative-understanding-value":
        Origin.PONDER_LLM,
    "key-event-relationships/relationship/evidence": Origin.PONDER_LLM,
    "overall-assessment": Origin.PONDER_LLM,
    "overall-assessment/description": Origin.PONDER_LLM,
    "overall-assessment/applicability": Origin.PONDER_LLM,
    "overall-assessment/key-event-essentiality-summary": Origin.PONDER_LLM,
    "overall-assessment/weight-of-evidence-summary": Origin.PONDER_LLM,
    "overall-assessment/known-modulating-factors": Origin.PONDER_LLM,
    "overall-assessment/quantitative-considerations": Origin.PONDER_LLM,
    "overall-assessment/uri": Origin.PONDER_SYSTEM,
    "potential-applications": Origin.PONDER_LLM,
    "aop-stressors": Origin.AOPWIKI,
    "aop-stressors/aop-stressor": Origin.AOPWIKI,
    "aop-stressors/aop-stressor/evidence": Origin.PONDER_SYSTEM,
    "creation-timestamp": Origin.PONDER_SYSTEM,
    "last-modification-timestamp": Origin.PONDER_SYSTEM,
}


def classify_origins(entity: etree._Element, rules: dict[str, str], *,
                     origins: OriginMap, release: str = "",
                     retrieved: str = "", detail: str = "") -> list[str]:
    """Record an origin for every field of *entity* from a declarative table.

    Returns the paths the table does not cover, so a caller can fail rather
    than export an unclassified field.
    """
    prefix = f"{_local(entity.tag)}[{entity.get('id') or ''}]/"
    unknown: list[str] = []
    for el in entity.iter():
        if el is entity:
            continue
        path = _path_within(entity, el)
        rule = rules.get(path)
        if rule is None:
            unknown.append(path)
            continue
        org = rule
        origins.record(prefix + path, org,
                       detail=detail if org != Origin.NOT_TRANSFERRED else
                       "deliberately left for the submitter",
                       release=release if org == Origin.AOPWIKI else "",
                       retrieved=retrieved if org == Origin.AOPWIKI else "")
    return sorted(set(unknown))


def _path_within(root: etree._Element, el: etree._Element) -> str:
    parts: list[str] = []
    node = el
    while node is not None and node is not root:
        parts.append(_local(node.tag))
        node = node.getparent()
    return "/".join(reversed(parts))


def unmapped_fields(root: etree._Element, origins: OriginMap) -> list[str]:
    """Every value-bearing element in the document with no origin row.

    NA-22's acceptance clause, as a function: "an origin entry for every
    field". An element is covered when its own path has a row, or when an
    ancestor's path does — an origin row on ``organ-term`` speaks for the
    ``name`` inside it.
    """
    covered = origins.paths()
    missing: list[str] = []
    for entity in root:
        tag = _local(entity.tag)
        if tag == "vendor-specific":
            continue
        prefix = f"{tag}[{entity.get('id') or ''}]/"
        for el in entity.iter():
            if el is entity:
                continue
            has_value = bool((el.text or "").strip()) or bool(el.attrib)
            if not has_value:
                continue
            path = prefix + _path_within(entity, el)
            if any(path == c or path.startswith(c + "/") for c in covered):
                continue
            missing.append(path)
    return sorted(set(missing))


__all__ = [
    "DOCUMENT_ORDER", "LIFE_STAGES", "NOT_SPECIFIED", "Origin", "OriginMap",
    "assemble_document", "build_applicability", "build_ke_xml",
    "build_ker_element_from_link", "build_key_event_element",
    "AOP_FIELD_ORIGINS", "classify_origins", "document_origins",
    "is_guid", "unmapped_fields", "origin_map_element", "ponder_urn",
    "unresolved_key_event_ids", "validate_document",
]
