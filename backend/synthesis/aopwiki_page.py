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

Outputs:
  * build_aopwiki_page_html(record)   — one standalone HTML (CSS + logo inlined).
  * build_aopwiki_page_bundle(record) — {path: str|bytes} for a ZIP: AOP-Wiki.htm +
    AOP-Wiki_files/{bootstrap.min.css, application.css, logo.png}.
  * build_aopwiki_page_zip(record)    — the ZIP as bytes.
"""

from __future__ import annotations

from backend.sources.aopwiki import links as _source_links

import base64
import html as _html
import io
import re as _re
import zipfile
from pathlib import Path
from typing import Any

from backend.assessment.ker_page_order import event_url, aop_url
from backend.synthesis.ke_block import ke_block_data, ke_block_html
from backend.synthesis.policy_text import EXPORT_IS_A_PROPOSAL, INDEPENDENCE_STATEMENT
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
]

# The source's own navigation, reproduced on the styled export page. Owned by
# the source (NA-19): this module renders it, it does not decide it.
_NAV_LINKS = list(_source_links.NAV_LINKS)

# Overrides layered on AOP-Wiki's CSS: always show the TOC sidebar (no JS toggler),
# keep long tokens from overflowing, style the Ponder draft note, print page box.
_EXTRA_CSS = """
.page-nav{display:block !important}
.doc-nav{display:none !important}
td,th{overflow-wrap:anywhere;word-break:break-word}
.ponder-note{min-height:3rem;margin-bottom:1.25rem;padding:.6rem .75rem;background-color:#fffbe6;
  border:1px solid #e6d9a8;border-radius:.25rem;font-size:.875rem;color:#6b5900}
.badge{font-size:85%;font-weight:600}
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
@media print{
  @page{size:A4;margin:14mm}
  .navbar,.page-nav{display:none !important}
  .doc-wrapper{display:block}
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
  table,tr,.badge{break-inside:avoid}
}
"""


def esc(s: Any) -> str:
    return _html.escape("" if s is None else str(s))


def _badge(rating: str | None) -> str:
    if not rating:
        return ""
    cls = _BADGE_CLASS.get(rating, "badge-secondary")
    return f' <span class="badge {cls}">{esc(rating)}</span>'


def _paras(text: str) -> str:
    if not text:
        return ""
    out = []
    for block in _re.split(r"\n{2,}", str(text).strip()):
        block = esc(block).replace("\n", "<br>")
        block = _re.sub(r"(https?://[^\s<]+)",
                        r'<a href="\1" target="_blank" rel="noopener">\1</a>', block)
        out.append(f"<p>{block}</p>")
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


def _article_html(record) -> str:
    up = record.upstream_ke.title
    dn = record.downstream_ke.title
    ker_id = record.ker_structure.aop_wiki_id or record.ker_id
    up_url = event_url(record.upstream_ke.aop_wiki_id, record.upstream_ke.id)
    dn_url = event_url(record.downstream_ke.aop_wiki_id, record.downstream_ke.id)
    tr = record.topic_results or {}

    def rb(key):
        t = tr.get(key)
        return t.rating.value if (t and t.rating) else None

    gen = record.created_at.strftime("%Y-%m-%d %H:%M UTC") if getattr(record, "created_at", None) else ""
    note = (
        '<div class="ponder-note"><strong>Ponder draft — for expert adjudication.</strong> '
        'Provisional Weight-of-Evidence draft assembled over an Open-Access literature subset; '
        'the human author is the accountable rater. Ratings are qualitative (High / Moderate / Low) '
        'and follow OECD AOP Developers\u2019 Handbook descriptors. '
        f'AOP-Wiki snapshot: {esc(_snapshot_label(record.aop_wiki_snapshot_version))}. '
        f'Evaluation {esc(record.id)} (v{esc(record.version)}), generated {esc(gen)}.'
        f'<div class="ponder-independence">{esc(INDEPENDENCE_STATEMENT)} '
        f'{esc(EXPORT_IS_A_PROPOSAL)}</div>'
        '</div>'
        + label_html(record.source_ref or record.ker_structure, field="This record")
    )

    evidence_inner = (
        _section("Biological Plausibility", _prose(record, "biological_plausibility"),
                 level=5, hid="bio_plausibility", badge=rb("biological_plausibility"),
                 source=_ponder_ref(record, "biological_plausibility"))
        + _section("Empirical Evidence", _empirical_inner(record), level=5, hid="link_support",
                   badge=rb("empirical_support"),
                   source=_ponder_ref(record, "empirical_support"))
        + _section("Uncertainties and Inconsistencies", _prose(record, "uncertainties_inconsistencies"),
                   level=5, hid="uncertainties",
                   source=_ponder_ref(record, "uncertainties_inconsistencies"))
    )
    qu_inner = (
        _paras((tr.get("quantitative_understanding").narrative if tr.get("quantitative_understanding") else "") or "")
        + _section("Response-response Relationship", _prose(record, "response_response_relationship"), level=5, hid="response_relationship")
        + _section("Time-scale", _prose(record, "time_scale"), level=5, hid="time_scale")
        + _section("Known Feedforward/Feedback loops influencing this KER",
                   _prose(record, "feedback_loops"), level=5, hid="known_loops")
        + (_uncert(tr.get("quantitative_understanding")) if tr.get("quantitative_understanding") else "")
    )

    from backend.synthesis.export_bundle import provenance_html
    body = (
        note
        + provenance_html(record)
        + _run_configuration_html(record)
        + _ponder_ratings_html(record)
        + f"<h6>Relationship: {esc(ker_id)}</h6>"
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
    # NA-15: the printed page carries the source checksum in a running footer.
    from backend.synthesis.pdf import print_footer_css

    css = (_read_asset("bootstrap.min.css") + "\n" + _read_asset("application.css")
           + "\n" + _EXTRA_CSS + "\n" + print_footer_css(record))
    return _doc(record, f"<style>{css}</style>", _logo_data_uri())


def build_aopwiki_page_bundle(record) -> dict[str, Any]:
    """The proposal bundle for one relationship.

    NA-13 and NA-22: ``README.md``, ``PROVENANCE.txt``, ``origins.csv`` and the
    PROV-O sidecar travel with every bundle, and the XML goes in beside the
    page so the bundle carries the machine-readable form too.
    """
    from lxml import etree as _etree

    from backend.synthesis import export_names
    from backend.synthesis.export_bundle import attach_bundle_files
    from backend.synthesis.xml_builder import build_ker_xml, ker_origin_map

    head = (
        '<link rel="stylesheet" href="./AOP-Wiki_files/bootstrap.min.css">'
        '<link rel="stylesheet" href="./AOP-Wiki_files/application.css">'
        f'<style>{_EXTRA_CSS}</style>'
    )
    # UX-11: the entry names come from the one naming module, not from here.
    # This line used to build its own ``ker_<id>_v<n>`` stem, which was one of
    # six grammars Ponder downloaded under and the reason a seventh was always
    # one f-string away. The grammar is documented in docs/EXPORTS.md; the
    # fixed entries below (proposal.htm, AOP-Wiki.htm, the asset folder) keep
    # their names deliberately, because a ZIP entry path is a contract with any
    # script that reads the bundle.
    xml_name = export_names.export_filename(record, "aopwiki-xml", "xml")
    origins = ker_origin_map(record)
    bundle: dict[str, Any] = {
        "proposal.htm": _doc(record, head, "./AOP-Wiki_files/logo.png"),
        "AOP-Wiki_files/bootstrap.min.css": _read_asset("bootstrap.min.css"),
        "AOP-Wiki_files/application.css": _read_asset("application.css"),
        "AOP-Wiki_files/logo.png": (_ASSETS / "logo.png").read_bytes(),
    }
    try:
        bundle[xml_name] = _etree.tostring(
            build_ker_xml(record), encoding="unicode", pretty_print=True)
    except Exception as exc:  # noqa: BLE001
        # A record the XML builder refuses (a stub, under NA-20) still gets a
        # bundle, and the refusal is stated instead of producing a silent gap.
        bundle["XML_NOT_EXPORTED.txt"] = (
            f"The AOP-Wiki XML was not written for this record: {exc}\n")
    bundle["AOP-Wiki.htm"] = bundle["proposal.htm"]
    return attach_bundle_files(
        bundle, record, origins_csv=origins.csv(),
        xml_name=xml_name,
        descriptions={
            "proposal.htm": "The assessment, laid out for reading and printing.",
            "AOP-Wiki.htm": "The same page under its previous file name.",
        })


def build_aopwiki_page_zip(record) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path, content in build_aopwiki_page_bundle(record).items():
            z.writestr(path, content)
    return buf.getvalue()
