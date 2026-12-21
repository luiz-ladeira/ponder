"""
AOP-Wiki KER *page* export.

Reproduces a real AOP-Wiki Key Event Relationship page (e.g.
https://aopwiki.org/relationships/31) populated with a Ponder assessment: the
full page frame — dark navbar with the AOP-Wiki logo, the sticky left
Table-of-Contents sidebar, and the article column — rendered with AOP-Wiki's OWN
stylesheets (bootstrap + their application.css, vendored under aopwiki_assets/)
and their exact markup/ids (section ids rel_title, rel_overview, aops_referencing,
taxon_terms, …, references; section > .section-h2 > .section-title > h2 +
.section-content; h1.title; table.table.table-bordered.thead-light). Presentation
only — reads record.topic_results, computes nothing.

Output: ``build_aopwiki_page_html(record)``, one standalone HTML (CSS and logo
inlined). The page follows the AOP-Wiki section order. Everything that is
Ponder's own (the WoE evaluation, run configuration, provenance, how the page
was produced, expert actions and methodology) sits in a trailing "About this
Ponder draft" section. The same HTML feeds the PDF.
"""

from __future__ import annotations

from backend.sources.aopwiki import links as _source_links

import base64
import html as _html
import re as _re
from pathlib import Path
from typing import Any

from backend.assessment.ker_page_order import event_url, aop_url
from backend.synthesis.ke_block import ke_block_data, ke_block_html
from backend.synthesis.policy_text import INDEPENDENCE_STATEMENT
from backend.synthesis.source_labels import block_label_html, label_html

_ASSETS = Path(__file__).parent / "aopwiki_assets"

_BADGE_CLASS = {
    "High": "badge-success", "Moderate": "badge-warning",
    "Low": "badge-danger", "Not Specified": "badge-secondary",
}

# Standard KER-page Table of Contents (identical on every AOP-Wiki KER page).
_TOC = [
    (1, "rel_title", "KE Relationship Title"),
    (1, "rel_key_events", "Key events of this relationship"),
    (1, "rel_overview", "KE Relationship Overview"),
    (2, "aops_referencing", "AOPs Referencing Relationship"),
    (2, "taxon_terms", "Taxonomic Applicability"),
    (2, "sex_terms", "Sex Applicability"),
    (2, "life_stages", "Life Stage Applicability"),
    (1, "how_does_rel_work", "Key Event Relationship Description"),
    (1, "evidence_collection_strategy", "Evidence Collection Strategy"),
    (1, "evidence", "Evidence Supporting this KER"),
    (2, "bio_plausibility", "Biological Plausibility"),
    (2, "link_support", "Empirical Evidence"),
    (2, "uncertainties", "Uncertainties and Inconsistencies"),
    (1, "modulating_factors", "Known modulating factors"),
    (1, "understand_link", "Quantitative Understanding of the Linkage"),
    (2, "response_relationship", "Response-response relationship"),
    (2, "time_scale", "Time-scale"),
    (2, "known_loops", "Known Feedforward/Feedback loops influencing this KER"),
    (1, "tax_evidence", "Domain of Applicability"),
    (1, "references", "References"),
    (1, "about_ponder", "About this Ponder draft"),
    (2, "woe_eval", "Ponder WoE evaluation"),
]

# The source's own navigation, reproduced on the styled export page. Owned by
# the source (NA-19): this module renders it, it does not decide it.
_NAV_LINKS = list(_source_links.NAV_LINKS)

# Overrides layered on AOP-Wiki's CSS: always show the TOC sidebar (no JS toggler),
# keep long tokens from overflowing, style the Ponder draft note, print page box.
_EXTRA_CSS = """
.page-nav{display:block !important}
.doc-nav{display:none !important}
td,th,h1,h2,h3,h4,h5,h6,p,li{overflow-wrap:break-word}
a,code,.ponder-source-label,.ponder-provenance td{overflow-wrap:anywhere}
.table-responsive{max-width:100%}
figure svg{max-width:100%;height:auto}
.ponder-note{min-height:3rem;margin-bottom:1.25rem;padding:.6rem .75rem;background-color:#fffbe6;
  border:1px solid #e6d9a8;border-radius:.25rem;font-size:.875rem;color:#6b5900}
/* Rating pills: the shared green, yellow, red and grey palette, no outline. */
.badge{font-size:85%;font-weight:600;border:0;border-radius:999px;padding:.2em .6em}
.badge-success{background-color:#dcefd0;color:#27501a}
.badge-warning{background-color:#fbe9a6;color:#654200}
.badge-danger{background-color:#f6cfc6;color:#7f2a18}
.badge-secondary{background-color:#d9dbde;color:#3f464c}
/* Where this block came from. Per block, never once per page (NA-21). */
.ponder-source-label{font-size:.78125rem;color:#5a5a5a;background-color:#f7f7f9;
  border-left:3px solid #c9c9d1;padding:.25rem .5rem;margin:.35rem 0 .6rem}
.ponder-independence{font-size:.8125rem;color:#6b5900;margin-top:.5rem}
/* Provenance, not content — compact, and it must not compete with the
   assessment it describes. */
.ponder-runconfig{margin:.5rem 0 0;font-size:.8125rem;background-color:#fff}
.ponder-runconfig th{width:11rem;font-weight:600}
/* VZ-02: all four ratings in one place. The fourth is Ponder's own indicator
   and is ruled off from the three Handbook calls above it, because a reader who
   takes the roll-up for a Handbook verdict has misread the assessment. */
.ponder-ratings{margin:.5rem 0 1.25rem}
.ponder-ratings h6{margin-bottom:.35rem}
.ponder-rollup-row th,.ponder-rollup-row td{border-top:2px solid #c9c9d1;
  background-color:#f7f7f9}
/* A group the literature supports but AOP-Wiki never declared: it extends the
   relationship, so it is marked rather than printed as if authored. */
.oos-flag{font-size:78%;font-weight:600;color:#8a5a00;background-color:#fff3cd;
  border:1px solid #e6d9a8;border-radius:.2rem;padding:0 .3rem;white-space:nowrap}
/* What the applicability call rests on, under the three conservation answers. */
.row-basis{font-size:85%;color:#555;margin-top:.15rem}
"""


def esc(s: Any) -> str:
    return _html.escape("" if s is None else str(s))


def _badge(rating: str | None) -> str:
    if not rating:
        return ""
    cls = _BADGE_CLASS.get(rating, "badge-secondary")
    return f' <span class="badge {cls}">{esc(rating)}</span>'


_INLINE_TAG = _re.compile(r"</?(?:i|b|em|strong|sub|sup|u|span|p)\b[^>]*>", _re.I)
_BULLET = _re.compile(r"^\s*[-\u00b7\u2022]\s+(.*)$")


def clean_text(s: Any) -> str:
    """Source text with entities decoded and stray inline tags dropped.

    Titles from the literature arrive as ``&lt;i&gt;Mus&lt;/i&gt;``; escaping that
    again would print the markup literally.
    """
    return _INLINE_TAG.sub("", _html.unescape("" if s is None else str(s)))


def _linked(text: str) -> str:
    return _re.sub(r"(https?://[^\s<]+)",
                   r'<a href="\1" target="_blank" rel="noopener">\1</a>', esc(text))


def _paras(text: str) -> str:
    """Paragraphs; lines that start with "- " or a middle dot become a real list."""
    if not text:
        return ""
    out = []
    for block in _re.split(r"\n{2,}", clean_text(text).strip()):
        prose: list[str] = []
        items: list[str] = []

        def flush():
            if prose:
                out.append("<p>" + "<br>".join(_linked(x) for x in prose) + "</p>")
                prose.clear()
            if items:
                out.append("<ul>" + "".join(f"<li>{_linked(x)}</li>" for x in items) + "</ul>")
                items.clear()

        for line in block.split("\n"):
            m = _BULLET.match(line)
            if m:
                if prose:
                    flush()
                items.append(m.group(1))
            else:
                if items:
                    flush()
                prose.append(line)
        flush()
    return "\n".join(out)


def _event_link(title: str, url: str) -> str:
    if url:
        return '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(title) + '</a>'
    return esc(title)


def _refs_cell(refs) -> str:
    from backend.retrieval.links import paper_url
    parts = []
    for r in refs or []:
        if not isinstance(r, dict):
            continue
        label = esc(r.get("label") or r.get("pmcid") or "ref")
        url = r.get("url") or paper_url(pmcid=r.get("pmcid"), pmid=r.get("pmid"), doi=r.get("doi"))
        parts.append(f'<a href="{esc(url)}" target="_blank" rel="noopener">{label}</a>' if url else label)
    return "; ".join(parts) or "—"


def _ponder_ratings_html(record) -> str:
    """All four ratings, together, with the roll-up marked as Ponder's own.

    VZ-02. Until this block existed the styled KER page printed the three
    Handbook calls as section badges and printed the KER confidence summary
    nowhere at all — so the one number the UI shows most prominently appeared in
    the Markdown report and in the XML but not on the page a reviewer prints.
    Worse, it appeared on the page's own *sections* (a badge beside "Biological
    Plausibility") with nothing anywhere saying how the three relate, which is
    the reading error the Handbook/non-Handbook distinction exists to prevent.

    So the four values are shown in one table, and the fourth is headed
    "OUTSIDE the Handbook" in those words. The wording of the caveat is lifted
    verbatim from ``report.py``'s roll-up block rather than reworded, because
    three surfaces stating the same policy in three different ways is how a
    policy sentence drifts.

    This block is Ponder's, not AOP-Wiki's. It therefore sits with the other
    Ponder blocks above the reproduced page rather than inside the page's own
    section order, which ``_TOC`` reproduces exactly and which has no element
    for a rating table.
    """
    tbh = getattr(record, "tailored_bh", None)
    if tbh is None:
        return ""
    tr = record.topic_results or {}

    def _rating(key, axis):
        # topic_results is the per-axis pass and is authoritative when present;
        # tailored_bh is the older single-shot shape and the fallback. They can
        # disagree on a record assessed before the axis passes existed, so the
        # newer source wins and the older one is never silently preferred.
        t = tr.get(key)
        if t is not None and getattr(t, "rating", None):
            return t.rating.value
        if axis is not None and getattr(axis, "rating", None):
            return axis.rating.value
        return "not assessed"

    qu_axis = tbh.quantitative_understanding or tbh.essentiality
    rows = [
        ("Biological plausibility (§3G-i)",
         _rating("biological_plausibility", tbh.biological_plausibility), False),
        ("Empirical support (§3G-ii)",
         _rating("empirical_support", tbh.empirical_support), False),
        ("Quantitative understanding (§3I)"
         if tbh.quantitative_understanding or not tbh.essentiality
         else "Essentiality (legacy shape)",
         _rating("quantitative_understanding", qu_axis), False),
        ("KER confidence summary — Ponder, OUTSIDE the Handbook",
         (tbh.overall_ker_woe.value if getattr(tbh, "overall_ker_woe", None)
          else "not assessed"), True),
    ]
    def _cell(value: str) -> str:
        """The badge carries the word, so the word is not also printed beside it.

        "not assessed" is printed as plain text rather than as a badge. A grey
        badge sits in the same row, at the same size, as High/Moderate/Low and
        therefore reads as a fourth rating; the whole point of the phrase is
        that no rating was made.
        """
        if value == "not assessed":
            return f'<em>{esc(value)}</em>'
        return _badge(value).strip() or esc(value)

    body = "".join(
        f'<tr{" class=\"ponder-rollup-row\"" if rollup else ""}>'
        f'<th scope="row">{esc(label)}</th><td>{_cell(value)}</td></tr>'
        for label, value, rollup in rows)
    stale = ("<p class=\"text-muted\"><small>⚠ Ratings may not reflect recent "
             "evidence changes — re-assess.</small></p>"
             if getattr(record, "ratings_stale", False) else "")
    rationale = esc(getattr(tbh, "rollup_rationale", "") or "")
    return (
        '<div class="ponder-ratings"><h6>Weight of evidence, all four values</h6>'
        '<div class="table-responsive">'
        '<table class="table table-bordered ponder-runconfig"><tbody>'
        f"{body}</tbody></table></div>"
        "<p><small><em>The KER confidence summary is a Ponder convenience "
        "integrating biological plausibility and empirical support (BP×empirical "
        "matrix) — <strong>not</strong> a Handbook element. The Handbook reports "
        "the three axis calls above separately; those are the headline result."
        "</em></small></p>"
        + (f"<p><small><strong>Roll-up rationale.</strong> {rationale}</small></p>"
           if rationale else "")
        + stale
        + "<p><small>&ldquo;not assessed&rdquo; here means exactly that: the axis "
          "was never rated. It does not mean rated and found weak. The AOP-Wiki "
          "XML carries &ldquo;Not Specified&rdquo; in the same case, because the "
          "schema requires a value on every relationship.</small></p>"
        "</div>")


def _table(headers: list[str], rows_html: str) -> str:
    th = "".join(f"<th>{esc(h)}</th>" for h in headers)
    return ('<div class="table-responsive"><table class="table table-bordered table-fullwidth">'
            f'<thead class="thead-light"><tr>{th}</tr></thead><tbody>{rows_html}</tbody></table></div>')


def _uncert(t) -> str:
    u = (getattr(t, "uncertainties", "") or "").strip()
    return f'<p><strong>Uncertainties:</strong> {esc(u)}</p>' if u else ""


def _ponder_ref(record, key: str | None = None):
    """The Ponder-side provenance of drafted text on this page.

    Every prose section here is Ponder's reading of the literature about a
    relationship AOP-Wiki defines. The section therefore carries two labels:
    one for the structure it is about, one for the text in front of the reader.
    """
    from backend.sources.source_ref import PonderStatus, SourceKind, SourceRef
    from backend.version import APP_VERSION

    topic = (record.topic_results or {}).get(key) if key else None
    status = getattr(topic, "ponder_status", None) if topic is not None else None
    return SourceRef(source=SourceKind.PONDER_AUTHORED, platform_version=APP_VERSION,
                     ponder_status=status or PonderStatus(
                         drafted_by="llm",
                         draft_hash=PonderStatus.hash_of(
                             getattr(topic, "narrative", "") if topic else "")))


def _snapshot_label(version: str) -> str:
    try:
        from backend.api.settings_mgr import snapshot_release_label
        return snapshot_release_label(version)
    except Exception:  # noqa: BLE001
        return version or "unknown"


def _source_label_html(source) -> str:
    """The label for one section. A list means the block mixes sources."""
    if source is None:
        return ""
    if isinstance(source, (list, tuple)):
        return block_label_html(source[0], fields=source[1]) if (
            len(source) == 2 and isinstance(source[1], (list, tuple))) else block_label_html(source)
    return label_html(source)


def _section(title: str, inner: str, *, level: int = 2, hid: str | None = None,
             badge: str | None = None, source=None) -> str:
    """One AOP-Wiki page section, with the label for what is inside it.

    The label sits INSIDE ``.section-content``, so a reader who copies a
    section out of the page copies its provenance with it (NA-21).
    """
    aid = f' id="{hid}"' if hid else ""
    return (
        f'<section{aid}><div class="section-h{level}"><div class="section-title">'
        f'<h{level}>{esc(title)}{_badge(badge)}</h{level}></div></div>'
        f'<div class="section-content">{_source_label_html(source)}{inner}</div></section>'
    )


def _prose(record, key) -> str:
    t = (record.topic_results or {}).get(key)
    if t is None:
        return ""
    body = _paras(t.narrative)
    if key == "evidence_strategy":
        from backend.synthesis.evidence_strategy import added_lines, narrative as strategy_narrative
        body = _paras(strategy_narrative(record)) + body
        if added_lines(record):
            body += ("<p><strong>Added by reviewers</strong></p><ul>"
                     + "".join(f"<li>{esc(x)}</li>" for x in added_lines(record)) + "</ul>")
    if getattr(t, "methods", "") and key == "evidence_strategy":
        body += f'<p class="text-muted"><small><strong>Methods:</strong> {esc(t.methods)}</small></p>'
    body += _uncert(t)
    return body


def _overview_inner(record) -> str:
    tr = record.topic_results or {}
    parts = []

    aops = tr.get("aops_referencing")
    sub = ""
    if aops is not None and not aops.no_evidence and aops.table_rows:
        rows = "".join(
            f'<tr><td><a href="{esc(r.get("url") or aop_url(r.get("aop_id","")))}" target="_blank" '
            f'rel="noopener">{esc(r.get("title") or ("AOP " + str(r.get("aop_id",""))))}</a></td>'
            f'<td>{esc(r.get("adjacency","—") or "—")}</td>'
            f'<td>{esc(r.get("wiki_license") or r.get("author_status","—") or "—")}</td>'
            f'<td>{esc(r.get("oecd_status","—") or "—")}</td></tr>'
            for r in aops.table_rows
        )
        # "Licence", not "Author Status": the value is the XML <wiki-license>.
        # The real page's Author Status ("Open for citation & comment") is absent
        # from both the snapshot export and the live JSON feed.
        sub = _table(["AOP Name", "Adjacency", "Licence", "OECD status of the AOP-Wiki version"], rows)
    if aops is not None and getattr(aops, "methods", ""):
        sub += f'<p class="text-muted"><small><strong>Methods:</strong> {esc(aops.methods)}</small></p>'
    parts.append(_section("AOPs Referencing Relationship", sub, level=4, hid="aops_referencing",
                          source=record.ker_structure))

    appl = [("taxon_terms", "Taxonomic Applicability", "taxonomic_applicability"),
            ("sex_terms", "Sex Applicability", "sex_applicability"),
            ("life_stages", "Life Stage Applicability", "life_stage_applicability")]
    def _term_td(r: dict) -> str:
        """The group, marked when it lies outside the authors' declared terms.

        A group the literature supports but the AOP-Wiki authors never declared
        EXTENDS the relationship. Printing it in the same table without a mark
        would present an extension as if it had been authored.
        """
        term = esc(str(r.get("term", "") or ""))
        if r.get("out_of_declared_scope") is True:
            return (term + ' <span class="oos-flag" title="Supported by the '
                    'literature but outside the applicability terms declared in '
                    'AOP-Wiki \u2014 this group extends the relationship.">'
                    'beyond declared scope</span>')
        return term

    def _conservation_td(r: dict) -> str:
        """Structure, function and regulation as three separate answers (\u00a73D).

        Regulation is the one most often assumed from the other two, so an unknown
        is shown rather than left blank: a blank reads as not applicable, and this
        column's whole purpose is to show which of the three was never addressed.
        """
        bits = []
        for field in ("structure", "function", "regulation"):
            value = str(r.get(field, "") or "").strip() or "unknown"
            bits.append(f"{field[0].upper()}: {esc(value)}")
        basis = str(r.get("basis", "") or "").strip()
        cell = " · ".join(bits)
        if basis:
            cell += f'<div class="row-basis">{esc(basis)}</div>'
        return cell

    for hid, label, key in appl:
        t = tr.get(key)
        inner = ""
        badge = t.rating.value if (t and t.rating) else None
        if t is not None and not t.no_evidence and t.table_rows:
            if key == "taxonomic_applicability":
                def _ncbi_td(r):
                    tid = str(r.get("ncbi_id") or "").strip()
                    url = r.get("ncbi_url")
                    if tid and url:
                        return f'<a href="{esc(url)}" target="_blank" rel="noreferrer">{esc(tid)}</a>'
                    return esc(tid or "—")
                rows = "".join(
                    f'<tr><td>{_term_td(r)}</td><td>{_ncbi_td(r)}</td>'
                    f'<td>{_badge(r.get("evidence","Not Specified")).strip()}</td>'
                    f'<td>{_conservation_td(r)}</td>'
                    f'<td>{_refs_cell(r.get("references"))}</td></tr>' for r in t.table_rows)
                inner = _table(["Term", "NCBI Taxonomy ID", "Evidence",
                                "Structure / function / regulation", "References"], rows)
            else:
                rows = "".join(
                    f'<tr><td>{_term_td(r)}</td>'
                    f'<td>{_badge(r.get("evidence","Not Specified")).strip()}</td>'
                    f'<td>{_conservation_td(r)}</td>'
                    f'<td>{_refs_cell(r.get("references"))}</td></tr>' for r in t.table_rows)
                inner = _table(["Term", "Evidence",
                                "Structure / function / regulation", "References"], rows)
        if t is not None and (t.narrative or "").strip():
            inner = _paras(t.narrative) + inner
        parts.append(_section(label, inner, level=4, hid=hid, badge=badge))
    return "".join(parts)


def _empirical_inner(record) -> str:
    t = (record.topic_results or {}).get("empirical_support")
    if t is None:
        return ""
    body = _paras(t.narrative)
    extra = t.extra or {}
    # Concordance rows are keyed on species + sex + life stage now; stored
    # records carrying the older species-only rows still render.
    by_species = extra.get("by_group") or extra.get("by_species")
    if by_species:
        from backend.assessment.domain_scope import group_label
        rows = "".join(
            f'<tr><td>{esc(group_label(s))}</td><td>{esc(s.get("dose",""))}</td>'
            f'<td>{esc(s.get("temporal",""))}</td><td>{esc(s.get("incidence",""))}</td>'
            f'<td>{esc(s.get("note",""))}</td></tr>' for s in by_species)
        body += _table(["Group (species, sex, life stage)", "Dose concordance",
                        "Temporal concordance", "Incidence concordance", "Note"], rows)
    body += _uncert(t)
    return body


def _modulating_inner(record) -> str:
    t = (record.topic_results or {}).get("modulating_factors")
    if t is None or t.no_evidence or not t.table_rows:
        return ""
    rows = "".join(
        f'<tr><td>{esc(r.get("factor",""))}</td><td>{esc(r.get("details",""))}</td>'
        f'<td>{esc(r.get("effect_on_ker",""))}</td><td>{_refs_cell(r.get("references"))}</td></tr>'
        for r in t.table_rows)
    return _table(["Factor", "Details", "Effect on KER", "References"], rows)


def _references_inner(record) -> str:
    from backend.export.source_licence import for_source_paper
    from backend.retrieval.links import paper_url
    meta_by_pmcid = {m["pmcid"]: m for m in (record.articles_metadata or [])}
    ordered = list(dict.fromkeys(s.span.pmcid for s in record.statements if s.span))
    if not ordered:
        return ""
    items = []
    for pmcid in ordered:
        m = meta_by_pmcid.get(pmcid)
        url = paper_url(pmcid=pmcid, pmid=(m or {}).get("pmid"), doi=(m or {}).get("doi"))
        link = f' <a href="{esc(url)}" target="_blank" rel="noopener">[link]</a>' if url else ""
        # One renderer for every reference, so a list can never contain a bare
        # accession: an id names a database row, not a paper, and a reader
        # cannot tell from it whose work is being cited.
        from backend.assessment.citations import reference_entry
        entry, complete = reference_entry(m, pmcid)
        entry = clean_text(entry)
        if m and m.get("apa7"):
            txt = _re.sub(r'(https://doi\.org/[^\s]+)',
                          r'<a href="\1" target="_blank" rel="noopener">\1</a>',
                          esc(entry))
        else:
            txt = esc(entry)
        if not complete:
            txt = f'<span style="color:#92400e">{txt}</span>' 
        lic = esc(f" [{for_source_paper(pmcid, record.articles_metadata).label}]")
        items.append(f"<li>{txt}{link}{lic}</li>")
    return f'<ol>{"".join(items)}</ol>'


def _toc_html() -> str:
    lis = "".join(
        f'<li class="lvl{lvl}{" active" if hid == "rel_title" else ""}">'
        f'<a href="#{hid}">{esc(label)}</a></li>'
        for lvl, hid, label in _TOC
    )
    return ('<nav class="page-nav"><div class="page-nav-title">Table of Contents</div>'
            f'<ul class="toc-headings">{lis}</ul></nav>')


def _navbar(logo_src: str) -> str:
    links = "".join(f'<li class="nav-item"><a class="nav-link" href="{esc(u)}" '
                    f'target="_blank" rel="noopener">{esc(t)}</a></li>' for u, t in _NAV_LINKS)
    return (
        '<nav class="navbar fixed-top navbar-expand-md navbar-dark bg-dark">'
        '<div class="container-fluid">'
        f'<a class="navbar-brand" href="{_source_links.BASE}/"><img class="aop-wiki-logo" src="{logo_src}"></a>'
        '<div class="collapse navbar-collapse show">'
        f'<ul class="navbar-nav mr-auto">{links}</ul></div></div></nav>'
    )


def _run_configuration_html(record) -> str:
    """The run configuration, as a footer block beside the snapshot line (R-08).

    Returns "" when the record carries no fingerprint, so a page exported from a
    record written before the capture renders exactly as before.
    """
    fp = getattr(record, "run_fingerprint", None)
    if fp is None:
        return ""
    models = dict(getattr(fp, "models", None) or {})
    commit = fp.git_commit or "not recorded"
    if fp.git_commit and fp.git_dirty:
        commit += " (dirty)"
    elif fp.git_commit and fp.git_dirty is False:
        commit += " (clean)"
    caps = dict(getattr(fp, "caps", None) or {})
    flags = dict(getattr(fp, "feature_flags", None) or {})
    rows = [
        ("App version", fp.code_version or "not recorded"),
        ("Commit", commit),
        ("LLM provider", fp.llm_provider or "not recorded"),
        ("Extraction model", models.get("extraction") or "not recorded"),
        ("Verdict model", models.get("verdict") or "not recorded"),
        ("Preset", fp.preset or "none (individually set caps)"),
        ("Caps", ", ".join(f"{k}={v}" for k, v in sorted(caps.items())) or "not recorded"),
        ("Feature flags",
         ", ".join(f"{k}={'on' if v else 'off'}" for k, v in sorted(flags.items()))
         or "not recorded"),
    ]
    cells = "".join(
        f"<tr><th scope=\"row\">{esc(label)}</th><td>{esc(value)}</td></tr>"
        for label, value in rows
    )
    return (
        '<div class="ponder-note"><strong>Run configuration.</strong> '
        'What produced this draft, as recorded at run start. A rating is not '
        'reproducible across a change in any of these values.'
        '<table class="table table-bordered thead-light ponder-runconfig">'
        f'<tbody>{cells}</tbody></table></div>'
    )




# ── weight of evidence: summary in the page, full evaluation in the appendix ──

#: (anchor in the appendix, label, topic key). The page shows each axis as its
#: rating, a short summary and a link to the anchor.
_WOE_AXES = (
    ("woe_bio_plausibility", "Biological Plausibility", "biological_plausibility"),
    ("woe_empirical", "Empirical Evidence", "empirical_support"),
    ("woe_quantitative", "Quantitative Understanding", "quantitative_understanding"),
)
_WOE_ANCHOR = {key: hid for hid, _label, key in _WOE_AXES}


def _axis(record, key: str) -> tuple[str | None, str, str]:
    """(rating, narrative, uncertainties) of one axis.

    ``topic_results`` is authoritative when present. ``tailored_bh`` is the older
    single-shot shape and the fallback for a record assessed before the axis
    passes existed.
    """
    t = (record.topic_results or {}).get(key)
    if t is not None:
        return (t.rating.value if t.rating else None), t.narrative or "", t.uncertainties or ""
    tbh = getattr(record, "tailored_bh", None)
    if tbh is None:
        return None, "", ""
    cr = {"biological_plausibility": tbh.biological_plausibility,
          "empirical_support": tbh.empirical_support,
          "quantitative_understanding": tbh.quantitative_understanding or tbh.essentiality}[key]
    if cr is None:
        return None, "", ""
    return cr.rating.value, cr.narrative or "", cr.uncertainties or ""


def _woe_summary(record, key: str) -> str:
    """A short summary and a link to the appendix, never the full narrative."""
    from backend.synthesis.report import short_summary

    rating, narrative, _unc = _axis(record, key)
    summary = short_summary(narrative)
    if not summary and rating is None:
        return ""
    return ((_paras(summary) or '<p class="text-muted">Not completed.</p>')
            + f'<p><a href="#{_WOE_ANCHOR[key]}">Full evaluation in the Ponder WoE '
              'evaluation</a></p>')


def _overall_woe_line(record) -> str:
    tbh = getattr(record, "tailored_bh", None)
    if tbh is None:
        return ""
    return ("<p><strong>KER confidence summary (Ponder, outside the Handbook):</strong>"
            f"{_badge(tbh.overall_ker_woe.value)} "
            '<a href="#woe_overall">Full evaluation in the Ponder WoE evaluation</a></p>')


def _woe_full(record, key: str) -> str:
    t = (record.topic_results or {}).get(key)
    if t is None:
        _rating, narrative, unc = _axis(record, key)
        return _paras(narrative) + (
            f"<p><strong>Uncertainties:</strong> {esc(unc)}</p>" if unc else "")
    body = _empirical_inner(record) if key == "empirical_support" else _paras(t.narrative) + _uncert(t)
    if getattr(t, "methods", ""):
        body += f'<p class="text-muted"><small><strong>Methods:</strong> {esc(t.methods)}</small></p>'
    return body


def _woe_appendix_html(record) -> str:
    """The Ponder WoE evaluation: the four values, then each axis in full."""
    out = [_section("All four values", _ponder_ratings_html(record), level=4,
                    hid="woe_overall")] if getattr(record, "tailored_bh", None) else []
    for hid, label, key in _WOE_AXES:
        rating, narrative, _unc = _axis(record, key)
        if rating is None and not narrative:
            continue
        out.append(_section(label, _woe_full(record, key), level=4, hid=hid, badge=rating,
                            source=_ponder_ref(record, key)))
    return "".join(out)


# ── the trailing "About this Ponder draft" section ────────────────────────────

def _inline_md(text: str) -> str:
    """Escape, then turn ``**bold**`` into <strong>. For the shared prose paragraphs."""
    return _re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(text))


def _completeness_html(record) -> str:
    try:
        from backend.assessment.failure_ledger import completeness_sentence, failure_counts
    except Exception:   # noqa: BLE001 — the page must render without the ledger
        return ""
    comp = getattr(record, "completeness", None)
    unread = list(getattr(record, "unread_papers", None) or [])
    if comp is None and not unread:
        return ""
    out = []
    if comp is not None:
        out.append(f"<p>{esc(completeness_sentence(record))}</p>")
        if comp.partial:
            out.append(
                '<p class="ponder-note"><strong>This assessment is PARTIAL.</strong> More '
                f"than {comp.threshold_fraction:.0%} of the papers it queued were not read, "
                "so it is reported with its unread papers listed. The ratings were derived "
                "from the statements that were grounded; they are not a judgement about "
                "the papers listed as unread.</p>")
    counts = failure_counts(record)
    if counts:
        out.append("<p>Recorded failures by cause:</p><ul>" + "".join(
            f"<li>{n} x {esc(k.replace('_', ' '))}</li>" for k, n in sorted(counts.items()))
            + "</ul>")
    if unread:
        rows = "".join(
            f'<tr><td><a href="{esc(u.url)}" target="_blank" rel="noopener">{esc(u.pmcid)}</a></td>'
            f"<td>{esc((u.title or '(title unavailable)')[:110])}</td>"
            f"<td>{esc((u.journal or '')[:40])}</td><td>{esc(u.year)}</td>"
            f"<td>{esc(u.kind.replace('_', ' '))}</td><td>{esc(u.attempts or '-')}</td></tr>"
            for u in unread)
        out.append(f"<h5>Papers not read ({len(unread)})</h5>"
                   "<p>Listed rather than counted so their relevance can be judged by hand. "
                   "A paper that was read and yielded no statement is not listed here.</p>"
                   + _table(["PMCID", "Title", "Journal", "Year", "Why", "Attempts"], rows))
    return "".join(out)


def _produced_html(record) -> str:
    """How the page was produced: the draft note, filters, study selection, prompts."""
    from backend.synthesis.report import (
        DISCLAIMER, PROMPTS_INTRO, _filters_applied_line, _retrieval_limits_line, prompts_for,
    )

    gen = record.created_at.strftime("%Y-%m-%d %H:%M UTC") if getattr(record, "created_at", None) else ""
    stale = ('<p class="ponder-note"><strong>Ratings may not reflect recent evidence changes.'
             "</strong> Re-assess before relying on this verdict.</p>"
             if getattr(record, "ratings_stale", False) else "")
    out = [
        '<div class="ponder-note"><strong>Ponder draft, for expert adjudication.</strong> '
        "Provisional Weight-of-Evidence draft assembled over an Open Access literature "
        "subset; the human author is the accountable rater. Ratings are qualitative "
        "(High / Moderate / Low) and follow OECD AOP Developers\u2019 Handbook descriptors. "
        f"AOP-Wiki snapshot: {esc(_snapshot_label(record.aop_wiki_snapshot_version))}. "
        f"Evaluation {esc(record.id)} (v{esc(record.version)}), generated {esc(gen)}."
        f'<div class="ponder-independence">{esc(INDEPENDENCE_STATEMENT)}</div></div>'
        + label_html(record.source_ref or record.ker_structure, field="This record"),
        f'<p class="ponder-note"><strong>Disclaimer.</strong> {esc(DISCLAIMER)}</p>',
        stale,
        _completeness_html(record),
    ]
    if record.prisma_counts:
        from backend.synthesis.prisma_figure import render_figure_html
        out.append(render_figure_html(record))
    out.append(f"<p>{esc(_filters_applied_line(record))}</p><p>{esc(_retrieval_limits_line(record))}</p>")
    prompts = prompts_for(record)
    if prompts:
        rows = "".join(
            f"<tr><td>{esc(p['phase'])}</td><td>{esc(p['title'])}</td><td>{esc(p['purpose'])}</td>"
            f"<td>{'editable' if p['editable'] else 'locked rubric'}</td></tr>" for p in prompts)
        out.append("<h5>Prompts used in this assessment</h5>" f"<p>{esc(PROMPTS_INTRO)}</p>"
                   + _table(["Phase", "Prompt", "What it asks for", "Rubric"], rows))
    return "".join(out)


def _expert_methodology_html(record) -> str:
    from backend.models import StatementStatus
    from backend.synthesis.report import methodology_paragraphs

    items = []
    for o in (o for o in record.rating_overrides if not o.released):
        ref = (f" Ref: {esc(o.apa7)}" if o.apa7 else f" DOI: {esc(o.doi)}" if o.doi
               else f" PMID: {esc(o.pmid)}" if o.pmid else "")
        items.append(f"<li><strong>Override</strong>: {esc(o.consideration_key)} rated "
                     f"{_badge(o.rating.value).strip()} by a reviewer ({o.timestamp:%Y-%m-%d}). "
                     f"Rationale: {esc(o.rationale)}.{ref}</li>")
    for s in (s for s in record.statements if s.status == StatementStatus.REJECTED):
        items.append(f"<li><strong>Rejected statement</strong>: {esc(s.claim[:240])} "
                     f"[{esc(s.span.pmcid if s.span else '?')}]</li>")
    actions = (_section("Expert actions", "<ul>" + "".join(items) + "</ul>", level=3,
                        hid="about_expert") if items else "")
    method = "".join(f"<p>{_inline_md(p)}</p>" for p in methodology_paragraphs(record))
    return actions + _section("Methodology", method, level=3, hid="about_methodology")


def _about_html(record) -> str:
    ponder = _ponder_ref(record)
    run_cfg = _run_configuration_html(record)
    from backend.synthesis.export_bundle import provenance_html
    inner = (
        _section("Ponder WoE evaluation", _woe_appendix_html(record), level=3,
                 hid="woe_eval", source=ponder)
        + (_section("Run configuration", run_cfg, level=3, hid="about_run_config")
           if run_cfg else "")
        + _section("Provenance", provenance_html(record), level=3, hid="about_provenance")
        + _section("How this page was produced", _produced_html(record), level=3,
                   hid="about_produced", source=ponder)
        + _expert_methodology_html(record)
    )
    return _section("About this Ponder draft", inner, hid="about_ponder")


# ── the page ──────────────────────────────────────────────────────────────────

def _article_html(record) -> str:
    up = record.upstream_ke.title
    dn = record.downstream_ke.title
    ker_id = record.ker_structure.aop_wiki_id or record.ker_id
    up_url = event_url(record.upstream_ke.aop_wiki_id, record.upstream_ke.id)
    dn_url = event_url(record.downstream_ke.aop_wiki_id, record.downstream_ke.id)
    tr = record.topic_results or {}

    def rb(key):
        return _axis(record, key)[0]

    evidence_inner = (
        _overall_woe_line(record)
        + _section("Biological Plausibility", _woe_summary(record, "biological_plausibility"),
                   level=5, hid="bio_plausibility", badge=rb("biological_plausibility"),
                   source=_ponder_ref(record, "biological_plausibility"))
        + _section("Empirical Evidence", _woe_summary(record, "empirical_support"),
                   level=5, hid="link_support", badge=rb("empirical_support"),
                   source=_ponder_ref(record, "empirical_support"))
        + _section("Uncertainties and Inconsistencies", _prose(record, "uncertainties_inconsistencies"),
                   level=5, hid="uncertainties",
                   source=_ponder_ref(record, "uncertainties_inconsistencies"))
    )
    qu_inner = (
        _woe_summary(record, "quantitative_understanding")
        + _section("Response-response Relationship", _prose(record, "response_response_relationship"), level=5, hid="response_relationship")
        + _section("Time-scale", _prose(record, "time_scale"), level=5, hid="time_scale")
        + _section("Known Feedforward/Feedback loops influencing this KER",
                   _prose(record, "feedback_loops"), level=5, hid="known_loops")
    )

    body = (
        f"<h6>Relationship: {esc(ker_id)}</h6>"
        + _section("Title", f'<h1 class="title">{esc(up)} leads to {esc(dn)}</h1>', hid="rel_title",
                   source=record.ker_structure)
        + _section("Upstream event", _event_link(up, up_url), level=5, hid="rel_upstream",
                   source=record.upstream_ke)
        + _section("Downstream event", _event_link(dn, dn_url), level=5, hid="rel_downstream",
                   source=record.downstream_ke)
        + _section("Key events of this relationship",
                   ke_block_html(ke_block_data(record, _snapshot_label(
                       record.aop_wiki_snapshot_version))),
                   hid="rel_key_events", source=[record.upstream_ke, record.downstream_ke])
        + _section("Key Event Relationship Overview", _overview_inner(record), hid="rel_overview",
                   source=record.ker_structure)
        + _section("Key Event Relationship Description", _prose(record, "ker_description"),
                   hid="how_does_rel_work",
                   source=[record.ker_structure, _ponder_ref(record, "ker_description")])
        + _section("Evidence Collection Strategy", _prose(record, "evidence_strategy"),
                   hid="evidence_collection_strategy", source=[record.ker_structure, _ponder_ref(record)])
        + _section("Evidence Supporting this KER", evidence_inner, hid="evidence",
                   source=[record.ker_structure, _ponder_ref(record)])
        + _section("Known modulating factors", _modulating_inner(record), hid="modulating_factors",
                   source=[record.ker_structure, _ponder_ref(record)])
        + _section("Quantitative Understanding of the Linkage", qu_inner, hid="understand_link",
                   badge=rb("quantitative_understanding"), source=[record.ker_structure, _ponder_ref(record)])
        + _section("Domain of Applicability", _prose(record, "domain_of_applicability"),
                   hid="tax_evidence", source=[record.ker_structure, _ponder_ref(record)])
        + _section("References", _references_inner(record), hid="references",
                   source=_ponder_ref(record))
        + _about_html(record)
        + _print_footer(record)
    )
    return f'<div class="doc-container"><article>{body}</article></div>'


def _print_footer(record) -> str:
    from backend.synthesis.pdf import print_footer_html

    return print_footer_html(record)


def _read_asset(name: str) -> str:
    return (_ASSETS / name).read_text(encoding="utf-8", errors="replace")


def _logo_data_uri() -> str:
    data = (_ASSETS / "logo.png").read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def page_css(record) -> str:
    """The stylesheet every exported page carries: AOP-Wiki's own, Ponder's
    additions, the shared print rules and the running footer."""
    from backend.synthesis.pdf import print_footer_css

    return "\n".join((_read_asset("bootstrap.min.css"), _read_asset("application.css"),
                      _EXTRA_CSS, _read_asset("print.css"), print_footer_css(record)))


def _doc(record, head: str, logo_src: str) -> str:
    up = esc(record.upstream_ke.title)
    dn = esc(record.downstream_ke.title)
    ker_id = esc(record.ker_structure.aop_wiki_id or record.ker_id)
    page = (
        f'{_navbar(logo_src)}'
        '<main><div class="wrapper"><div class="doc-wrapper">'
        f'{_toc_html()}{_article_html(record)}'
        '</div></div></main>'
    )
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>Relationship {ker_id}: {up} \u2192 {dn}</title>'
        f'{head}</head><body class="body-nav">{page}</body></html>'
    )


def build_aopwiki_page_html(record) -> str:
    return _doc(record, f"<style>{page_css(record)}</style>", _logo_data_uri())
