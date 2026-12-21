"""
The key-event surfaces: Markdown, HTML and AOP-Wiki XML.

The page follows the AOP-Wiki key event section order: title and short name,
key event components, AOPs including this key event (with its role), stressors,
biological context, applicability, description, how it is measured, domain of
applicability, evidence for chemical initiation (molecular initiating events),
regulatory significance (adverse outcomes) and references. A section with
nothing in it says "Not completed". Everything that is Ponder's own sits in a
trailing "About this Ponder draft" section.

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
from backend.synthesis.policy_text import INDEPENDENCE_STATEMENT

log = logging.getLogger(__name__)

_NS = "http://www.aopkb.org/aop-xml"


def esc(value: Any) -> str:
    return _html.escape("" if value is None else str(value))


NOT_COMPLETED = "Not completed."


def _text_of(record, key: str) -> tuple[str, str]:
    """(text, who wrote it) of one drafted or authored field, or ("", "")."""
    value = record.fields.get(key)
    if value is None or not (value.text or "").strip():
        return "", ""
    return value.text.strip(), value.label()


def ke_sections(record) -> list[dict]:
    """The page as data, in the key event page order.

    Each section is ``{"label", "hid", "items"}``; an item is ``(text, url, note)``.
    An empty ``items`` list is a section that is not completed. A section that
    applies to one role only (chemical initiation to a molecular initiating
    event, regulatory significance to an adverse outcome) is left out for the
    other roles.
    """
    from backend.synthesis.ke_block import _aops_containing

    s = record.structure
    aops = _aops_containing(s)
    roles = {a["role"] for a in aops}

    def prose(*keys: str, prefix: bool = False) -> list[tuple]:
        out = []
        for key in keys:
            text, note = _text_of(record, key)
            if text:
                label = f"{KE_TOPIC_REGISTRY[key].label}: " if prefix else ""
                out.append((label + text, None, note))
        return out

    level = getattr(s.biological_organization_level, "value", "") if s.biological_organization_level else ""
    context = [(f"{label}: {value}", None, "") for label, value in (
        ("Level of biological organisation", level),
        ("Organ term", s.organ_term.name if s.organ_term else ""),
        ("Cell term", s.cell_term.name if s.cell_term else "")) if value]
    components = [("; ".join(f"{k}: {c[k]}" for k in ("process", "object", "action") if c.get(k)), None, "")
                  for c in s.components]
    sections = [
        {"label": "Title and short name", "hid": "ke_title",
         "items": [(s.title, None, ""), (f"Short name: {s.short_name}", None, "")]},
        {"label": "Key event components (process, object, action)", "hid": "ke_components",
         "items": [c for c in components if c[0]]},
        {"label": "AOPs including this key event", "hid": "ke_aops",
         "items": [(f"AOP {a['aop_id']} ({a['role']}): {a['title']}", a["url"], "") for a in aops]},
        {"label": "Stressors", "hid": "ke_stressors",
         "items": [(st.get("name") or st.get("id", ""), None, "") for st in s.stressors
                   if st.get("name") or st.get("id")]},
        {"label": "Biological context", "hid": "ke_context", "items": context},
        {"label": "Taxonomic, life stage and sex applicability", "hid": "ke_applicability",
         "items": prose("taxonomic_applicability", "life_stage_applicability",
                        "sex_applicability", prefix=True)},
        {"label": "Description", "hid": "ke_description", "items": prose("description")},
        {"label": "How it is measured or detected", "hid": "ke_measured",
         "items": prose("how_it_is_measured") + prose("method_validation_status", prefix=True)},
        {"label": "Domain of applicability", "hid": "ke_domain",
         "items": prose("applicability_evidence_call")},
    ]
    if "MIE" in roles:
        sections.append({"label": "Evidence for chemical initiation", "hid": "ke_initiation",
                         "items": []})
    regulatory = prose("regulatory_significance")
    if "AO" in roles or regulatory:
        sections.append({"label": "Regulatory significance of the adverse outcome",
                         "hid": "ke_regulatory", "items": regulatory})
    sections.append({"label": "References", "hid": "ke_references", "items": prose("references")})
    return sections


def _grounded_fields(record):
    """The drafted fields, with the sentence-by-sentence spans they rest on."""
    for key, topic in KE_TOPIC_REGISTRY.items():
        value = record.fields.get(key)
        if (value is not None and (value.text or "").strip()
                and value.policy is FieldPolicy.LLM_DRAFT_GROUNDED and value.sentences):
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
    ]
    for sec in ke_sections(record):
        out += ["", f"## {sec['label']}", ""]
        if not sec["items"]:
            out.append(f"*{NOT_COMPLETED}*")
        multi = len(sec["items"]) > 1 and sec["hid"] not in ("ke_title",)
        for text, url, note in sec["items"]:
            line = f"[{text}]({url})" if url else text
            out.append(f"- {line}" if multi else line)
            if note:
                out += ["", f"*{note}.*"]
            out.append("")

    out += ["", "## About this Ponder draft", ""]
    out.append(provenance_md(record).replace("\n## Provenance", "\n### Provenance", 1))
    out += ["### How this report was produced", "",
            f"> **Independence.** {INDEPENDENCE_STATEMENT}", "",
            "This is a Ponder draft for a person to review. It is not an AOP-Wiki page, "
            "and Ponder does not write to AOP-Wiki. Each section names who wrote it and "
            "what it rests on.", ""]
    complete, why = record.is_complete()
    if not complete:
        out += ["**This run is partial.** " + why, ""]
    for topic, value in _grounded_fields(record):
        out += [f"#### Grounded sentences: {topic.label} (section {topic.handbook_section})", "",
                "| Sentence | Spans |", "|---|---|"]
        for sent in value.sentences:
            ids = ", ".join(sent.statement_ids) or "-"
            out.append(f"| {sent.text.replace('|', '/')} | {ids} |")
        out.append("")
    return "\n".join(out) + "\n"


# ── HTML ──────────────────────────────────────────────────────────────────────

def build_ke_page_html(record) -> str:
    from backend.synthesis.aopwiki_page import (
        _logo_data_uri, _navbar, _paras, _section, page_css,
    )
    from backend.synthesis.export_bundle import provenance_html

    body = [f"<h6>Key event: {esc(record.ke_id)}</h6>"]
    for sec in ke_sections(record):
        if not sec["items"]:
            inner = f'<p class="text-muted">{NOT_COMPLETED}</p>'
        elif sec["hid"] == "ke_title":
            inner = f'<h1 class="title">{esc(sec["items"][0][0])}</h1><p>{esc(sec["items"][1][0])}</p>'
        else:
            parts = []
            for text, url, note in sec["items"]:
                shown = (f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(text)}</a>'
                         if url else None)
                parts.append((f"<p>{shown}</p>" if shown else _paras(text))
                             + (f'<p class="text-muted"><small>{esc(note)}.</small></p>' if note else ""))
            inner = "".join(parts)
        body.append(_section(sec["label"], inner, hid=sec["hid"]))

    produced = ('<p>This is a Ponder draft for a person to review. It is not an AOP-Wiki '
                'page, and Ponder does not write to AOP-Wiki. Each section names who wrote '
                'it and what it rests on.</p>'
                f'<div class="ponder-independence">{esc(INDEPENDENCE_STATEMENT)}</div>')
    complete, why = record.is_complete()
    if not complete:
        produced += f'<p class="ponder-note"><strong>This run is partial.</strong> {esc(why)}</p>'
    for topic, value in _grounded_fields(record):
        rows = "".join(
            f"<tr><td>{esc(sent.text)}</td><td>{esc(', '.join(sent.statement_ids)) or '-'}</td></tr>"
            for sent in value.sentences)
        produced += (f"<h5>Grounded sentences: {esc(topic.label)} (section {esc(topic.handbook_section)})</h5>"
                     '<div class="table-responsive"><table class="table table-bordered">'
                     '<thead class="thead-light"><tr><th>Sentence</th><th>Spans</th></tr></thead>'
                     f"<tbody>{rows}</tbody></table></div>")
    about = _section(
        "About this Ponder draft",
        _section("Provenance", provenance_html(record), level=3, hid="about_provenance")
        + _section("How this page was produced", produced, level=3, hid="about_produced"),
        hid="about_ponder")
    from backend.synthesis.pdf import print_footer_html

    body += [about, print_footer_html(record)]
    article = f'<div class="doc-container"><article>{"".join(body)}</article></div>'
    page = (f'{_navbar(_logo_data_uri())}'
            '<main><div class="wrapper"><div class="doc-wrapper">'
            f'{article}</div></div></main>')
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>Key Event {esc(record.ke_id)}: {esc(record.structure.title)}</title>'
            f'<style>{page_css(record)}</style></head><body class="body-nav">{page}</body></html>')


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


__all__ = [
    "NOT_COMPLETED", "build_ke_page_html", "build_ke_xml_document", "ke_sections",
    "render_ke_report",
]
