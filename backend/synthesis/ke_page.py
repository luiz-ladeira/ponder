"""
The key-event surfaces: Markdown, HTML and AOP-Wiki XML, plus the proposal ZIP.

Presentation only. Every value printed here was written through
``backend.models.ke.write_field``, so each one arrives with its policy and its
author already attached; this module prints that label beside the value and
computes nothing.

The field label is not decoration. A drafted description and an authored
regulatory-significance statement are different kinds of claim, and a page that
prints them in the same typeface with no attribution is the failure the field
policy exists to prevent.
"""

from __future__ import annotations

import html as _html
import logging
from typing import Any

from lxml import etree

from backend.assessment.ke_topics import KE_TOPIC_REGISTRY, FieldPolicy

log = logging.getLogger(__name__)

_NS = "http://www.aopkb.org/aop-xml"


def esc(value: Any) -> str:
    return _html.escape("" if value is None else str(value))


def _ordered_fields(record):
    for key, topic in KE_TOPIC_REGISTRY.items():
        value = record.fields.get(key)
        if value is None or not (value.text or "").strip():
            continue
        yield topic, value


# ── Markdown ──────────────────────────────────────────────────────────────────

def render_ke_report(record) -> str:
    from backend.synthesis.export_bundle import provenance_md

    structure = record.structure
    out = [
        f"# Key Event {record.ke_id}: {structure.title}",
        "",
        f"**Short name:** {structure.short_name}  ",
        f"**Evaluation:** {record.id} (v{record.version})  ",
        "",
        "> **This is a proposal for a person to review and submit.** It is not an",
        "> AOP-Wiki page and Ponder does not write to AOP-Wiki. Each section below",
        "> names who wrote it and what it rests on.",
        "",
    ]
    for topic, value in _ordered_fields(record):
        out += ["", f"## {topic.label} (§{topic.handbook_section})", "",
                value.text, "", f"*{value.label()}.*"]
        if value.policy is FieldPolicy.LLM_DRAFT_GROUNDED:
            out += ["", "| Sentence | Spans |", "|---|---|"]
            for s in value.sentences:
                ids = ", ".join(s.statement_ids) or "—"
                out.append(f"| {s.text.replace('|', '/')} | {ids} |")

    missing = [t.label for k, t in KE_TOPIC_REGISTRY.items()
               if k not in record.fields]
    if missing:
        out += ["", "## Sections not completed", "",
                ("Listed rather than omitted: a section that is absent from a page "
                 "reads as a section with nothing to say."), ""]
        out += [f"- {m}" for m in missing]

    complete, why = record.is_complete()
    if not complete:
        out += ["", "## This run is partial", "", why]
    out.append(provenance_md(record))
    return "\n".join(out) + "\n"


# ── HTML ──────────────────────────────────────────────────────────────────────

def build_ke_page_html(record) -> str:
    from backend.synthesis.aopwiki_page import (
        _EXTRA_CSS, _logo_data_uri, _navbar, _paras, _read_asset, _section,
    )
    from backend.synthesis.export_bundle import provenance_html

    note = ('<div class="ponder-note"><strong>Ponder draft — a proposal for human '
            'submission.</strong> This is not an AOP-Wiki page, and Ponder does '
            'not write to AOP-Wiki. Each section names who wrote it and what it '
            'rests on.</div>')
    body = [note, provenance_html(record),
            f"<h6>Key event: {esc(record.ke_id)}</h6>",
            _section("Title", f'<h1 class="title">{esc(record.structure.title)}</h1>',
                     hid="ke_title")]
    for topic, value in _ordered_fields(record):
        inner = _paras(value.text)
        inner += f'<p class="text-muted"><small>{esc(value.label())}.</small></p>'
        if value.policy is FieldPolicy.LLM_DRAFT_GROUNDED and value.sentences:
            rows = "".join(
                f"<tr><td>{esc(s.text)}</td><td>{esc(', '.join(s.statement_ids)) or '—'}</td></tr>"
                for s in value.sentences)
            inner += ('<div class="table-responsive"><table class="table table-bordered">'
                      '<thead class="thead-light"><tr><th>Sentence</th>'
                      f'<th>Spans</th></tr></thead><tbody>{rows}</tbody></table></div>')
        body.append(_section(f"{topic.label} (§{topic.handbook_section})", inner,
                             hid=f"ke_{topic.key}"))
    from backend.synthesis.pdf import print_footer_css, print_footer_html

    body.append(print_footer_html(record))
    css = (_read_asset("bootstrap.min.css") + "\n" + _read_asset("application.css")
           + "\n" + _EXTRA_CSS + "\n" + print_footer_css(record))
    article = f'<div class="doc-container"><article>{"".join(body)}</article></div>'
    page = (f'{_navbar(_logo_data_uri())}'
            '<main><div class="wrapper"><div class="doc-wrapper">'
            f'{article}</div></div></main>')
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>Key Event {esc(record.ke_id)}: {esc(record.structure.title)}</title>'
            f'<style>{css}</style></head><body class="body-nav">{page}</body></html>')


# ── AOP-Wiki XML ──────────────────────────────────────────────────────────────

def build_ke_xml_document(record, origins=None):
    """A self-contained ``<data>`` document carrying this key event (NA-12).

    The drafted fields overwrite the structure's own before the entity is
    built, so the document carries what the page shows and not a stale copy of
    what the snapshot held.
    """
    from backend.synthesis.aopwiki_xml import (
        OriginMap, assemble_document, build_key_event_element, _guid,
    )
    from backend.synthesis.export_bundle import provenance_element

    origins = origins if origins is not None else OriginMap()
    structure = record.structure.model_copy(deep=True)
    if (d := record.fields.get("description")) is not None and d.text:
        structure.description = d.text
    if (m := record.fields.get("how_it_is_measured")) is not None and m.text:
        structure.measurement_methodology = m.text
    if (r := record.fields.get("references")) is not None and r.text:
        # The XSD has no key-event references element of its own beyond this
        # free-text one; §2K goes there.
        structure.evidence_supporting_taxonomic_applicability = (
            structure.evidence_supporting_taxonomic_applicability or None)

    holder = etree.Element(f"{{{_NS}}}holder")
    guid = _guid("events", structure.aop_wiki_id or structure.id, structure.id)
    ke_el = build_key_event_element(holder, structure, guid=guid, origins=origins)
    if (r := record.fields.get("references")) is not None and r.text:
        _insert_references(ke_el, r.text, origins, guid)

    vendor_children = [provenance_element(record), _field_policy_element(record)]
    root = assemble_document(
        key_events=[ke_el], origins=origins, vendor_children=vendor_children,
        vendor_name="ponder-key-event-proposal",
        vendor_id=_guid("ponder-ke", record.id))
    return root


def _insert_references(ke_el, text: str, origins, guid: str) -> None:
    """``<references>`` in its XSD position: after key-event-stressors, before source."""
    from backend.synthesis.aopwiki_xml import Origin

    el = etree.Element(f"{{{_NS}}}references")
    el.text = text
    anchor = ke_el.find(f"{{{_NS}}}source")
    if anchor is not None:
        anchor.addprevious(el)
    else:
        ke_el.append(el)
    origins.record(f"key-event[{guid}]/references", Origin.PONDER_SYSTEM,
                   detail="assembled from admitted spans only")


def _field_policy_element(record):
    """Who wrote each field, as a machine-readable block.

    The same facts the page prints. A reader of the XML alone can tell a
    drafted sentence from an authored one, which is the whole contract of
    NA-10's field policy.
    """
    el = etree.Element("field-policy")
    for key, value in record.fields.items():
        f = etree.SubElement(el, "field")
        f.set("name", key)
        f.set("policy", value.policy.value)
        f.set("author-kind", value.author_kind)
        if value.authored_by:
            f.set("authored-by", value.authored_by)
        if value.checked_in_ponder_by:
            f.set("checked-in-ponder-by", value.checked_in_ponder_by)
        for s in value.sentences:
            s_el = etree.SubElement(f, "sentence")
            s_el.set("statement-ids", " ".join(s.statement_ids))
            s_el.text = s.text
    return el


# ── the proposal bundle ───────────────────────────────────────────────────────

def build_ke_proposal_bundle(record) -> dict[str, Any]:
    from backend.synthesis import export_names
    from backend.synthesis.aopwiki_xml import OriginMap
    from backend.synthesis.export_bundle import attach_bundle_files

    origins = OriginMap()
    xml = etree.tostring(build_ke_xml_document(record, origins),
                         encoding="unicode", pretty_print=True)
    # UX-11: the entry names come from the one naming module. This used to build
    # a ``ke_<id>_v<n>`` stem here, which named the same two renditions a
    # different way from every other export; docs/EXPORTS.md has the grammar.
    # proposal.htm and fields.csv keep their fixed names on purpose: a ZIP entry
    # path is a contract with whatever script reads the bundle.
    xml_name = export_names.export_filename(record, "aopwiki-xml", "xml")
    report_name = export_names.export_filename(record, "report", "md")
    bundle: dict[str, Any] = {
        "proposal.htm": build_ke_page_html(record),
        xml_name: xml,
        report_name: render_ke_report(record),
        "fields.csv": _fields_csv(record),
    }
    return attach_bundle_files(
        bundle, record, origins_csv=origins.csv(), xml_name=xml_name,
        descriptions={
            "proposal.htm": "The key event, laid out for reading and printing.",
            report_name: "The same content as Markdown.",
            "fields.csv": "One row per field: its policy, its author and its spans.",
        })


def _fields_csv(record) -> str:
    """OD-13's CSV for tables: the field table, as a table."""
    import csv
    import io

    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["field", "handbook_section", "policy", "author_kind",
                "authored_by", "checked_in_ponder_by", "n_sentences",
                "statement_ids"])
    for key, value in record.fields.items():
        topic = KE_TOPIC_REGISTRY.get(key)
        w.writerow([key, topic.handbook_section if topic else "",
                    value.policy.value, value.author_kind, value.authored_by,
                    value.checked_in_ponder_by, len(value.sentences),
                    " ".join(value.statement_ids())])
    return buf.getvalue()


def build_ke_proposal_zip(record) -> bytes:
    from backend.synthesis.export_bundle import zip_bytes

    return zip_bytes(build_ke_proposal_bundle(record))


__all__ = [
    "build_ke_page_html", "build_ke_proposal_bundle", "build_ke_proposal_zip",
    "build_ke_xml_document", "render_ke_report",
]
