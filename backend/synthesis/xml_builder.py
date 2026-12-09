"""
AOP-Wiki XSD-compliant XML builder.
Export mapping:
  weight-of-evidence/value                    ← overall_ker_woe
  weight-of-evidence/biological-plausibility  ← biological_plausibility.narrative
  weight-of-evidence/emperical-support-linkage← empirical_support.narrative  (typo kept)
  weight-of-evidence/uncertainties-or-inconsistencies ← joined uncertainties
  evidence-collection-strategy                ← KER's own evidence_collection_strategy (if present)
  vendor-specific[@name="aop-causality-assessor"] ← full TailoredBHAssessment + metadata
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import xmlschema
from lxml import etree

from backend.models import EvaluationRecord, canonical_sex

log = logging.getLogger(__name__)

_NS = "http://www.aopkb.org/aop-xml"
_SCHEMA_PATH = Path(__file__).parent.parent.parent / "schema" / "aop-wiki.xsd"


def _el(parent: etree._Element, tag: str, text: str | None = None, **attrs) -> etree._Element:
    child = etree.SubElement(parent, f"{{{_NS}}}{tag}", **attrs)
    if text is not None:
        child.text = text
    return child


def build_ker_xml(record: EvaluationRecord) -> etree._Element:
    """Build a <data> element containing the evaluated KER, XSD-compliant."""
    root = etree.Element(f"{{{_NS}}}data", nsmap={None: _NS})
    ker_el = etree.SubElement(root, f"{{{_NS}}}key-event-relationship", id=record.ker_structure.id)

    # title block
    title_el = _el(ker_el, "title")
    _el(title_el, "upstream-id", record.ker_structure.upstream_ke_id)
    _el(title_el, "downstream-id", record.ker_structure.downstream_ke_id)
    _el(title_el, "detail-level", record.ker_structure.detail_level.value)

    if record.ker_structure.description:
        _el(ker_el, "description", record.ker_structure.description)

    # evidence-collection-strategy = the KER's own strategy text (minOccurs=0;
    # omit the element entirely when absent — stays XSD-valid)
    ecs = record.ker_structure.evidence_collection_strategy
    if ecs and ecs.strip():
        _el(ker_el, "evidence-collection-strategy", ecs.strip())

    # weight-of-evidence = the three rated KER axes mapped to XSD fields
    if record.tailored_bh:
        tbh = record.tailored_bh
        woe_el = _el(ker_el, "weight-of-evidence")
        # NOTE: the XSD element name stays "value" (AOP-Wiki schema-bound); this carries
        # the Ponder "KER confidence summary indicator" (a convenience, not a Handbook element).
        _el(woe_el, "value", tbh.overall_ker_woe.value)
        _el(woe_el, "biological-plausibility", tbh.biological_plausibility.narrative)
        _el(woe_el, "emperical-support-linkage",  # keep schema's spelling
            tbh.empirical_support.narrative)
        qu_axis = tbh.quantitative_understanding or tbh.essentiality  # legacy fallback
        # Prefer the dedicated Uncertainties & Inconsistencies synthesis topic's
        # narrative; fall back to joining the three rated axes' uncertainties.
        unc_tr = record.topic_results.get("uncertainties_inconsistencies")
        uncertainties = (unc_tr.narrative.strip() if unc_tr and unc_tr.narrative else "") or " | ".join(
            filter(None, [
                tbh.biological_plausibility.uncertainties,
                tbh.empirical_support.uncertainties,
                qu_axis.uncertainties if qu_axis else None,
            ])
        )
        if uncertainties:
            _el(woe_el, "uncertainties-or-inconsistencies", uncertainties)

    # known-modulating-factors (XSD: after weight-of-evidence, before quantitative-
    # understanding). Populated from the modulating_factors topic as a text summary.
    _build_known_modulating_factors(ker_el, record)

    # quantitative-understanding (design Step 2). Order: after known-modulating-factors,
    # before applicability.
    _build_quantitative_understanding(ker_el, record)

    # applicability — prefer the topic-derived tables (design Step 3); fall back to
    # the AOP-Wiki structural applicability when no topics were produced.
    _build_applicability(ker_el, record)

    # references
    if record.ker_structure.references:
        _el(ker_el, "references", record.ker_structure.references)

    # source
    if record.ker_structure.source:
        _el(ker_el, "source", record.ker_structure.source)

    # uri
    if record.ker_structure.uri:
        _el(ker_el, "uri", record.ker_structure.uri)

    # timestamps
    if record.ker_structure.creation_timestamp:
        _el(ker_el, "creation-timestamp", record.ker_structure.creation_timestamp.isoformat())
    if record.ker_structure.last_modification_timestamp:
        _el(ker_el, "last-modification-timestamp",
            record.ker_structure.last_modification_timestamp.isoformat())

    # vendor-specific: full machine-readable superset. Per the AOP-Wiki XSD this is
    # a sibling of <key-event-relationship> under <data> (NOT a child of the KER),
    # so attach it to the root — otherwise the export fails XSD validation.
    vendor_el = etree.SubElement(
        root, f"{{{_NS}}}vendor-specific",
        attrib={
            "id": record.id,
            "name": "aop-causality-assessor",
            "version": "1",
        }
    )
    _build_vendor_specific(vendor_el, record)

    return root


# The XSD <sex> controlled vocabulary + the free-text->enum normaliser live in
# backend.models.xsd_types (canonical_sex) so the topic engine, the report tables
# and this XML export all agree on the same sex terms.


def _build_known_modulating_factors(ker_el: etree._Element, record: EvaluationRecord) -> None:
    """Populate <known-modulating-factors> (xs:string) from the modulating_factors topic."""
    tr = record.topic_results.get("modulating_factors")
    if tr is None:
        return
    if tr.no_evidence or not tr.table_rows:
        text = "No modulating factors with solid evidence in the retrieved Open Access literature."
    else:
        parts = []
        for row in tr.table_rows:
            factor = row.get("factor", "")
            details = row.get("details", "")
            effect = row.get("effect_on_ker", "")
            parts.append(f"{factor} ({details}): {effect}".strip())
        text = "; ".join(p for p in parts if p)
    if text:
        _el(ker_el, "known-modulating-factors", text)


def _build_applicability(ker_el: etree._Element, record: EvaluationRecord) -> None:
    """Populate <applicability> with XSD-valid entries only.

    The XSD ``taxonomy-id`` attribute is a GUID (an AOP-Wiki internal id), so the
    LLM-derived NCBI taxonomy IDs cannot be placed there; the full taxonomic table
    (NCBI ids + Europe PMC references) is preserved in the report tables and the
    vendor-specific superset instead. Here we emit:
      - sex entries whose term matches the XSD enumeration (from the topic), and
      - taxonomy entries from the AOP-Wiki structural snapshot (genuine GUIDs).
    """
    from backend.models import ConfidenceLevel as _CL

    sex_topic = record.topic_results.get("sex_applicability")

    def _ev(value: str) -> str:
        try:
            return _CL(value).value
        except Exception:  # noqa: BLE001
            return _CL.NOT_SPECIFIED.value

    # Canonicalise each sex term onto the XSD controlled vocabulary. Near-miss
    # variants ("males", "both sexes", ...) are mapped so the row still serialises;
    # a genuinely unmappable term is LOGGED and skipped, never silently dropped
    # (audit finding F3).
    rows_sex = []
    for r in (sex_topic.table_rows if sex_topic else []):
        canon = canonical_sex(r.get("term"))
        if canon is None:
            log.warning(
                "sex applicability term %r is not in the XSD controlled vocabulary "
                "and could not be normalised — omitted from the XML <sex> enum "
                "(still shown in the report tables).", r.get("term"),
            )
            continue
        rows_sex.append({**r, "term": canon})
    struct = record.ker_structure.applicability
    struct_tax = struct.taxonomy if struct else []

    if not rows_sex and not struct_tax:
        return

    app_el = _el(ker_el, "applicability")
    for r in rows_sex:
        sx_el = etree.SubElement(app_el, f"{{{_NS}}}sex")
        _el(sx_el, "evidence", _ev(r.get("evidence", "Not Specified")))
        _el(sx_el, "sex", r["term"])
    for tx in struct_tax:
        tx_el = etree.SubElement(
            app_el, f"{{{_NS}}}taxonomy", attrib={"taxonomy-id": tx.taxonomy_id}
        )
        _el(tx_el, "evidence", tx.evidence.value)


def _build_quantitative_understanding(ker_el: etree._Element, record: EvaluationRecord) -> None:
    """Populate the XSD quantitative-understanding element from the QU rated topic.

    Pulls structured sub-elements (response-response / time-scale / feedback) from
    the QU TopicResult.extra when present; falls back to the narrative for the
    required <description>. Omitted entirely when there is no QU axis (stays XSD-valid).
    """
    tbh = record.tailored_bh
    qu_axis = tbh.quantitative_understanding if tbh else None
    if qu_axis is None and tbh is not None:
        qu_axis = tbh.essentiality  # legacy rows have no QU; nothing meaningful to map
        if tbh.quantitative_understanding is None and "quantitative_understanding" not in record.topic_results:
            return
    if qu_axis is None:
        return

    tr = record.topic_results.get("quantitative_understanding")
    extra = (tr.extra if tr else {}) or {}
    description = (qu_axis.narrative or "").strip() or (tr.narrative if tr else "") or "Not specified."

    qu_el = _el(ker_el, "quantitative-understanding")
    _el(qu_el, "description", description)
    rr = (extra.get("response_response") or "").strip()
    if rr:
        _el(qu_el, "response-response-relationship", rr)
    ts = (extra.get("time_scale") or "").strip()
    if ts:
        _el(qu_el, "time-scale", ts)
    fb = (extra.get("feedback_loops") or "").strip()
    if fb:
        _el(qu_el, "feedforward-feedback-loops", fb)


def _build_vendor_specific(parent: etree._Element, record: EvaluationRecord) -> None:
    meta = etree.SubElement(parent, "evaluation-metadata")
    meta.set("evaluation-id", record.id)
    meta.set("ker-id", record.ker_id)
    meta.set("version", str(record.version))
    meta.set("snapshot", record.aop_wiki_snapshot_version)
    meta.set("created-at", record.created_at.isoformat())

    if record.tailored_bh:
        tbh_el = etree.SubElement(parent, "tailored-bh-assessment")
        tbh_el.set("overall-woe", record.tailored_bh.overall_ker_woe.value)
        rollup_el = etree.SubElement(tbh_el, "rollup-rationale")
        rollup_el.text = record.tailored_bh.rollup_rationale
        _tbh = record.tailored_bh
        _qu = _tbh.quantitative_understanding or _tbh.essentiality  # legacy fallback
        _axes = [
            ("biological_plausibility", _tbh.biological_plausibility),
            ("empirical_support", _tbh.empirical_support),
        ]
        if _qu is not None:
            _axes.append(
                ("quantitative_understanding" if _tbh.quantitative_understanding else "essentiality", _qu)
            )
        for key, cr in _axes:
            c_el = etree.SubElement(tbh_el, "criterion")
            c_el.set("id", key)
            c_el.set("rating", cr.rating.value)
            # The count, not the band it used to carry: the band was derived from
            # this number alone and read as a second verdict beside the rating
            # (decision D-06).
            if cr.n_distinct_sources is not None:
                c_el.set("distinct-sources", str(cr.n_distinct_sources))
            narr = etree.SubElement(c_el, "narrative")
            narr.text = cr.narrative
            unc = etree.SubElement(c_el, "uncertainties")
            unc.text = cr.uncertainties
            sup_ids = etree.SubElement(c_el, "supporting-statement-ids")
            sup_ids.text = " ".join(cr.supporting_statement_ids)
            ctr_ids = etree.SubElement(c_el, "counter-statement-ids")
            ctr_ids.text = " ".join(cr.counter_statement_ids)

    # Full per-topic results (design §4) as a machine-readable superset — preserves
    # the topic narratives, tables (NCBI ids + Europe PMC refs), methods, and
    # uncertainties that cannot all be expressed in the constrained XSD elements.
    if record.topic_results:
        topics_el = etree.SubElement(parent, "topic-results")
        for key, tr in record.topic_results.items():
            t_el = etree.SubElement(topics_el, "topic")
            t_el.set("key", key)
            t_el.set("kind", tr.kind)
            if tr.rating is not None:
                t_el.set("rating", tr.rating.value)
            if tr.no_evidence:
                t_el.set("no-evidence", "true")
            narr = etree.SubElement(t_el, "narrative")
            narr.text = tr.narrative
            if tr.methods:
                m_el = etree.SubElement(t_el, "methods")
                m_el.text = tr.methods
            if tr.uncertainties:
                u_el = etree.SubElement(t_el, "uncertainties")
                u_el.text = tr.uncertainties
            if tr.table_rows:
                rows_el = etree.SubElement(t_el, "table-rows")
                rows_el.text = json.dumps(tr.table_rows)

    stmts_el = etree.SubElement(parent, "grounded-statements")
    for s in record.statements:
        s_el = etree.SubElement(stmts_el, "statement")
        s_el.set("id", s.id)
        s_el.set("consideration", s.consideration_key)
        s_el.set("status", s.status.value)
        s_el.set("supports", str(s.supports).lower())
        s_el.set("tier", str(s.study_design_tier))
        claim_el = etree.SubElement(s_el, "claim")
        claim_el.text = s.claim
        span_el = etree.SubElement(s_el, "span")
        span_el.set("pmcid", s.span.pmcid)
        span_el.set("section-xpath", s.span.section_xpath)
        span_el.set("para-idx", str(s.span.paragraph_index))
        span_el.set("char-start", str(s.span.char_start))
        span_el.set("char-end", str(s.span.char_end))
        quote_el = etree.SubElement(s_el, "verbatim-quote")
        quote_el.text = s.span.verbatim_quote


def validate_xml(root: etree._Element, schema_path: Path | None = None) -> list[str]:
    """Validate against the AOP-Wiki XSD. Returns list of error strings (empty = valid)."""
    path = schema_path or _SCHEMA_PATH
    try:
        schema = xmlschema.XMLSchema11(str(path))
        xml_str = etree.tostring(root, encoding="unicode")
        errors = list(schema.iter_errors(xml_str))
        return [str(e) for e in errors]
    except Exception as exc:
        return [f"Schema validation error: {exc}"]


def export_to_file(record: EvaluationRecord, output_path: Path) -> list[str]:
    """Build XML, validate, write to file. Returns validation errors (empty = success)."""
    root = build_ker_xml(record)
    errors = validate_xml(root)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tree = etree.ElementTree(root)
    tree.write(str(output_path), encoding="UTF-8", xml_declaration=True, pretty_print=True)
    if errors:
        log.warning("XML validation warnings for %s: %s", record.id, errors)
    else:
        log.info("Valid AOP-Wiki XML written to %s", output_path)
    return errors
