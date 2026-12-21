"""
AOP-level export: the AOP-Wiki-format page, the AOP-Wiki XML, and a Markdown report.

Three things here are export POLICY rather than rendering, and each exists
because the alternative would misinform a reader:

* **An unassessed relationship exports "Not Specified", never nothing.** The XSD
  makes ``adjacency``, ``quantitative-understanding-value`` and ``evidence``
  mandatory on every ``relationship``; omitting one is schema-invalid, and
  omitting the element entirely would drop the relationship from the pathway.
  "Not Specified" is a member of the confidence enumeration and is the honest
  value. Every such relationship is then LISTED, in the page and in the report,
  so an unassessed relationship cannot be mistaken for a weak one.

* **The essentiality evidence table has no confidence column.** Handbook §4B
  makes one call for the entire AOP (Annex 1 fn 5), so a per-key-event column
  would be a second verdict the Handbook does not define. The single call is
  printed once, above the table.

* **Every biological level is printed with its origin.** A level read from
  AOP-Wiki, one a model inferred and one a user placed are three different
  claims, and the annotation travels with the value into the page, the report
  and the XML.
"""

from __future__ import annotations

from backend.sources.aopwiki import links as _source_links

import logging
import uuid
from pathlib import Path
from typing import Any

import xmlschema
from lxml import etree

# The KER page's rendering primitives, reused so an AOP page and a KER page look
# like pages of the same wiki. aopwiki_page is NOT modified.
from backend.synthesis.policy_text import EXPORT_IS_A_PROPOSAL, INDEPENDENCE_STATEMENT
from backend.synthesis.source_labels import block_label_md, label_attrs, label_md
from backend.synthesis.aopwiki_page import (
    page_css,
    _badge,
    _logo_data_uri,
    _navbar,
    _paras,
    _section,
    _table,
    clean_text,
    esc,
)
from backend.synthesis.aopwiki_page import _ponder_ref, _source_label_html

log = logging.getLogger(__name__)

_NS = "http://www.aopkb.org/aop-xml"
_SCHEMA_PATH = Path(__file__).parent.parent.parent / "schema" / "aop-wiki.xsd"

#: Namespace for deriving a stable GUID when AOP-Wiki's own is unknown (the
#: native-JSON path does not expose GUIDs). Derived, never random: the same
#: entity must export under the same id every time.
_GUID_NS = uuid.uuid5(uuid.NAMESPACE_URL, _source_links.GUID_NAMESPACE_URL)

NOT_SPECIFIED = "Not Specified"

_TOC = [
    (1, "aop_title", "Title and Short Name"),
    (1, "aop_graphic", "Graphical Representation"),
    (1, "aop_people", "Point of Contact, Contributors and Coaches"),
    (1, "aop_status", "OECD Information and Status"),
    (1, "aop_abstract", "Abstract"),
    (1, "aop_background", "Background"),
    (1, "aop_strategy", "Development Strategy"),
    (1, "aop_summary", "Summary"),
    (2, "aop_events", "Events: Key Events and Key Event Relationships"),
    (2, "aop_network", "Network"),
    (2, "aop_stressors", "Prototypical Stressors"),
    (2, "aop_applicability", "Life Stage, Taxonomic and Sex Applicability"),
    (1, "aop_overall", "Overall Assessment of the AOP"),
    (2, "aop_doa", "Domain of Applicability"),
    (2, "aop_essentiality", "Essentiality of the Key Events"),
    (2, "aop_woe", "Evidence Assessment"),
    (2, "aop_modulating", "Known Modulating Factors"),
    (2, "aop_quantitative", "Quantitative Understanding"),
    (1, "aop_applications", "Considerations for Potential Applications"),
    (1, "aop_references", "References"),
    (1, "aop_app1", "Appendix 1: Key Events"),
    (1, "aop_app2", "Appendix 2: Key Event Relationships"),
    (1, "aop_about", "About this Ponder draft"),
]


# ── small helpers ─────────────────────────────────────────────────────────────

# NA-12: one definition of the GUID rule, in the document builder, so an id
# written by this module and an id written there can never diverge.
from backend.synthesis.aopwiki_xml import (  # noqa: E402
    _guid,
    _proposal_preamble,
    build_ker_element_from_link,
    build_key_event_element,
    is_guid as _is_guid,
)


def _el(parent, tag: str, text: str | None = None, **attrs):
    child = etree.SubElement(parent, f"{{{_NS}}}{tag}", **attrs)
    if text is not None:
        child.text = text
    return child


def _topic(record, key: str):
    return (record.aop_topic_results or {}).get(key)


def _topic_text(record, key: str) -> str:
    tr = _topic(record, key)
    return (tr.narrative or "").strip() if tr else ""


def unassessed_links(record) -> list:
    """Relationships with no stored assessment — exported as "Not Specified"."""
    return [link for link in record.ker_links if not link.is_assessed()]


def cancelled_links(record) -> list:
    """Relationships whose assessment the user stopped.

    Reported separately from the merely pending ones: "you stopped this" and
    "this has not been started" are different facts, and the second is what the
    panel used to show for both.
    """
    from backend.models.aop import LinkStatus

    return [link for link in record.ker_links if link.status is LinkStatus.CANCELLED]


from backend.export.licence import attention_text, for_record  # noqa: E402


def _is_user_authored(record) -> bool:
    from backend.models.aop import AuthoredOrigin

    return getattr(record, "origin", None) is AuthoredOrigin.USER


def provenance_note(record) -> str:
    """One sentence naming where this AOP came from. Printed on every surface."""
    if _is_user_authored(record):
        return (f"This AOP was authored in Ponder by "
                f"{record.authored_by or 'an unidentified user'} and has no AOP-Wiki "
                f"record. Its identifier ({record.aop_id}) is local, not an AOP-Wiki "
                f"AOP number.")
    return (f"AOP {record.aop_id} was read from the AOP-Wiki record "
            f"(snapshot {record.snapshot_version or 'unknown'}). AOP-Wiki's own "
            f"confidence ratings were not read at any point.")


def _rating_for_export(link, key: str) -> str:
    """One relationship's value for a mandatory XSD confidence element."""
    if not link.is_assessed():
        return NOT_SPECIFIED
    return link.ratings.get(key) or NOT_SPECIFIED


# ── AOP-Wiki XML ──────────────────────────────────────────────────────────────

def build_aop_xml(record, children: dict | None = None,
                  origins=None) -> etree._Element:
    """A ``<data>`` element carrying this AOP, valid against ``schema/aop-wiki.xsd``.

    AOP-Wiki's own ratings are never re-exported: the three mandatory values on
    each ``relationship`` are Ponder's assessment of it, or "Not Specified" where
    Ponder has not assessed it.

    NA-12: the document is self-contained. Every ``key-event-id`` the ``<aop>``
    element references is also DEFINED in the same document, as a top-level
    ``<key-event>``, and every relationship it lists is defined as a top-level
    ``<key-event-relationship>``. ``children`` maps ``ker_id`` to the stored
    :class:`EvaluationRecord` for that relationship; supplying it puts the three
    rated axes into ``weight-of-evidence/*``, and leaving it out exports the
    relationship's structure alone.

    NA-22: the single ``<vendor-specific>`` block carries ``status="proposal"``
    and an origin entry for every field written.
    """
    from backend.synthesis.aopwiki_xml import (
        AOP_FIELD_ORIGINS, Origin, OriginMap, classify_origins,
    )

    origins = origins if origins is not None else OriginMap()
    from backend.synthesis.xml_builder import _refuse_stub

    _refuse_stub(record)
    for ke in record.key_events:
        _refuse_stub(ke.structure)
    root = etree.Element(f"{{{_NS}}}data", nsmap={None: _NS})
    aop_el = etree.SubElement(
        root, f"{{{_NS}}}aop",
        id=_guid("aops", record.aop_id, record.aop_guid))

    _el(aop_el, "title", record.title or f"AOP {record.aop_id}")
    _el(aop_el, "short-name", record.short_name or f"AOP {record.aop_id}")
    # The XSD requires both; AOP-Wiki's export carries them and Ponder does not
    # author them, so they are declared as not transferred rather than invented.
    # A from-scratch AOP is the exception: nobody at AOP-Wiki authored it, and
    # saying "not transferred" would imply there is an AOP-Wiki record to
    # transfer from. It is named as user-authored instead.
    _el(aop_el, "point-of-contact", "Not transferred by this export")
    if _is_user_authored(record):
        _el(aop_el, "authors",
            f"Authored in Ponder by {record.authored_by or 'an unidentified user'} "
            f"as AOP {record.aop_id}. This AOP is NOT an AOP-Wiki record: it has no "
            f"AOP-Wiki identifier, and the identifiers in this document are derived "
            f"locally rather than read from AOP-Wiki.")
    else:
        _el(aop_el, "authors", "Not transferred by this export")
    status_el = _el(aop_el, "status")
    # NH-07: this was the literal "All rights reserved" for every AOP, although
    # 528 of the pinned snapshot's AOPs are BY-SA and 41 are open for adoption.
    # The ingested value is used; backend/export/licence.py owns the answer.
    _el(status_el, "wiki-license", for_record(record).xml_value)
    # OECD status belongs to the versions deposited on AOP-Wiki. A Ponder
    # assessment is a research draft and never carries it, whatever the
    # AOP-Wiki version of the same AOP holds.
    _el(aop_el, "oecd-project", record.oecd_project or "Not stated")
    _el(aop_el, "handbook-version", "OECD AOP Developers' Handbook")
    _el(aop_el, "abstract", record.abstract or "Not stated")
    if record.background:
        _el(aop_el, "background", record.background)

    for ke in record.key_events:
        if ke.role.value == "MIE":
            etree.SubElement(
                aop_el, f"{{{_NS}}}molecular-initiating-event",
                attrib={"key-event-id": _guid("events", ke.id, ke.structure.id)})
    kes_el = _el(aop_el, "key-events")
    for ke in record.key_events:
        etree.SubElement(
            kes_el, f"{{{_NS}}}key-event",
            attrib={"key-event-id": _guid("events", ke.id, ke.structure.id)})
    for ke in record.key_events:
        if ke.role.value == "AO":
            etree.SubElement(
                aop_el, f"{{{_NS}}}adverse-outcome",
                attrib={"key-event-id": _guid("events", ke.id, ke.structure.id)})

    if record.ker_links:
        rels_el = _el(aop_el, "key-event-relationships")
        for link in record.ker_links:
            rel_el = etree.SubElement(
                rels_el, f"{{{_NS}}}relationship",
                attrib={"id": _guid("relationships", link.ker_id, link.ker_guid)})
            # All three are mandatory. Adjacency comes from the AOP itself and is
            # never defaulted; the other two are Ponder's assessment, or
            # "Not Specified" when the relationship has not been assessed.
            _el(rel_el, "adjacency", link.adjacency.value)
            _el(rel_el, "quantitative-understanding-value",
                _rating_for_export(link, "quantitative_understanding"))
            _el(rel_el, "evidence", _rating_for_export(link, "ker_confidence_summary"))

    _build_overall_assessment(aop_el, record)

    applications = _topic_text(record, "potential_applications")
    if applications:
        _el(aop_el, "potential-applications", applications)

    if record.stressors:
        st_el = _el(aop_el, "aop-stressors")
        for s in record.stressors:
            s_el = etree.SubElement(
                st_el, f"{{{_NS}}}aop-stressor",
                attrib={"stressor-id": _guid("stressors", s.id or s.name, s.id)})
            _el(s_el, "evidence", NOT_SPECIFIED)

    _el(aop_el, "creation-timestamp", record.created_at.isoformat())
    _el(aop_el, "last-modification-timestamp", record.last_recomputed_at.isoformat())

    # ── the entities the AOP element points at (NA-12) ────────────────────
    # Built after the <aop> element and inserted BEFORE it, because the XSD
    # sequence is key-event, key-event-relationship, aop, vendor-specific.
    holder = etree.Element(f"{{{_NS}}}holder")
    ke_guids: dict[str, str] = {}
    for ke in record.key_events:
        guid = _guid("events", ke.id, ke.structure.id)
        ke_guids[ke.id] = guid
        ke_guids[ke.structure.id] = guid
        build_key_event_element(holder, ke.structure, guid=guid, origins=origins)
    n_kes = len(holder)
    for link in record.ker_links:
        child = (children or {}).get(link.ker_id)
        build_ker_element_from_link(
            holder, link, child,
            upstream_guid=ke_guids.get(link.upstream_ke_id, ""),
            downstream_guid=ke_guids.get(link.downstream_ke_id, ""),
            origins=origins)
    for el in list(holder):
        aop_el.addprevious(el)

    unknown = classify_origins(
        aop_el, AOP_FIELD_ORIGINS, origins=origins,
        release=record.snapshot_version or "",
        detail="read from the AOP-Wiki snapshot"
        if not _is_user_authored(record) else "authored in Ponder")
    if unknown:
        # A field with no origin would be a value a reader cannot place. It is
        # reported, not swallowed: the origin table is the contract NA-22 names.
        log.warning("AOP XML: %d field(s) have no origin rule and are exported "
                    "unclassified: %s", len(unknown), ", ".join(unknown))
        for path in unknown:
            origins.record(f"aop[{aop_el.get('id')}]/{path}",
                           Origin.PONDER_SYSTEM,
                           detail="no origin rule; classified as system output")

    vendor_el = etree.SubElement(
        root, f"{{{_NS}}}vendor-specific",
        attrib={"id": _guid("ponder-aop", record.id), "name": "ponder-aop-assessment",
                "version": "1"})
    _proposal_preamble(vendor_el)
    from backend.synthesis.export_bundle import provenance_element
    vendor_el.append(provenance_element(record))
    _build_vendor_specific(vendor_el, record)
    from backend.synthesis.aopwiki_xml import origin_map_element  # noqa: PLC0415
    vendor_el.append(origin_map_element(origins))
    log.debug("AOP XML: %d key events and %d relationships defined in-document",
              n_kes, len(record.ker_links))
    return root


def _build_overall_assessment(aop_el, record) -> None:
    """The §4 block. Child order is the XSD's, not the registry's."""
    from backend.assessment.aop_topics import topics_for_xsd_child

    children = ("description", "applicability", "key-event-essentiality-summary",
                "weight-of-evidence-summary", "known-modulating-factors",
                "quantitative-considerations")
    values: dict[str, str] = {}
    for child in children:
        for key in topics_for_xsd_child(child):
            text = _topic_text(record, key)
            if child == "key-event-essentiality-summary":
                text = _essentiality_summary_text(record)
            if text:
                values[child] = text
                break
    if not values:
        return
    oa_el = _el(aop_el, "overall-assessment")
    for child in children:
        if values.get(child):
            _el(oa_el, child, values[child])


def _essentiality_summary_text(record) -> str:
    """The single §4B summary string: one level, one rationale, one uncertainties.

    The XSD child is ``key-event-essentiality-summary`` — one string for the
    whole AOP, which is the schema agreeing with the Handbook.
    """
    ess = record.essentiality
    if not (ess.rationale or ess.uncertainties):
        return ""
    from backend.assessment.essentiality import ESSENTIALITY_RUBRIC_ATTRIBUTION
    parts = [(f"Confidence in the supporting data on essentiality, for the entire AOP "
             f"(OECD AOP Developers' Handbook {ESSENTIALITY_RUBRIC_ATTRIBUTION}): "
             f"{ess.confidence.value}."),
             ess.rationale]
    if ess.uncertainties:
        parts.append(f"Uncertainties: {ess.uncertainties}")
    return "\n\n".join(p for p in parts if p)


def _build_vendor_specific(parent, record) -> None:
    from backend.synthesis.xml_builder import build_source_ref_element

    attention = attention_text(record)
    if attention:
        etree.SubElement(parent, "licence-attention").text = attention
    independence = etree.SubElement(parent, "independence-statement")
    independence.text = INDEPENDENCE_STATEMENT
    export_note = etree.SubElement(parent, "export-status")
    export_note.text = EXPORT_IS_A_PROPOSAL
    build_source_ref_element(parent, record.source_ref or record, field="AOP structure")
    for ke in record.key_events:
        el = build_source_ref_element(parent, ke.structure,
                                      field=f"key event {ke.id}")
        # NA-12: the document is self-contained, so a cross-reference out of
        # the vendor block points at the GUID the document defines, not at the
        # AOP-Wiki number. The number stays readable in ``field`` above.
        el.set("key-event-id", _guid("events", ke.id, ke.structure.id))
    meta = etree.SubElement(parent, "aop-evaluation-metadata")
    meta.set("aop-evaluation-id", record.id)
    meta.set("aop-id", record.aop_id)
    meta.set("version", str(record.version))
    meta.set("snapshot", record.snapshot_version)
    meta.set("relationships", str(len(record.ker_links)))
    meta.set("relationships-assessed", str(record.n_done()))
    meta.set("origin", getattr(record, "origin", None).value
             if getattr(record, "origin", None) is not None else "aopwiki")
    if _is_user_authored(record):
        meta.set("authored-by", record.authored_by)
    etree.SubElement(meta, "provenance").text = provenance_note(record)

    # What this document provably cannot carry back (roadmap P-03 part 4, H-12).
    # Declared here rather than left for a failed import to reveal.
    from backend.benchmark.eligibility import (
        benchmark_eligibility_report,
        lossy_field_manifest,
    )
    manifest = lossy_field_manifest(record)
    if manifest:
        lossy_el = etree.SubElement(parent, "lossy-fields")
        for row in manifest:
            row_el = etree.SubElement(lossy_el, "field")
            row_el.set("name", row["field"])
            row_el.set("kind", row["kind"])
            row_el.text = row["detail"]

    eligibility = benchmark_eligibility_report(record)
    bench_el = etree.SubElement(parent, "benchmark-eligibility")
    bench_el.set("eligible", str(eligibility["n_eligible"]))
    bench_el.set("ineligible", str(eligibility["n_ineligible"]))
    for row in eligibility["relationships"]:
        r_el = etree.SubElement(bench_el, "relationship")
        r_el.set("ker-id", row["ker_id"])
        r_el.set("eligible", str(row["eligible"]).lower())
        if row["reasons"]:
            r_el.text = "; ".join(row["reasons"])

    levels_el = etree.SubElement(parent, "biological-levels")
    for ke in record.key_events:
        ke_el = etree.SubElement(levels_el, "key-event")
        ke_el.set("ke-id", ke.id)
        ke_el.set("role", ke.role.value)
        ke_el.set("level", ke.level or "")
        # The whole point of the field: an inferred or placed level is never
        # exported as if AOP-Wiki had stated it.
        ke_el.set("level-origin", ke.level_origin.value)
        if ke.level_placed_by:
            ke_el.set("placed-by", ke.level_placed_by)
        if ke.level_placed_at:
            ke_el.set("placed-at", ke.level_placed_at.isoformat())
        ke_el.set("origin", ke.origin.value)
        if ke.aopwiki_ke_id:
            ke_el.set("aopwiki-ke-id", ke.aopwiki_ke_id)
        if ke.custom_justification:
            ke_el.set("custom-justification", ke.custom_justification)
        for offer in ke.match_offered:
            off_el = etree.SubElement(ke_el, "match-offered")
            off_el.set("declined-by", offer.declined_by)
            off_el.set("declined-at", offer.declined_at.isoformat())
            off_el.set("candidates", " ".join(c.ke_id for c in offer.candidates))
            off_el.text = offer.summary()
        ke_el.text = ke.level_annotation()

    links_el = etree.SubElement(parent, "relationship-links")
    for link in record.ker_links:
        l_el = etree.SubElement(links_el, "relationship-link")
        l_el.set("ker-id", link.ker_id)
        l_el.set("adjacency", link.adjacency.value)
        l_el.set("status", link.status.value)
        l_el.set("origin", link.origin.value)
        l_el.set("status-note", link.status_note())
        if link.custom_justification:
            l_el.set("custom-justification", link.custom_justification)
        l_el.set("crosses-levels", str(link.crosses_levels).lower())
        l_el.set("level-span", str(link.level_span))
        if link.evaluation_id:
            l_el.set("evaluation-id", link.evaluation_id)
        if not link.is_assessed():
            l_el.set("exported-as", NOT_SPECIFIED)
        if link.caveat:
            etree.SubElement(l_el, "caveat").text = link.caveat

    ess_el = etree.SubElement(parent, "key-event-essentiality")
    # ONE level and ONE rationale for the whole AOP — mirroring the model, which
    # mirrors §4B. There is deliberately no per-key-event rating attribute here.
    ess_el.set("confidence", record.essentiality.confidence.value)
    etree.SubElement(ess_el, "rationale").text = record.essentiality.rationale
    etree.SubElement(ess_el, "uncertainties").text = record.essentiality.uncertainties
    for row in record.essentiality.evidence:
        r_el = etree.SubElement(ess_el, "key-event-evidence")
        r_el.set("ke-id", row.ke_id)
        r_el.set("study-type", row.study_type)
        r_el.set("has-no-data", str(row.has_no_data).lower())
        r_el.set("discordant", str(row.discordant).lower())
        r_el.set("statement-ids", " ".join(row.statement_ids))
        etree.SubElement(r_el, "what-was-manipulated").text = row.what_was_manipulated
        etree.SubElement(r_el, "observed-impact").text = row.observed_impact

    topics_el = etree.SubElement(parent, "aop-topic-results")
    for key, tr in (record.aop_topic_results or {}).items():
        t_el = etree.SubElement(topics_el, "topic")
        t_el.set("key", key)
        t_el.set("kind", str(tr.kind))
        if tr.rating is not None:
            t_el.set("rating", tr.rating.value)
        etree.SubElement(t_el, "narrative").text = tr.narrative
        if tr.uncertainties:
            etree.SubElement(t_el, "uncertainties").text = tr.uncertainties
        for claim in tr.narrative_claims or []:
            c_el = etree.SubElement(t_el, "claim")
            c_el.set("source-ker-ids", " ".join(claim.get("source_ker_ids") or []))
            c_el.set("statement-ids", " ".join(claim.get("statement_ids") or []))
            if claim.get("not_characterised"):
                c_el.set("not-characterised", "true")
            c_el.text = claim.get("text", "")


def validate_aop_xml(root, schema_path: Path | None = None) -> list[str]:
    path = schema_path or _SCHEMA_PATH
    try:
        schema = xmlschema.XMLSchema11(str(path))
        return [str(e) for e in schema.iter_errors(etree.tostring(root, encoding="unicode"))]
    except Exception as exc:   # noqa: BLE001
        return [f"Schema validation error: {exc}"]


def export_aop_to_file(record, output_path: Path) -> list[str]:
    root = build_aop_xml(record)
    errors = validate_aop_xml(root)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    etree.ElementTree(root).write(str(output_path), encoding="UTF-8",
                                  xml_declaration=True, pretty_print=True)
    if errors:
        log.warning("AOP XML validation warnings for %s: %s", record.id, errors)
    return errors


# ── the page ──────────────────────────────────────────────────────────────────

def _events_table(record) -> str:
    rows = "".join(
        f"<tr><td>{esc(ke.role.value)}</td>"
        f"<td>{esc(ke.title)}</td>"
        f"<td>{esc(_ke_source_label(ke))}</td>"
        f"<td>{esc(ke.level or '—')}</td>"
        f"<td>{esc(_origin_label(ke))}</td></tr>"
        for ke in record.key_events)
    kes = _table(["Type", "Event", "Source", "Biological level",
                  "Where the level came from"], rows)
    rel_rows = "".join(
        f"<tr><td>{esc(link.ker_id)}</td><td>{esc(link.title or '—')}</td>"
        f"<td>{esc(_link_source_label(link))}</td>"
        f"<td>{esc(link.adjacency.value)}</td>"
        f"<td>{esc('yes, ' + str(link.level_span) + ' level(s)' if link.crosses_levels else 'no')}</td>"
        f"<td>{_badge(link.ratings.get('ker_confidence_summary') or NOT_SPECIFIED).strip()}</td>"
        f"<td>{esc(link.status_note())}</td></tr>"
        for link in record.ker_links)
    rels = _table(["KER", "Relationship", "Source", "Adjacency", "Crosses levels",
                   "KER confidence summary", "Assessment status"], rel_rows)
    note = ""
    pending = unassessed_links(record)
    if pending:
        note = (
            '<p class="ponder-note"><strong>Not assessed, exported as '
            f'&ldquo;Not Specified&rdquo;:</strong> {esc(", ".join("KER " + link.ker_id for link in pending))}. '
            "The AOP-Wiki schema requires a value on every relationship, so these "
            "carry &ldquo;Not Specified&rdquo; rather than being omitted. "
            "&ldquo;Not Specified&rdquo; here means <em>not assessed</em>, not "
            "<em>assessed and found weak</em>.</p>")
    caveats = "".join(
        f'<p class="ponder-note"><strong>KER {esc(link.ker_id)} — non-adjacent.</strong> '
        f'{esc(link.caveat)}</p>'
        for link in record.non_adjacent_links() if link.caveat)
    stopped = cancelled_links(record)
    if stopped:
        caveats += (
            '<p class="ponder-note"><strong>Stopped at the user\u2019s request:</strong> '
            + esc(", ".join("KER " + link.ker_id for link in stopped))
            + ". These were started and then cancelled, so nothing was stored for "
              "them. They are not pending and they did not fail.</p>")
    authored = record.authored_links() + [
        link for link in record.ker_links
        if link not in record.authored_links()
        and any(ke is not None and ke.origin.value == "user"
                for ke in record.link_endpoints(link))]
    if authored:
        caveats += (
            '<p class="ponder-note"><strong>User-authored material.</strong> '
            + esc(", ".join("KER " + link.ker_id for link in authored))
            + " rest(s) on at least one element that AOP-Wiki does not hold. Those "
              "relationships were assessed through the custom-relationship pipeline, "
              "their identifiers in this export are derived locally, and they are "
              "outside the AOP-Wiki benchmark because no reference rating can exist "
              "for them.</p>")
    return kes + rels + note + caveats


def _ke_source_label(ke) -> str:
    if ke.origin.value == "user":
        return ("user-defined (no AOP-Wiki id): "
                + (ke.custom_justification or "no reason recorded"))
    return f"AOP-Wiki KE {ke.aopwiki_ke_id or '—'}"


def _link_source_label(link) -> str:
    if link.origin.value == "user":
        return ("user-authored: "
                + (link.custom_justification or "no reason recorded"))
    return "AOP-Wiki relationship"


def lossy_fields_html(record) -> str:
    """The declared lossy-field manifest, rendered for the page."""
    from backend.benchmark.eligibility import lossy_field_manifest

    manifest = lossy_field_manifest(record)
    if not manifest:
        return ("<p>Every field of this AOP maps onto an AOP-Wiki element; nothing "
                "is dropped or derived by this export.</p>")
    rows = "".join(
        f"<tr><td><code>{esc(row['field'])}</code></td>"
        f"<td>{esc(row['kind'])}</td><td>{esc(row['detail'])}</td></tr>"
        for row in manifest)
    return _table(["Field", "What happens to it", "Why"], rows)


def _origin_label(ke) -> str:
    return {
        "aopwiki": "read from AOP-Wiki",
        "inferred": "inferred by Ponder (not an AOP-Wiki value)",
        "user": (f"placed by {ke.level_placed_by or 'a user'}"
                 + (f" on {ke.level_placed_at.strftime('%Y-%m-%d')}"
                    if ke.level_placed_at else "")
                 + " (not an AOP-Wiki value)"),
    }[ke.level_origin.value]


def essentiality_table_html(record) -> str:
    """The per-key-event evidence table. Deliberately has NO confidence column.

    §4B makes one call for the entire AOP, so the single level is printed once,
    above the table, and never per row.
    """
    ess = record.essentiality
    rows = "".join(
        "<tr>"
        f"<td>{esc(row.ke_title or row.ke_id)}</td>"
        f"<td>{esc(row.study_type or '—')}</td>"
        f"<td>{esc(row.what_was_manipulated or '—')}</td>"
        f"<td>{esc(row.observed_impact if not row.has_no_data else 'No essentiality evidence was retrieved for this key event.')}</td>"
        f"<td>{esc(', '.join(row.statement_ids) or '—')}</td>"
        "</tr>"
        for row in ess.evidence)
    table = _table(["Key event", "Study type", "What was manipulated",
                    "Observed impact on downstream KEs / the AO",
                    "Grounded statements"], rows)
    from backend.assessment.essentiality import ESSENTIALITY_RUBRIC_ATTRIBUTION
    head = (
        f'<p><strong>Confidence in the supporting data on essentiality, for the '
        f'entire AOP:</strong>{_badge(ess.confidence.value)}</p>'
        f'<p class="text-muted"><small>One confidence level and one rationale for '
        f'the whole pathway, per the OECD AOP Developers&rsquo; Handbook '
        f'{esc(ESSENTIALITY_RUBRIC_ATTRIBUTION)}. The table below carries evidence '
        f'only: it has no confidence column because the Handbook defines no '
        f'per-key-event rating.</small></p>')
    body = head + _paras(ess.rationale) + table
    if ess.uncertainties:
        body += f"<p><strong>Uncertainties:</strong> {esc(ess.uncertainties)}</p>"
    return body


def _topic_section(record, key: str, title: str, hid: str, level: int = 4) -> str:
    tr = _topic(record, key)
    if tr is None:
        return _section(title, '<p class="text-muted">Not derived yet.</p>',
                        level=level, hid=hid, source=record)
    inner = _paras(tr.narrative)
    if tr.uncertainties:
        inner += f"<p><strong>Uncertainties:</strong> {esc(tr.uncertainties)}</p>"
    if tr.ungrounded_citations:
        inner += ('<p class="ponder-note"><strong>Untraceable citations:</strong> '
                  + esc(", ".join(tr.ungrounded_citations))
                  + ". These name relationships or statements that are not part of "
                    "this AOP's assessed material. They are recorded rather than "
                    "removed, because a claim that cannot be traced is a finding.</p>")
    prov = (tr.extra or {}).get("provenance", "")
    if prov:
        inner += f'<p class="text-muted"><small><strong>Provenance:</strong> {esc(prov)}</small></p>'
    badge = tr.rating.value if tr.rating else None
    return _section(title, inner, level=level, hid=hid, badge=badge,
                    source=[record, _ponder_ref(record)])


def _methods_inner(record) -> str:
    from backend.assessment.essentiality import ESSENTIALITY_RUBRIC_PROVENANCE
    bits = [
        ("<p>This page was assembled by Ponder from assessments of the pathway's "
        "individual key event relationships. Each relationship was assessed on its "
        "own, against the OECD AOP Developers&rsquo; Handbook &sect;3 rubrics, over "
        "literature retrieved for that relationship; the sections above integrate "
        "those stored assessments and did not retrieve anything or re-rate "
        "anything.</p>"),
        ("<p>No aggregate High/Moderate/Low is produced for the AOP. &sect;4 of the "
        "Handbook states that its purpose is not to reproduce or reiterate the "
        "component assessments, so the confidence calls stay separate and are "
        "integrated only through the narrative sections.</p>"),
        f"<p><strong>Essentiality rubric provenance.</strong> {esc(ESSENTIALITY_RUBRIC_PROVENANCE)}</p>",
        ("<p>AOP-Wiki is read as a structure source only. Its own confidence "
        "ratings &mdash; the weight-of-evidence, quantitative-understanding and "
        "evidence values it stores against relationships &mdash; are never read "
        "into the assessment path.</p>"),
        f"<p><strong>Provenance of this AOP.</strong> {esc(provenance_note(record))}</p>",
        ("<p><strong>What this export cannot carry back.</strong> Declared rather "
         "than discovered: schema-validity proves the document is well-formed, not "
         "that every field survives a round trip.</p>"
         + lossy_fields_html(record)),
    ]
    if record.degradations:
        bits.append("<p><strong>What this derivation had to do differently:</strong></p><ul>"
                    + "".join(f"<li>{esc(d)}</li>" for d in record.degradations) + "</ul>")
    return "".join(bits)


def _toc_html() -> str:
    lis = "".join(
        f'<li class="lvl{lvl}{" active" if hid == "aop_title" else ""}">'
        f'<a href="#{hid}">{esc(label)}</a></li>'
        for lvl, hid, label in _TOC)
    return ('<nav class="page-nav"><div class="page-nav-title">Table of Contents</div>'
            f'<ul class="toc-headings">{lis}</ul></nav>')


_NOT_COMPLETED = '<p class="text-muted">Not completed.</p>'


def _or_not_completed(inner: str) -> str:
    return inner if inner.strip() else _NOT_COMPLETED


def _status_inner(record) -> str:
    rows = [("OECD project", record.oecd_project)] + [
        (k.replace("_", " ").capitalize(), v) for k, v in (record.status or {}).items()]
    return "".join(
        f'<tr><th scope="row">{esc(k)}</th><td>{esc(v)}</td></tr>' for k, v in rows if v)


def _stressors_inner(record) -> str:
    names = [st.name or st.id for st in record.stressors if st.name or st.id]
    return ("<ul>" + "".join(f"<li>{esc(n)}</li>" for n in names) + "</ul>" if names else "") \
        + _paras(_topic_text(record, "aop_stressors"))


def _applicability_terms(record) -> dict[str, list[str]]:
    """Life stages, taxa and sexes the key events declare, each once."""
    from backend.assessment.domain_scope import authored_domain

    out: dict[str, list[str]] = {"Life stage": [], "Taxonomic": [], "Sex": []}
    for ke in record.key_events:
        d = authored_domain(ke.structure.applicability)
        for label, values in (("Life stage", d.life_stages), ("Taxonomic", d.taxa),
                              ("Sex", sorted(d.sexes))):
            out[label] += [v for v in values if v not in out[label]]
    return out


def _applicability_inner(record) -> str:
    out = ""
    for label, terms in _applicability_terms(record).items():
        table = (_table([f"{label} applicability"], "".join(f"<tr><td>{esc(t)}</td></tr>" for t in terms))
                 if terms else _NOT_COMPLETED)
        out += f"<h5>{esc(label)} applicability</h5>{table}"
    return out


def _children_references(children: dict | None) -> list[tuple[str, str]]:
    """The papers cited by the assessed relationships, once each, as (entry, url)."""
    from backend.assessment.citations import reference_entry
    from backend.retrieval.links import paper_url

    seen: dict[str, tuple[str, str]] = {}
    for child in (children or {}).values():
        meta = {m["pmcid"]: m for m in (child.articles_metadata or [])}
        for st in child.statements:
            pmcid = st.span.pmcid if st.span else None
            if pmcid and pmcid not in seen:
                m = meta.get(pmcid)
                seen[pmcid] = (reference_entry(m, pmcid)[0],
                               paper_url(pmcid=pmcid, pmid=(m or {}).get("pmid"),
                                         doi=(m or {}).get("doi")) or "")
    return list(seen.values())


def _references_inner(children: dict | None) -> str:
    refs = _children_references(children)
    return "<ol>" + "".join(
        f"<li>{esc(clean_text(text))}" + (f' <a href="{esc(url)}" target="_blank" rel="noopener">[link]</a>' if url else "")
        + "</li>" for text, url in refs) + "</ol>" if refs else ""


def _ke_components(ke) -> str:
    return "; ".join(
        ", ".join(p for p in (c.get("action"), c.get("process"), c.get("object")) if p)
        for c in ke.structure.components)


def _appendix_events_inner(record) -> str:
    rows = "".join(
        f"<tr><td>{esc(ke.role.value)}</td>"
        f'<td><a href="{esc(_source_links.event_url(ke.aopwiki_ke_id, ke.id))}" target="_blank" '
        f'rel="noopener">{esc(ke.title)}</a></td>'
        f"<td>{esc(ke.structure.short_name)}</td><td>{esc(ke.level or '-')}</td>"
        f"<td>{esc(ke.structure.organ_term.name if ke.structure.organ_term else '-')}</td>"
        f"<td>{esc(ke.structure.cell_term.name if ke.structure.cell_term else '-')}</td>"
        f"<td>{esc(_ke_components(ke) or '-')}</td><td>{esc(_ke_source_label(ke))}</td></tr>"
        for ke in record.key_events)
    return _table(["Type", "Key event", "Short name", "Biological level", "Organ term",
                   "Cell term", "Components (action, process, object)", "Source"], rows)


def _appendix_kers_inner(record) -> str:
    def end(ke):
        return esc(ke.title) if ke is not None else "-"

    rows = ""
    for link in record.ker_links:
        up, down = record.link_endpoints(link)
        rows += (
            f'<tr><td><a href="{esc(_source_links.relationship_url(link.ker_id))}" target="_blank" '
            f'rel="noopener">{esc(link.ker_id)}</a></td><td>{end(up)}</td><td>{end(down)}</td>'
            f"<td>{esc(link.adjacency.value)}</td>"
            f"<td>{_badge(_rating_for_export(link, 'quantitative_understanding')).strip()}</td>"
            f"<td>{_badge(_rating_for_export(link, 'ker_confidence_summary')).strip()}</td>"
            f"<td>{esc(link.status_note())}</td></tr>")
    return _table(["KER", "Upstream event", "Downstream event", "Adjacency",
                   "Quantitative understanding", "KER confidence summary",
                   "Assessment status"], rows)


def _about_inner(record) -> str:
    from backend.synthesis.export_bundle import provenance_html

    gen = record.last_recomputed_at.strftime("%Y-%m-%d %H:%M UTC")
    note = (
        '<div class="ponder-note"><strong>Ponder draft, for expert adjudication.</strong> '
        'A provisional Adverse Outcome Pathway assessment assembled from the '
        'independently assessed Key Event Relationships in this page; the human author is '
        'the accountable assessor. '
        f'AOP-Wiki snapshot: {esc(record.snapshot_version or "unknown")}. '
        f'AOP evaluation {esc(record.id)} (v{esc(record.version)}), '
        f'last recomputed {esc(gen)}.'
        f'<div class="ponder-independence">{esc(INDEPENDENCE_STATEMENT)}</div></div>'
        + (f'<div class="ponder-note licence-attention"><strong>'
           f'{esc(attention_text(record))}</strong></div>'
           if attention_text(record) else "")
        + _source_label_html(record.source_ref or record))
    return (_section("Provenance", provenance_html(record), level=2, hid="aop_provenance")
            + _section("How this page was produced", note + _methods_inner(record), level=2,
                       hid="aop_methods", source=_ponder_ref(record)))


def _article_html(record, children: dict | None = None) -> str:
    from backend.synthesis.pdf import print_footer_html

    people = "".join(f"<h5>{esc(label)}</h5>{_NOT_COMPLETED}" for label in
                     ("Point of contact", "Contributors", "Coaches"))
    overall_inner = (
        _topic_section(record, "aop_overall_description",
                       "Overall Assessment of the AOP", "aop_overall_inner", level=5)
        + _topic_section(record, "aop_domain_of_applicability",
                         "Domain of Applicability", "aop_doa", level=5)
        + _section("Essentiality of the Key Events", essentiality_table_html(record),
                   level=5, hid="aop_essentiality",
                   badge=record.essentiality.confidence.value,
                   source=[record, _ponder_ref(record)])
        + _topic_section(record, "aop_weight_of_evidence",
                         "Evidence Assessment", "aop_woe", level=5)
        + _topic_section(record, "aop_known_modulating_factors",
                         "Known Modulating Factors", "aop_modulating", level=5)
        + _topic_section(record, "aop_quantitative_considerations",
                         "Quantitative Understanding", "aop_quantitative", level=5)
    )
    summary_inner = (
        _section("Events", _events_table(record), level=4, hid="aop_events", source=record)
        + _section("Network", _NOT_COMPLETED, level=4, hid="aop_network")
        + _section("Prototypical Stressors", _or_not_completed(_stressors_inner(record)),
                   level=4, hid="aop_stressors", source=[record, _ponder_ref(record)])
        + _section("Life Stage, Taxonomic and Sex Applicability", _applicability_inner(record),
                   level=4, hid="aop_applicability", source=record)
    )
    status = _status_inner(record)
    body = (
        f"<h6>AOP: {esc(record.aop_id)}</h6>"
        + _section("Title and Short Name",
                   f'<h1 class="title">{esc(record.title)}</h1>'
                   f"<p>Short name: {esc(record.short_name or '-')}</p>",
                   hid="aop_title", source=record)
        + _section("Graphical Representation",
                   '<p class="text-muted">Not completed. Ponder does not draw the pathway; '
                   "the events and relationships are tabulated in the Summary.</p>",
                   hid="aop_graphic")
        + _section("Point of Contact, Contributors and Coaches", people, hid="aop_people")
        + _section("OECD Information and Status",
                   (f'<table class="table table-bordered thead-light ponder-runconfig"><tbody>'
                    f"{status}</tbody></table>") if status else _NOT_COMPLETED,
                   hid="aop_status", source=record)
        + _section("Abstract", _or_not_completed(_paras(record.abstract)), hid="aop_abstract",
                   source=_ponder_ref(record))
        + _section("Background", _or_not_completed(_paras(record.background)), hid="aop_background",
                   source=_ponder_ref(record))
        + _section("Development Strategy", _NOT_COMPLETED, hid="aop_strategy")
        + _section("Summary", summary_inner, hid="aop_summary", source=record)
        + _section("Overall Assessment of the AOP", overall_inner, hid="aop_overall",
                   source=[record, _ponder_ref(record)])
        + _topic_section(record, "potential_applications",
                         "Considerations for Potential Applications",
                         "aop_applications", level=2)
        + _section("References", _or_not_completed(_references_inner(children)),
                   hid="aop_references", source=_ponder_ref(record))
        + _section("Appendix 1: Key Events", _appendix_events_inner(record), hid="aop_app1",
                   source=record)
        + _section("Appendix 2: Key Event Relationships", _appendix_kers_inner(record),
                   hid="aop_app2", source=[record, _ponder_ref(record)])
        + _section("About this Ponder draft", _about_inner(record), hid="aop_about")
        + print_footer_html(record)
    )
    return f'<div class="doc-container"><article>{body}</article></div>'


def _doc(record, head: str, logo_src: str, children: dict | None = None) -> str:
    page = (f'{_navbar(logo_src)}'
            '<main><div class="wrapper"><div class="doc-wrapper">'
            f'{_toc_html()}{_article_html(record, children)}'
            '</div></div></main>')
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>AOP {esc(record.aop_id)}: {esc(record.title)}</title>'
            f'{head}</head><body class="body-nav">{page}</body></html>')


def build_aop_page_html(record, children: dict | None = None) -> str:
    """The page. ``children`` maps ``ker_id`` to the stored relationship
    assessment; with it the page can list the papers those assessments cite."""
    return _doc(record, f"<style>{page_css(record)}</style>", _logo_data_uri(), children)


# ── Markdown report ───────────────────────────────────────────────────────────

def render_aop_report(record, children: dict | None = None) -> str:
    """The AOP report. Same content as the page, in Markdown and in the same order."""
    from backend.assessment.aop_topics import AOP_TOPIC_REGISTRY
    from backend.assessment.essentiality import (
        ESSENTIALITY_RUBRIC_ATTRIBUTION,
        ESSENTIALITY_RUBRIC_PROVENANCE,
    )

    def topic_md(key: str, level: str = "###") -> list[str]:
        spec = AOP_TOPIC_REGISTRY[key]
        tr = _topic(record, key)
        lines = [f"{level} {spec.label} (Handbook §{spec.handbook_section})", "",
                 (tr.narrative if tr and tr.narrative else "*Not completed.*"), ""]
        if tr and tr.uncertainties:
            lines += [f"**Uncertainties.** {tr.uncertainties}", ""]
        if tr and tr.ungrounded_citations:
            lines += ["**Untraceable citations.** " + ", ".join(tr.ungrounded_citations)
                      + ". Recorded rather than removed: a claim that cannot be traced "
                        "to this AOP's assessed material is a finding.", ""]
        return lines

    out: list[str] = [
        f"# AOP {record.aop_id}: {record.title}",
        "",
        f"**Short name:** {record.short_name or '-'}",
        "",
        "## Graphical representation", "",
        "*Not completed.* Ponder does not draw the pathway; the events and "
        "relationships are tabulated in the Summary.", "",
        "## Point of contact, contributors and coaches", "",
        "- Point of contact: *Not completed.*",
        "- Contributors: *Not completed.*",
        "- Coaches: *Not completed.*", "",
        "## OECD information and status", "",
    ]
    status = [("OECD project", record.oecd_project)] + [
        (k.replace("_", " ").capitalize(), v) for k, v in (record.status or {}).items()]
    status = [(k, v) for k, v in status if v]
    out += [f"- **{k}:** {v}" for k, v in status] or ["*Not completed.*"]
    out += ["", "## Abstract", "", record.abstract or "*Not completed.*", "",
            "## Background", "", record.background or "*Not completed.*", "",
            "## Development strategy", "", "*Not completed.*", "",
            "## Summary", "",
            "### Events", "",
            label_md(record.source_ref or record, field="Key events read from AOP-Wiki"),
            "",
            "| Type | Event | Source | Biological level | Where the level came from |",
            "|---|---|---|---|---|"]
    for ke in record.key_events:
        out.append(f"| {ke.role.value} | {ke.title} | {_ke_source_label(ke)} | "
                   f"{ke.level or '-'} | {_origin_label(ke)} |")
    for ke in record.key_events:
        for offer in ke.match_offered:
            out += ["", f"**{ke.title} - AOP-Wiki reconciliation declined.** "
                    f"{offer.summary()}"]
    out += ["", block_label_md([record, _ponder_ref(record)],
                               fields=("Relationship structure",
                                       "KER confidence summary column")), "",
            ("| KER | Relationship | Source | Adjacency | Crosses levels | "
             "KER confidence summary | Status |"), "|---|---|---|---|---|---|---|"]
    for link in record.ker_links:
        crossing = (f"yes, {link.level_span} level(s)" if link.crosses_levels else "no")
        out.append(f"| {link.ker_id} | {link.title or '-'} | "
                   f"{_link_source_label(link)} | {link.adjacency.value} | "
                   f"{crossing} | "
                   f"{link.ratings.get('ker_confidence_summary') or NOT_SPECIFIED} | "
                   f"{link.status_note()} |")
    stopped = cancelled_links(record)
    if stopped:
        out += ["", "**Stopped at the user's request:** "
                + ", ".join(f"KER {link.ker_id}" for link in stopped)
                + ". These were started and then cancelled, so nothing was stored "
                  "for them. They are not pending and they did not fail."]
    pending = unassessed_links(record)
    if pending:
        out += ["", "**Not assessed, exported as “Not Specified”:** "
                + ", ".join(f"KER {link.ker_id}" for link in pending)
                + ". The AOP-Wiki schema requires a value on every relationship, so "
                  "these carry “Not Specified” rather than being omitted. "
                  "“Not Specified” here means *not assessed*, not *assessed and "
                  "found weak*."]
    for link in record.non_adjacent_links():
        if link.caveat:
            out += ["", f"**KER {link.ker_id} - non-adjacent.** {link.caveat}"]

    stressors = [st.name or st.id for st in record.stressors if st.name or st.id]
    out += ["", "### Network", "", "*Not completed.*", "",
            "### Prototypical stressors", ""]
    out += [f"- {n}" for n in stressors]
    stressor_text = _topic_text(record, "aop_stressors")
    out += ([stressor_text] if stressor_text else []) or ([] if stressors else ["*Not completed.*"])
    out += ["", "### Life stage, taxonomic and sex applicability", ""]
    for label, terms in _applicability_terms(record).items():
        out += [f"**{label} applicability:** " + ("; ".join(terms) if terms else "*Not completed.*"), ""]

    out += ["## Overall assessment of the AOP", "",
            block_label_md([record, _ponder_ref(record)],
                           fields=("AOP structure (ids, titles, adjacency)",
                                   "every narrative and rating below")), ""]
    out += topic_md("aop_overall_description") + topic_md("aop_domain_of_applicability")

    ess = record.essentiality
    out += [(f"### Essentiality of the Key Events (Handbook "
             f"{ESSENTIALITY_RUBRIC_ATTRIBUTION})"), "",
            (f"**Confidence in the supporting data on essentiality, for the entire "
             f"AOP: {ess.confidence.value}.** One confidence level and one rationale "
             f"for the whole pathway; the table below carries evidence only and has "
             f"no confidence column, because the Handbook defines no per-key-event "
             f"rating."), "",
            ess.rationale or "*Not completed.*", "",
            ("| Key event | Study type | What was manipulated | Observed impact | "
             "Grounded statements |"), "|---|---|---|---|---|"]
    for row in ess.evidence:
        impact = (row.observed_impact if not row.has_no_data
                  else "No essentiality evidence was retrieved for this key event.")
        out.append(f"| {row.ke_title or row.ke_id} | {row.study_type or '-'} | "
                   f"{row.what_was_manipulated or '-'} | {impact} | "
                   f"{', '.join(row.statement_ids) or '-'} |")
    if ess.uncertainties:
        out += ["", f"**Uncertainties.** {ess.uncertainties}"]
    out.append("")
    for key in ("aop_weight_of_evidence", "aop_known_modulating_factors",
                "aop_quantitative_considerations"):
        out += topic_md(key)
    out += topic_md("potential_applications", "##")

    out += ["## References", ""]
    refs = _children_references(children)
    out += [f"{i}. {text}" + (f" [link]({url})" if url else "")
            for i, (text, url) in enumerate(refs, 1)] or ["*Not completed.*"]

    out += ["", "## Appendix 1: Key events", "",
            "| Type | Key event | Short name | Biological level | Organ term | Cell term | "
            "Components (action, process, object) | Source |",
            "|---|---|---|---|---|---|---|---|"]
    for ke in record.key_events:
        organ = ke.structure.organ_term.name if ke.structure.organ_term else "-"
        cell = ke.structure.cell_term.name if ke.structure.cell_term else "-"
        out.append(f"| {ke.role.value} | [{ke.title}]({_source_links.event_url(ke.aopwiki_ke_id, ke.id)}) | "
                   f"{ke.structure.short_name} | {ke.level or '-'} | {organ} | {cell} | "
                   f"{_ke_components(ke) or '-'} | {_ke_source_label(ke)} |")
    out += ["", "## Appendix 2: Key event relationships", "",
            "| KER | Upstream event | Downstream event | Adjacency | "
            "Quantitative understanding | KER confidence summary | Status |",
            "|---|---|---|---|---|---|---|"]
    for link in record.ker_links:
        up, down = record.link_endpoints(link)
        out.append(
            f"| [{link.ker_id}]({_source_links.relationship_url(link.ker_id)}) | "
            f"{up.title if up else '-'} | {down.title if down else '-'} | {link.adjacency.value} | "
            f"{_rating_for_export(link, 'quantitative_understanding')} | "
            f"{_rating_for_export(link, 'ker_confidence_summary')} | {link.status_note()} |")

    out += ["", "## About this Ponder draft", "",
            (f"*Ponder draft, for expert adjudication. AOP evaluation `{record.id}` "
             f"v{record.version}, last recomputed "
             f"{record.last_recomputed_at.strftime('%Y-%m-%d %H:%M UTC')}. "
             f"AOP-Wiki snapshot `{record.snapshot_version or 'unknown'}`.*"),
            "", provenance_note(record), "",
            *([f"> **{attention_text(record)}**", ""] if attention_text(record) else []),
            label_md(record.source_ref or record, field="This AOP record"), ""]

    from backend.benchmark.eligibility import (
        benchmark_eligibility_report,
        lossy_field_manifest,
    )
    from backend.synthesis.export_bundle import provenance_md
    out += [provenance_md(record).replace("\n## Provenance", "\n### Provenance", 1)]

    out += ["### How this report was produced", "",
            f"> **Independence.** {INDEPENDENCE_STATEMENT}", "",
            ("Each relationship was assessed on its own against the Handbook §3 "
             "rubrics; the sections above integrate those stored assessments and "
             "retrieved nothing and re-rated nothing. No aggregate High/Moderate/Low "
             "is produced for the AOP: §4 integrates the component assessments "
             "rather than reproducing them."), "",
            f"Essentiality rubric provenance: {ESSENTIALITY_RUBRIC_PROVENANCE}", "",
            label_md(_ponder_ref(record), field="This report"), ""]
    if record.degradations:
        out += ["What this derivation had to do differently:", ""]
        out += [f"- {d}" for d in record.degradations]
        out.append("")
    manifest = lossy_field_manifest(record)
    if manifest:
        out += ["### What this export cannot carry back", "",
                ("Declared rather than discovered: schema-validity proves the "
                 "document is well-formed, not that every field survives a round "
                 "trip."), "",
                "| Field | What happens to it | Why |", "|---|---|---|"]
        for row in manifest:
            out.append(f"| `{row['field']}` | {row['kind']} | {row['detail']} |")
        eligibility = benchmark_eligibility_report(record)
        out += ["", (f"Benchmark eligibility: {eligibility['n_eligible']} of "
                     f"{len(record.ker_links)} relationship(s) could be compared "
                     f"against an AOP-Wiki reference rating.")]
    out += ["", f"*{INDEPENDENCE_STATEMENT}*", ""]
    return "\n".join(out) + "\n"
