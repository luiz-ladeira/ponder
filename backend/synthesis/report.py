"""
Markdown report renderer — produces human-readable AOP-Wiki-style report.
All citations are APA 7th edition, deterministic from Europe PMC metadata.
"""

from __future__ import annotations

from backend.sources.aopwiki import links as _source_links


from backend.export.source_licence import for_source_paper
from backend.models import EvaluationRecord
from backend.app_info import APP_NAME, APP_VERSIONED, GITHUB_URL
from backend.version import APP_VERSION as APP_VERSION_FALLBACK
from backend.assessment.ker_page_order import KER_PAGE_ORDER, TOPIC_LABELS, event_url, aop_url
from backend.synthesis.policy_text import EXPORT_IS_A_PROPOSAL, INDEPENDENCE_STATEMENT
from backend.synthesis.source_labels import block_label_md, label_md

# Use the report topic order from the ker_page_order module
_KER_PAGE_ORDER = KER_PAGE_ORDER
_TOPIC_LABELS = TOPIC_LABELS
_NO_EVIDENCE_NOTE = "*No evidence found in the retrieved Open Access literature.*"


#: Reproducibility figures quoted in every exported report, measured over the 20-run
#: study (4 key event relationships x 5 replicates, identical pinned query per KER).
_MEASURED_REPRODUCIBILITY = (
    "Measured over 20 runs (4 relationships x 5 replicates): the set of papers read was "
    "identical in every replicate (Jaccard 1.00), 73% of statements recurred from the same "
    "passage cut at slightly different boundaries, 30% recurred with a byte-identical quote, "
    "and 9 of 16 rating calls were unanimous across five replicates."
)


def _snapshot_label(version: str) -> str:
    """Human-readable snapshot provenance (quarterly date, id fallback)."""
    try:
        from backend.api.settings_mgr import snapshot_release_label
        return snapshot_release_label(version)
    except Exception:  # noqa: BLE001
        return version or "unknown"


def _refs_cell(refs: list) -> str:
    from backend.retrieval.links import paper_url
    parts = []
    for r in refs or []:
        if not isinstance(r, dict):
            continue
        label = r.get("label") or r.get("pmcid") or "ref"
        url = r.get("url") or paper_url(pmcid=r.get("pmcid"), pmid=r.get("pmid"), doi=r.get("doi"))
        parts.append(f"[{label}]({url})" if url else label)
    return "; ".join(parts) or "—"


def _sources_cell(cr) -> str:
    """The distinct-source count, or a statement that it was not recorded.

    The count is a fact about the evidence base. The High/Moderate/Low band that
    used to stand here was derived from it and nothing else, and printing it
    beside a rating that uses the same four words invited it to be read as a
    second verdict, so it was withdrawn (decision D-06).
    """
    n = getattr(cr, "n_distinct_sources", None)
    return str(n) if n is not None else "not recorded"


def _character_cell(cr) -> str:
    """How the evidence base was characterised: direct, indirect or mixed."""
    appraisal = getattr(cr, "evidence_appraisal", None)
    character = getattr(appraisal, "evidence_character", "") if appraisal else ""
    return character or "not characterised"


def _ponder_drafted_ref(record: EvaluationRecord, topic) -> object:
    """The Ponder-side provenance of one topic block.

    A topic block is mixed by construction: the AOP-Wiki structure names the
    relationship, and everything Ponder says about it was drafted here from the
    literature. The second ref is what stops the first label from covering both.
    """
    from backend.sources.source_ref import PonderStatus, SourceKind, SourceRef

    return SourceRef(
        source=SourceKind.PONDER_AUTHORED,
        platform_version=(getattr(getattr(record, "run_fingerprint", None),
                                  "code_version", None) or APP_VERSION_FALLBACK),
        ponder_status=(getattr(topic, "ponder_status", None)
                       or PonderStatus.drafted(getattr(topic, "narrative", ""))),
    )


def _render_topics_md(record: EvaluationRecord) -> list[str]:
    """Render every selected topic in KER-page order (design §7): heading → rating
    pill (rated) → narrative → table → Methods → Uncertainties."""
    tr = record.topic_results or {}
    if not tr:
        return []
    lines: list[str] = ["---", "", "## KER-Page Topics", ""]
    emitted = False
    for key in _KER_PAGE_ORDER:
        t = tr.get(key)
        if t is None:
            continue
        emitted = True
        _sub = key in ("response_response_relationship", "time_scale", "feedback_loops")
        heading = f"{'####' if _sub else '###'} {_TOPIC_LABELS.get(key, key)}"
        if t.rating is not None:
            heading += f" — **{t.rating.value}**"
        lines += [heading, ""]
        lines += [block_label_md(
            [record.ker_structure, _ponder_drafted_ref(record, t)],
            fields=("Structure in this block",
                    f"{_TOPIC_LABELS.get(key, key)} narrative and tables")), ""]
        if t.narrative:
            lines += [t.narrative, ""]
        # empirical by-species concordance summary, if present
        _extra = t.extra or {}
        by_species = _extra.get("by_group") or _extra.get("by_species")
        if by_species:
            from backend.assessment.domain_scope import group_label
            lines += ["| Group | Dose | Temporal | Incidence | Note |",
                      "|---|---|---|---|---|"]
            for s in by_species:
                lines.append(
                    f"| {group_label(s)} | {s.get('dose','')} | {s.get('temporal','')} | "
                    f"{s.get('incidence','')} | {s.get('note','')} |"
                )
            lines.append("")
        # Structural AOPs-referencing table (id + title + structural metadata)
        # NOTE: AOP-Wiki causality ratings (Weight-of-Evidence, Quantitative Understanding)
        # are deliberately excluded — we only render structural/metadata fields.
        if key == "aops_referencing":
            if t.no_evidence or not t.table_rows:
                lines += [_NO_EVIDENCE_NOTE, ""]
            else:
                # "Licence", not "Author Status": the value comes from the XML
                # <wiki-license> element. The AOP-Wiki page's Author Status column
                # is not present in the export (see aopwiki.aops_referencing_ker).
                _has_poc = any((r.get("point_of_contact") or "—") != "—" for r in t.table_rows)
                if _has_poc:
                    lines += ["| AOP | Title | Adjacency | Point of Contact | Licence | OECD status (AOP-Wiki version) |",
                              "|---|---|---|---|---|---|"]
                else:
                    lines += ["| AOP | Title | Adjacency | Licence | OECD status (AOP-Wiki version) |",
                              "|---|---|---|---|---|"]
                for row in t.table_rows:
                    aid = row.get("aop_id", "")
                    url = row.get("url") or _source_links.aop_url(aid)
                    adjacency = row.get("adjacency", "—") or "—"
                    licence = row.get("wiki_license") or row.get("author_status", "—") or "—"
                    oecd_status = row.get("oecd_status", "—") or "—"
                    _poc = row.get("point_of_contact", "—") or "—"
                    _mid = f"{adjacency} | {_poc} | " if _has_poc else f"{adjacency} | "
                    lines.append(
                        f"| [AOP {aid}]({url}) | {row.get('title','') or '—'} | "
                        f"{_mid}{licence} | {oecd_status} |"
                    )
                lines.append("")
        # Applicability / modulating-factor tables with reference column.
        elif key in ("taxonomic_applicability", "sex_applicability", "life_stage_applicability"):
            # Show what the KER AUTHORS declared alongside Ponder's derived rows.
            # Ponder searches the mechanism KER-wide by design, so the derived rows
            # routinely differ from the authored domain; printing only the derived
            # rows presents that difference as if it were the authored scope.
            lines += _authored_applicability_lines(record, key)
            if t.no_evidence or not t.table_rows:
                lines += [_NO_EVIDENCE_NOTE, ""]
            else:
                # Only taxonomic applicability carries an NCBI Taxonomy ID; sex and
                # life-stage rows have no taxon id, so they use the plain table.
                if key == "taxonomic_applicability":
                    lines += ["| Term | NCBI ID | Evidence | References |", "|---|---|---|---|"]
                    for row in t.table_rows:
                        _tid = str(row.get("ncbi_id") or "").strip()
                        _turl = row.get("ncbi_url")
                        _idcell = (f"[{_tid}]({_turl})" if _tid and _turl else (_tid or "—"))
                        lines.append(
                            f"| {row.get('term','')} | {_idcell} | "
                            f"{row.get('evidence','')} | {_refs_cell(row.get('references'))} |"
                        )
                else:
                    lines += ["| Term | Evidence | References |", "|---|---|---|"]
                    for row in t.table_rows:
                        lines.append(
                            f"| {row.get('term','')} | "
                            f"{row.get('evidence','')} | {_refs_cell(row.get('references'))} |"
                        )
                lines.append("")
        elif key == "modulating_factors":
            if t.no_evidence or not t.table_rows:
                lines += [_NO_EVIDENCE_NOTE, ""]
            else:
                lines += ["| Factor | Details | Effect on KER | References |", "|---|---|---|---|"]
                for row in t.table_rows:
                    lines.append(
                        f"| {row.get('factor','')} | {row.get('details','')} | "
                        f"{row.get('effect_on_ker','')} | {_refs_cell(row.get('references'))} |"
                    )
                lines.append("")
        if t.methods:
            lines += [f"**Methods:** {t.methods}", ""]
        if getattr(t, "measurability_constraints", ""):
            # Kept distinct from Uncertainties: a measurability constraint says the
            # observation cannot currently be made, not that the biology is unsettled.
            lines += [f"**Measurability constraints:** {t.measurability_constraints}", ""]
        if t.uncertainties and key not in (
            "uncertainties_inconsistencies", "response_response_relationship",
            "time_scale", "feedback_loops",
        ):
            lines += [f"**Uncertainties:** {t.uncertainties}", ""]
    return lines if emitted else []


# ``_after_filter_label`` used to live here. It returned
# "After OA + {n}-year date filter" for the second box of the flow, and that was
# false in the same way the exclusion reason beside it was false: the
# open-access, full-text, non-preprint and date clauses are inside the query
# string that produced the ``identified`` hit count
# (backend/retrieval/epmc.py:331-356), so every record counted in the box ABOVE
# had already met them and none of them is what this box removed. What actually
# stands between the two boxes is the per-arm result ceiling, plus
# de-duplication across arms.
#
# It is deleted rather than rewritten because the phrase now has exactly one
# definition, shared by every renderer:
# ``prisma_compat.FLOW_PHRASES["after_date_oa_filter"]``. The filter description
# has not been dropped, only moved to where it is true: ``_filters_applied_line``
# below states it of the SEARCH, and the figure's first-box note states it of
# the identified records.


def _filters_applied_line(record: EvaluationRecord) -> str:
    """One-line summary of the literature filters applied (for transparency)."""
    dw = getattr(record, "date_window_years", 15)
    date_desc = f"last {dw} years" if dw else "no date limit"
    atypes = getattr(record, "article_types", None)
    type_desc = (", ".join(atypes) + " (reviews excluded unless selected)") if atypes else "all types"
    return (
        f"Filters applied: source = Europe PMC Open Access (OA full text only); "
        f"publication date = {date_desc} (biological plausibility is always searched "
        f"without a date limit, since canonical mechanistic work is often older); "
        f"publication type = {type_desc} (Europe PMC publication-type filter)."
    )


def _retrieval_limits_line(record: EvaluationRecord) -> str:
    """One-line retrieval-limits summary for the methodology section."""
    from backend.api.settings_mgr import get_cap
    pc = record.prisma_counts or {}
    searched = pc.get("identified", get_cap("MAX_ARTICLES"))
    full_text = pc.get("fulltext_retrieved", get_cap("MAX_FULL_TEXT"))
    stmts = get_cap("MAX_STMTS_PER_KEY")
    iters = get_cap("MAX_ITER")
    return (
        f"Retrieval limits: {searched} searched / {full_text} full-text / "
        f"{stmts} statements per consideration / {iters} iterations."
    )


def _run_configuration_lines(record: EvaluationRecord) -> list[str]:
    """The configuration this run executed under, as Markdown (R-08).

    The fingerprint was captured, stored and shown in the interface, but neither
    report renderer printed any of it, so an exported report \u2014 the artefact that
    leaves the application \u2014 did not say which models produced it or which code
    version it came from. Returns [] when no fingerprint was captured, so a record
    written before the capture renders exactly as before.
    """
    fp = getattr(record, "run_fingerprint", None)
    if fp is None:
        return []
    models = dict(getattr(fp, "models", None) or {})
    commit = fp.git_commit or "not recorded"
    if fp.git_commit and fp.git_dirty:
        commit += " (dirty \u2014 uncommitted changes present at run time)"
    elif fp.git_commit and fp.git_dirty is False:
        commit += " (clean)"
    rows = [
        ("App version", fp.code_version or "not recorded"),
        ("Commit", commit),
        ("LLM provider", fp.llm_provider or "not recorded"),
        ("Extraction model", models.get("extraction") or "not recorded"),
        ("Verdict model", models.get("verdict") or "not recorded"),
        ("Preset", fp.preset or "none (individually set caps)"),
    ]
    for role, model_id in sorted(models.items()):
        if role not in ("extraction", "verdict"):
            rows.append((f"Model ({role})", model_id or "not recorded"))
    caps = dict(getattr(fp, "caps", None) or {})
    flags = dict(getattr(fp, "feature_flags", None) or {})
    rows.append((
        "Caps",
        ", ".join(f"{k}={v}" for k, v in sorted(caps.items())) or "not recorded",
    ))
    rows.append((
        "Feature flags",
        ", ".join(f"{k}={'on' if v else 'off'}" for k, v in sorted(flags.items()))
        or "not recorded",
    ))
    out = [
        "",
        "## Run configuration",
        "",
        (
            "What produced this assessment, as recorded at run start. A rating is not "
            "\u2014 and is not claimed to be \u2014 reproducible across a change in any of "
            "these values, so a comparison between two assessments has to be read "
            "against them."
        ),
        "",
        "| Setting | Value |",
        "|---|---|",
    ]
    out += [f"| {label} | {str(value).replace('|', '/')} |" for label, value in rows]
    out.append("")
    return out


def _authored_applicability_lines(record, key: str) -> list[str]:
    """Render the AOP-Wiki authors' declared applicability for one axis.

    Returns [] when the KER carries no authored applicability, so KERs with an
    empty structure render exactly as before.
    """
    from backend.assessment.domain_scope import authored_domain
    from backend.sources.aopwiki.structure_only import structure_view
    dom = authored_domain(structure_view(record.ker_structure).applicability)
    if dom.is_empty:
        return []
    if key == "taxonomic_applicability":
        vals, label = dom.taxa, "taxa"
    elif key == "sex_applicability":
        vals, label = sorted(dom.sexes), "sex"
    else:
        vals, label = dom.life_stages, "life stage"
    if not vals:
        return [
            f"> **Authored applicability (AOP-Wiki):** no {label} declared for this KER.",
            "",
        ]
    return [
        f"> **Authored applicability (AOP-Wiki):** {', '.join(vals)}.",
        "> The rows below are derived by Ponder from the retrieved literature and "
        "are NOT filtered to this domain — the search targets the KER as a reusable "
        "mechanistic module (see Evidence Collection Strategy).",
        "",
    ]


def _completeness_lines(record: EvaluationRecord) -> list[str]:
    """The completeness statement and the unread papers, listed not counted."""
    try:
        from backend.assessment.failure_ledger import completeness_sentence, failure_counts
    except Exception:   # noqa: BLE001 — the report must render without the ledger
        return []
    comp = getattr(record, "completeness", None)
    unread = list(getattr(record, "unread_papers", None) or [])
    if comp is None and not unread:
        return []

    out = ["", "## Run completeness", ""]
    if comp is not None:
        out.append(completeness_sentence(record))
        out.append("")
        if comp.partial:
            out.append(
                "**This assessment is PARTIAL.** More than "
                f"{comp.threshold_fraction:.0%} of the papers it queued were not read, so it "
                "is reported here but is not eligible for export as a submission proposal. The "
                "ratings below were derived from the statements that were grounded; they are "
                "not a judgement about the papers listed as unread."
            )
            out.append("")
    counts = failure_counts(record)
    if counts:
        out += ["Recorded failures by cause:", ""]
        out += [f"- {n} x {k.replace('_', ' ')}" for k, n in sorted(counts.items())]
        out.append("")
    if unread:
        out += [
            f"### Papers not read ({len(unread)})", "",
            "Listed rather than counted so their relevance can be judged by hand. "
            "A paper that was read and yielded no statement is NOT listed here \u2014 that "
            "is a finding about the paper, not a gap in the run.", "",
            "| PMCID | Title | Journal | Year | Why | Attempts |",
            "|---|---|---|---|---|---|",
        ]
        for u in unread:
            title = (u.title or "(title unavailable)").replace("|", "\\|")[:110]
            out.append(
                f"| [{u.pmcid}]({u.url}) | {title} | {u.journal[:40]} | {u.year} | "
                f"{u.kind.replace('_', ' ')} | {u.attempts or '-'} |"
            )
        out.append("")
    return out


def render_report(
    record: EvaluationRecord,
    article_metadata: dict | None = None,  # pmcid → ArticleMetadata
) -> str:
    """Return a full Markdown report string."""
    lines: list[str] = []
    ker = record.ker_structure

    ker_label = ker.aop_wiki_id or ker.id
    up_label  = record.upstream_ke.aop_wiki_id or record.upstream_ke.id
    dn_label  = record.downstream_ke.aop_wiki_id or record.downstream_ke.id

    lines += [
        f"# Causality Assessment: KER {ker_label}",
        "",
        f"**Upstream KE [KE {up_label}]:** {record.upstream_ke.title}  ",
        f"**Downstream KE [KE {dn_label}]:** {record.downstream_ke.title}  ",
        f"**AOP-Wiki Snapshot:** {_snapshot_label(record.aop_wiki_snapshot_version)}  ",
        f"{label_md(record.source_ref or record.ker_structure, field='This record')}  ",
        f"**Evaluation ID:** {record.id}  ",
        f"**Version:** {record.version}  ",
        f"**Generated:** {record.created_at.strftime('%Y-%m-%d %H:%M UTC')}  ",
        "",
        "---",
        "",
        f"> **Independence.** {INDEPENDENCE_STATEMENT}",
        "",
        f"> {EXPORT_IS_A_PROPOSAL}",
        "",
        "> **Disclaimer.** This assessment was generated automatically by an AI-assisted helper tool",
        "> designed to support — not replace — expert scientific judgment. The content is derived from",
        "> publicly available literature retrieved and interpreted by large language models and may",
        "> contain errors, omissions, or misinterpretations. This document must not be submitted to",
        "> the AOP-Wiki or any regulatory body as an authoritative KER assessment, and must not be treated",
        "> as authoritative scientific evidence, without thorough critical review and endorsement by a",
        "> qualified expert in the relevant field. **This tool is a research aid only.**",
        "",
        "---",
        "",
    ]

    from backend.synthesis.ke_block import ke_block_data, ke_block_md
    lines += ke_block_md(ke_block_data(
        record, _snapshot_label(record.aop_wiki_snapshot_version)))
    lines += ["---", ""]

    # Rated KER axes summary table (qualitative — no numbers)
    if record.tailored_bh:
        tbh = record.tailored_bh
        qu_axis = tbh.quantitative_understanding or tbh.essentiality  # legacy fallback
        stale_note = "  ⚠ *Ratings may not reflect recent evidence changes — re-assess.*" if record.ratings_stale else ""
        lines += [
            "## OECD Handbook KER Weight of Evidence",
            "",
            f"> **KER confidence summary indicator: {tbh.overall_ker_woe.value}**{stale_note}",
            ">",
            "> _A Ponder convenience integrating biological plausibility and empirical "
            "support (BP×empirical matrix) — **not** a Handbook element. The Handbook "
            "reports the three axis calls below separately; those are the headline result._",
            "",
            "| Axis | Rating | Distinct sources | Evidence base |",
            "|---|---|---|---|",
            f"| Biological Plausibility | **{tbh.biological_plausibility.rating.value}** | "
            f"{_sources_cell(tbh.biological_plausibility)} | "
            f"{_character_cell(tbh.biological_plausibility)} |",
            f"| Empirical Support | **{tbh.empirical_support.rating.value}** | "
            f"{_sources_cell(tbh.empirical_support)} | "
            f"{_character_cell(tbh.empirical_support)} |",
        ]
        if qu_axis is not None:
            qu_label = "Quantitative Understanding" if tbh.quantitative_understanding else "Essentiality (legacy)"
            lines += [
                f"| {qu_label} | **{qu_axis.rating.value}** | "
                f"{_sources_cell(qu_axis)} | {_character_cell(qu_axis)} |",
            ]
        lines += [
            "",
            "### Roll-up Rationale",
            "",
            f"{tbh.rollup_rationale}",
            "",
        ]

        # Per-axis narratives: only on the legacy path. When topic_results are
        # present the rated axes are rendered inline, in KER-page order, below.
        if not record.topic_results:
            axes = [
                ("biological_plausibility", "Biological Plausibility", tbh.biological_plausibility),
                ("empirical_support", "Empirical Support", tbh.empirical_support),
            ]
            if qu_axis is not None:
                axes.append((
                    "quantitative_understanding" if tbh.quantitative_understanding else "essentiality",
                    "Quantitative Understanding" if tbh.quantitative_understanding else "Essentiality (legacy)",
                    qu_axis,
                ))
            for key, label, cr in axes:
                lines += [
                    f"### {label}",
                    "",
                    f"**Rating:** {cr.rating.value}  "
                    f"**Distinct sources:** {_sources_cell(cr)}",
                    "",
                    cr.narrative,
                    "",
                    f"**Uncertainties and inconsistencies:** {cr.uncertainties}",
                    "",
                ]

    # KER structure section (Upstream/Downstream events per AOP-Wiki order)
    lines += [
        "---",
        "",
        "## KER Relationship Structure",
        "",
        f"**Upstream Event:** [{record.upstream_ke.title}]({event_url(record.upstream_ke.aop_wiki_id, record.upstream_ke.id)})",
        f"{label_md(record.upstream_ke, field='Upstream event')}",
        f"**Downstream Event:** [{record.downstream_ke.title}]({event_url(record.downstream_ke.aop_wiki_id, record.downstream_ke.id)})",
        f"{label_md(record.downstream_ke, field='Downstream event')}",
        "",
    ]
    # Every selected topic in KER-page order (rated inline + prose/applicability).
    lines += _render_topics_md(record)

    # Reference list — only sources cited in grounded statements
    lines += ["---", "", "## References", ""]
    meta_by_pmcid: dict[str, dict] = {m["pmcid"]: m for m in (record.articles_metadata or [])}
    if article_metadata:
        for pmcid, m in article_metadata.items():
            if pmcid not in meta_by_pmcid:
                meta_by_pmcid[pmcid] = {"apa7": m.apa7_citation()}
    # Only list PMCIDs that back at least one grounded statement
    cited_pmcids = list(dict.fromkeys(s.span.pmcid for s in record.statements if s.span))
    if not cited_pmcids:
        lines.append("*No statements were grounded; no sources to cite.*")
    import re as _re
    from backend.retrieval.links import paper_url as _paper_url

    def _pubmed_suffix(m: dict | None, pmcid: str) -> str:
        """Append a PubMed (preferred) link to a reference entry."""
        url = _paper_url(
            pmcid=pmcid,
            pmid=(m or {}).get("pmid"),
            doi=(m or {}).get("doi"),
        )
        return f" [[link]]({url})" if url else ""

    for pmcid in cited_pmcids:
        m = meta_by_pmcid.get(pmcid)
        # The licence of the cited paper, printed with the reference (plan 7c).
        lic = f" [{for_source_paper(pmcid, record.articles_metadata).label}]"
        if m and m.get("apa7"):
            apa = _re.sub(r'(https://doi\.org/\S+)', r'[\1](\1)', m["apa7"])
            lines.append(f"- {apa}{_pubmed_suffix(m, pmcid)}{lic}")
        elif m:
            authors = "; ".join(m.get("authors", [])[:3])
            year = m.get("year", "n.d.")
            title = m.get("title", "")
            journal = m.get("journal", "")
            lines.append(f"- {authors} ({year}). {title}. *{journal}*.{_pubmed_suffix(m, pmcid)}{lic}")
        else:
            lines.append(f"- {pmcid}{lic}")

    # Study selection, rendered from the one flow model (backend/synthesis/
    # prisma_figure.py) that also draws the SVG figure, so the Markdown report
    # and the HTML/PDF report cannot disagree about a number or about a phrase.
    #
    # What this replaced: an eight-row "Systematic Review (PRISMA) Flow" table
    # with no exclusion arm, followed by a bullet list keyed by the raw dict
    # names (``by_date_oa_filter``, ``not_screened_for_fulltext``). Two things
    # were wrong with it beyond the keys. The heading claimed a systematic
    # review, which this is not. And the largest exclusion was labelled with
    # criteria the query had already applied — see the note on
    # ``_after_filter_label`` above and the reason string in
    # backend/synthesis/prisma.py.
    pc = record.prisma_counts or {}
    if pc:
        from backend.synthesis.prisma_figure import render_table_md
        flow_lines = render_table_md(record)
        if flow_lines:
            lines += ["", "---", ""] + flow_lines

        # Statement-level counts are NOT part of study selection — they
        # describe what was extracted from the reports that survived it — so
        # they are reported beside the flow rather than inside it, where they
        # would be read as further stages of a funnel over papers when they
        # count statements.
        extraction_rows = [
            ("Candidate statements proposed", pc.get("candidate_statements")),
            ("Of which re-anchored to verbatim source", pc.get("statements_reanchored")),
            ("Grounded statements admitted", pc.get("total_statements")),
        ]
        extraction_rows = [(k, v) for k, v in extraction_rows if isinstance(v, int)]
        if extraction_rows:
            lines += [
                "**Evidence extracted from the reports that were read**",
                "",
                "| Quantity | Count |",
                "|---|---:|",
            ]
            lines += [f"| {k} | {v} |" for k, v in extraction_rows]
            lines.append("")

        # Any exclusion reason the pipeline recorded that no arm of the flow
        # carries — ``no_abstract_screening`` is the standing example, and it
        # is a statement about what did NOT happen. Printed rather than dropped,
        # because a reason with no box is still something the reader is entitled
        # to know.
        from backend.store.prisma_compat import canonical_excluded as _canon_excl
        _armed = set(_canon_excl(record.prisma_excluded).keys())
        orphan_reasons = [
            (k, r) for k, r in (record.prisma_exclusion_reasons or {}).items()
            if k not in _armed and k not in (record.prisma_excluded or {})
        ]
        if orphan_reasons:
            lines += ["**Also recorded about selection**", ""]
            lines += [f"- {r}" for _k, r in orphan_reasons]
            lines.append("")

    # Expert actions: active overrides + rejected statements
    from backend.models import StatementStatus as _SS
    active_overrides = [o for o in record.rating_overrides if not o.released]
    rejected_stmts = [s for s in record.statements if s.status == _SS.REJECTED]
    if active_overrides or rejected_stmts:
        lines += ["", "---", "", "## Expert Actions", ""]
        for o in active_overrides:
            ref = ""
            if o.apa7:
                ref = f" Ref: {o.apa7}"
            elif o.doi:
                ref = f" DOI: {o.doi}"
            elif o.pmid:
                ref = f" PMID: {o.pmid}"
            lines.append(
                f"- **Override** — {o.consideration_key}: → {o.rating.value} "
                f"by a reviewer ({o.timestamp:%Y-%m-%d}). Rationale: {o.rationale}.{ref}"
            )
        for s in rejected_stmts:
            pmcid = s.span.pmcid if s.span else "?"
            lines.append(f"- **Rejected statement** — {s.claim[:240]} [{pmcid}]")

    # Methodology note
    lines += [
        "",
        "---",
        "",
        "## Methodology Note",
        "",
        "This assessment was produced by the OECD Bradford Hill helper, an automated agentic "
        "system using the OECD Adverse Outcome Pathway framework (Becker et al. 2015). All "
        "claims are grounded in verbatim passages from Open Access literature (Europe PMC). "
        "AOP-Wiki was used as a structure source only (identity, adjacency, titles): its "
        "descriptions, evidence text and ratings were not consulted.",
        "",
        "**Scope of Evidence:** This assessment covers the Open Access full-text literature "
        "available via Europe PMC, bounded by the configured retrieval caps (MAX_FULL_TEXT articles, "
        "MAX_ARTICLES total search hits) and the 15-year publication window. The resulting evidence "
        "base is **representative of the OA literature within these constraints, NOT an exhaustive "
        "search** of all published evidence. Large, paywalled, or non-indexed studies are not included.",
        "",
        "Ratings are qualitative (High / Moderate / Low / Not Specified) and are assigned "
        "by LLM reasoning over the grounded supporting and counter-evidence, using the "
        "Becker et al. (2015) Table 1 descriptors verbatim as the rubric — there is no "
        "numeric score, no weighting formula, and no aggregation rule (Becker defers MCDA "
        "to future work; Collier 2003 warns against quantitative aggregation of the ordinal "
        "scale). The rating itself is reasoned, never counted. Two things are reported "
        "beside it and set neither of them: the number of distinct sources behind the "
        "supporting statements, and a characterisation of the evidence base as resting on "
        "experiments designed to address the element or on inference from studies designed "
        "for other ends, written by a call separate from the rating call and carrying no "
        "grade of its own. An "
        "advisory count anchor applies "
        "to empirical support only, over studies showing a dependent change in both key "
        "events under a distinct stressor. "
        "Counter-evidence is actively searched and surfaced in the uncertainties "
        "field (Phillips & Goodman 2004), but a rating is NOT withheld solely because no "
        "counter-evidence was found. The overall WoE is BP-anchored (biological "
        "plausibility is the most influential consideration; Becker et al. 2015), "
        "and a Low plausibility call caps it at Low; an abstaining empirical axis makes it "
        "abstain in turn. The indicator never stands above its own "
        "anchor, and strong observed concordance beneath one is reported unmodified as the "
        "empirical axis. Quantitative understanding is the third reported KER axis and is not "
        "an input to the indicator; essentiality is reported at "
        "the level of the adverse outcome pathway rather than on the relationship page.",
        "",
        "Ratings are stable in practice but not reproducible byte for byte. The pipeline does "
        "not run at temperature 0: that parameter is rejected by the models it uses, so no call "
        "is sampled deterministically. " + _MEASURED_REPRODUCIBILITY,
        "",
        f"Search terms used: {', '.join(record.search_terms_used)}",
        "",
        _filters_applied_line(record),
        "",
        _retrieval_limits_line(record),
        "",
        "Human validation of individual evidence statements is required before use in "
        "regulatory or scientific decision-making.",
    ]

    # What the run read, and which papers it did not. A partial run may be exported
    # as a report, so the unread set has to appear HERE as well as in the UI —
    # otherwise the report asserts an incompleteness it does not substantiate, and
    # the reader cannot judge whether the gap matters.
    lines += _completeness_lines(record)

    # The configuration behind every number above (R-08). Printed in the report
    # because the report is what leaves the application: the interface showed the
    # fingerprint, the export did not mention it, and an exported assessment with
    # no model id in it cannot be compared with another.
    lines += _run_configuration_lines(record)

    # Prompts behind the assessment — which instruction produced which part.
    try:
        from backend.assessment.prompt_registry import prompts_for_record
        _prompts = prompts_for_record(record)
    except Exception:   # noqa: BLE001 — the report must render without the registry
        _prompts = []
    if _prompts:
        lines += [
            "",
            "### Prompts used in this assessment",
            "",
            "Each model call in the run is built by one of the prompts below. The phase states "
            "when in the run it fires and what it is permitted to do, so a reader can tell which "
            "instructions produced which part of the assessment. Prompts marked as carrying a "
            "locked rubric reproduce their rating descriptors verbatim and are not editable from "
            "the interface.",
            "",
            "| Phase | Prompt | What it asks for | Rubric |",
            "|---|---|---|---|",
        ]
        for p_ in _prompts:
            purpose = p_["purpose"].replace("|", "/")
            lines.append(
                f"| {p_['phase']} | {p_['title']} | {purpose} | "
                f"{'editable' if p_['editable'] else 'locked'} |"
            )
        lines.append("")

    # NA-13: the provenance block, on every surface and in the same order.
    from backend.synthesis.export_bundle import provenance_md
    lines.append(provenance_md(record))

    lines += [
        "",
        "---",
        "",
        f"*Generated by {APP_VERSIONED} · {GITHUB_URL}*",
        "",
        f"*{INDEPENDENCE_STATEMENT}*",
    ]

    return "\n".join(lines)
