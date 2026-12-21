"""
AOP-level export: the AOP-Wiki-format page and a Markdown report.

Three things here are export POLICY rather than rendering, and each exists
because the alternative would misinform a reader:

* **An unassessed relationship exports "Not Specified", never nothing.**
  Leaving it out would drop the relationship from the pathway, and "Not
  Specified" is the honest value. Every such relationship is then LISTED, in the page and in the report,
  so an unassessed relationship cannot be mistaken for a weak one.

* **The essentiality evidence table has no confidence column.** Handbook §4B
  makes one call for the entire AOP (Annex 1 fn 5), so a per-key-event column
  would be a second verdict the Handbook does not define. The single call is
  printed once, above the table.

* **Every biological level is printed with its origin.** A level read from
  AOP-Wiki, one a model inferred and one a user placed are three different
  claims, and the annotation travels with the value into the page and the report.
"""

from __future__ import annotations

import logging
from typing import Any

from backend.sources.aopwiki import links as _source_links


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

NOT_SPECIFIED = "Not Specified"

_TOC = [
    (1, "aop_title", "Title and Short Name"),
    (1, "aop_graphic", "Graphical Representation"),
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
    """One relationship's rating, or "Not Specified" when it is unassessed."""
    if not link.is_assessed():
        return NOT_SPECIFIED
    return link.ratings.get(key) or NOT_SPECIFIED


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
    badge = tr.rating.value if tr.rating else None
    return _section(title, _topic_inner(tr), level=level, hid=hid, badge=badge,
                    source=[record, _ponder_ref(record)])


def _topic_inner(tr) -> str:
    """One topic's narrative, uncertainties and notes, as escaped HTML."""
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
    return inner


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


def _aop_references(record, children: dict | None):
    """``(partition, entries)``: the papers the AOP rests on, as APA entries with links.

    The AOP's used papers are the union of the children's used papers and the ones
    its own essentiality evidence cites; year letters are computed over the union
    of their metadata, so a letter agrees with the one on each child page.
    """
    from backend.assessment.reference_lists import listed_references, unique_metas
    from backend.assessment.reference_use import partition_references
    from backend.retrieval.links import paper_url

    kids = list((children or {}).values())
    metas = unique_metas(getattr(record, "articles_metadata", None),
                         *[c.articles_metadata for c in kids])
    by_pmcid = {m["pmcid"]: m for m in metas}
    partition = partition_references("aop", record, kids)
    entries = []
    for ref in listed_references(partition, metas):
        m = by_pmcid.get(ref.pmcid) or {}
        entries.append((ref, paper_url(pmcid=ref.pmcid, pmid=m.get("pmid"), doi=m.get("doi")) or ""))
    return partition, entries


def _references_inner(record, children: dict | None) -> str:
    from backend.assessment.reference_lists import unused_html

    partition, entries = _aop_references(record, children)
    items = "".join(
        f"<li>{ref.html}" + (f' <a href="{esc(url)}" target="_blank" rel="noopener">[link]</a>' if url else "")
        + "</li>" for ref, url in entries)
    return (f"<ol>{items}</ol>" if items else "") + unused_html(partition)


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


def _summary_parts(record) -> list[tuple[str, str, str, object]]:
    """The Summary's subtopics in AOP-Wiki order: ``(id, title, inner HTML, source)``."""
    return [
        ("aop_events", "Events", _events_table(record), record),
        ("aop_network", "Network", _NOT_COMPLETED, None),
        ("aop_stressors", "Prototypical Stressors",
         _or_not_completed(_stressors_inner(record)), [record, _ponder_ref(record)]),
        ("aop_applicability", "Life Stage, Taxonomic and Sex Applicability",
         _applicability_inner(record), record),
    ]


def build_aop_page_sections(record, children: dict | None = None) -> list[dict]:
    """The AOP page's own sections, as escaped HTML fragments.

    Summary of the AOP with its subtopics, Considerations for Potential
    Applications (only when written) and References. The abstract, development
    strategy and graphical representation live on the overview and are not here.
    Every ``html`` value is built from escaped text, so a client can render it
    as markup. ``children`` is any mapping of the stored child assessments.
    """
    def frag(source, inner: str) -> str:
        return _source_label_html(source) + inner

    sections: list[dict] = [{
        "id": "aop_summary", "title": "Summary of the AOP", "html": "",
        "subsections": [
            {"id": hid, "title": title, "html": frag(source, inner)}
            for hid, title, inner, source in _summary_parts(record)],
    }]
    applications = _topic(record, "potential_applications")
    if applications is not None and (applications.narrative or "").strip():
        sections.append({
            "id": "aop_applications", "title": "Considerations for Potential Applications",
            "html": frag([record, _ponder_ref(record)], _topic_inner(applications)),
            "subsections": []})
    sections.append({
        "id": "aop_references", "title": "References",
        "html": _or_not_completed(_references_inner(record, children)), "subsections": []})
    return sections


def _article_html(record, children: dict | None = None) -> str:
    from backend.synthesis.pdf import print_footer_html

    overall_inner = (
        _topic_section(record, "aop_domain_of_applicability",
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
    summary_inner = "".join(
        _section(title, inner, level=4, hid=hid, source=source)
        for hid, title, inner, source in _summary_parts(record))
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
        + _section("References", _or_not_completed(_references_inner(record, children)),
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
    ]
    out += ["## Abstract", "", record.abstract or "*Not completed.*", "",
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
    out += topic_md("aop_domain_of_applicability")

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
    from backend.assessment.reference_lists import unused_md

    partition, entries = _aop_references(record, children)
    out += [f"{i}. {ref.md}" + (f" [link]({url})" if url else "")
            for i, (ref, url) in enumerate(entries, 1)] or ["*Not completed.*"]
    out += unused_md(partition)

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

    from backend.benchmark.eligibility import benchmark_eligibility_report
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
    eligibility = benchmark_eligibility_report(record)
    out += ["", (f"Benchmark eligibility: {eligibility['n_eligible']} of "
                 f"{len(record.ker_links)} relationship(s) could be compared "
                 f"against an AOP-Wiki reference rating.")]
    out += ["", f"*{INDEPENDENCE_STATEMENT}*", ""]
    return "\n".join(out) + "\n"
