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
from backend.synthesis.policy_text import INDEPENDENCE_STATEMENT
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


#: The three axes whose full evaluation sits in the "Ponder WoE evaluation"
#: appendix. The page shows their rating, a short summary and a link.
WOE_KEYS = ("biological_plausibility", "empirical_support", "quantitative_understanding")
WOE_ANCHOR = "#ponder-woe-evaluation"


def short_summary(text: str, limit: int = 320) -> str:
    """The opening of a narrative, cut at a sentence end where one falls in range."""
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("; "))
    return (cut[:end + 1] if end > limit // 3 else cut.rstrip() + "...")


def _topic_body_md(record: EvaluationRecord, key: str, t) -> list[str]:
    """Everything a topic shows under its heading, in the report's order."""
    lines: list[str] = [block_label_md(
        [record.ker_structure, _ponder_drafted_ref(record, t)],
        fields=("Structure in this block",
                f"{_TOPIC_LABELS.get(key, key)} narrative and tables")), ""]
    if key == "evidence_strategy":
        from backend.synthesis.evidence_strategy import added_lines, narrative as strategy_narrative
        if strategy_narrative(record):
            lines += [strategy_narrative(record), ""]
    if t.narrative:
        lines += [t.narrative, ""]
    if key == "evidence_strategy" and added_lines(record):
        lines += ["**Added by reviewers**", "", *[f"- {x}" for x in added_lines(record)], ""]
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
    # AOP-Wiki causality ratings are deliberately excluded: only structural fields.
    if key == "aops_referencing":
        if t.no_evidence or not t.table_rows:
            lines += [_NO_EVIDENCE_NOTE, ""]
        else:
            # "Licence", not "Author Status": the value comes from the XML
            # <wiki-license> element.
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
    elif key in ("taxonomic_applicability", "sex_applicability", "life_stage_applicability"):
        # Show what the KER AUTHORS declared alongside Ponder's derived rows.
        lines += _authored_applicability_lines(record, key)
        if t.no_evidence or not t.table_rows:
            lines += [_NO_EVIDENCE_NOTE, ""]
        else:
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
    return lines


def _topic_heading_md(key: str, t, *, sub: bool | None = None) -> str:
    sub = key in ("response_response_relationship", "time_scale", "feedback_loops") if sub is None else sub
    heading = f"{'####' if sub else '###'} {_TOPIC_LABELS.get(key, key)}"
    if t.rating is not None:
        heading += f" — **{t.rating.value}**"
    return heading


def _render_topics_md(record: EvaluationRecord) -> list[str]:
    """Every selected topic in KER-page order. The three weight-of-evidence axes
    show their rating, a short summary and a link to the appendix; their full
    evaluation is in :func:`_woe_appendix_md`."""
    tr = record.topic_results or {}
    if not tr:
        return []
    lines: list[str] = []
    for key in _KER_PAGE_ORDER:
        t = tr.get(key)
        if t is None:
            continue
        lines += [_topic_heading_md(key, t), ""]
        if key in WOE_KEYS:
            summary = short_summary(t.narrative)
            lines += [summary or "*Not completed.*", "",
                      f"[Full evaluation in the Ponder WoE evaluation]({WOE_ANCHOR})", ""]
        else:
            lines += _topic_body_md(record, key, t)
    return lines


def _woe_appendix_md(record: EvaluationRecord) -> list[str]:
    """The Ponder WoE evaluation: the four values, the roll-up and each axis in full."""
    tbh = record.tailored_bh
    tr = record.topic_results or {}
    if not tbh and not any(k in tr for k in WOE_KEYS):
        return []
    lines: list[str] = ["### Ponder WoE evaluation", ""]
    if tbh:
        qu_axis = tbh.quantitative_understanding or tbh.essentiality  # legacy fallback
        stale_note = "  ⚠ *Ratings may not reflect recent evidence changes. Re-assess.*" if record.ratings_stale else ""
        lines += [
            f"> **KER confidence summary indicator: {tbh.overall_ker_woe.value}**{stale_note}",
            ">",
            "> _A Ponder convenience integrating biological plausibility and empirical "
            "support (BP×empirical matrix), **not** a Handbook element. The Handbook "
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
            lines.append(f"| {qu_label} | **{qu_axis.rating.value}** | "
                         f"{_sources_cell(qu_axis)} | {_character_cell(qu_axis)} |")
        lines += ["", "#### Roll-up rationale", "", f"{tbh.rollup_rationale}", ""]
    for key in WOE_KEYS:
        t = tr.get(key)
        if t is None:
            continue
        lines += [_topic_heading_md(key, t).replace("###", "####", 1), ""]
        lines += _topic_body_md(record, key, t)
    if not tr and tbh:
        # Legacy records carry the narratives on the axes themselves.
        axes = [("Biological Plausibility", tbh.biological_plausibility),
                ("Empirical Support", tbh.empirical_support)]
        qu_axis = tbh.quantitative_understanding or tbh.essentiality
        if qu_axis is not None:
            axes.append(("Quantitative Understanding" if tbh.quantitative_understanding
                         else "Essentiality (legacy)", qu_axis))
        for label, cr in axes:
            lines += [f"#### {label}", "",
                      f"**Rating:** {cr.rating.value}  **Distinct sources:** {_sources_cell(cr)}", "",
                      cr.narrative, "",
                      f"**Uncertainties and inconsistencies:** {cr.uncertainties}", ""]
    return lines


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
        "### Run configuration",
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

    out = ["", "### Run completeness", ""]
    if comp is not None:
        out.append(completeness_sentence(record))
        out.append("")
        if comp.partial:
            out.append(
                "**This assessment is PARTIAL.** More than "
                f"{comp.threshold_fraction:.0%} of the papers it queued were not read, so it "
                "is reported here with its unread papers listed. The "
                "ratings in this report were derived from the statements that were grounded; they are "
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
            f"#### Papers not read ({len(unread)})", "",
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


DISCLAIMER = (
    "This assessment was generated automatically by an AI-assisted helper tool "
    "designed to support, not replace, expert scientific judgment. The content is "
    "derived from publicly available literature retrieved and interpreted by large "
    "language models and may contain errors, omissions or misinterpretations. It must "
    "not be submitted to the AOP-Wiki or any regulatory body as an authoritative KER "
    "assessment, and must not be treated as authoritative scientific evidence, without "
    "thorough critical review and endorsement by a qualified expert in the relevant "
    "field. This tool is a research aid only."
)

PROMPTS_INTRO = (
    "Each model call in the run is built by one of the prompts below. The phase states "
    "when in the run it fires and what it is permitted to do, so a reader can tell which "
    "instructions produced which part of the assessment. Prompts marked as carrying a "
    "locked rubric reproduce their rating descriptors verbatim and are not editable from "
    "the interface."
)


def prompts_for(record) -> list[dict]:
    """The prompts behind the run, or [] when the registry cannot say."""
    try:
        from backend.assessment.prompt_registry import prompts_for_record
        return prompts_for_record(record)
    except Exception:   # noqa: BLE001 — the report must render without the registry
        return []


def methodology_paragraphs(record: EvaluationRecord) -> list[str]:
    """The methodology note as plain paragraphs, shared by the Markdown and HTML reports."""
    return [
        "This assessment was produced by the OECD Bradford Hill helper, an automated agentic "
        "system using the OECD Adverse Outcome Pathway framework (Becker et al. 2015). All "
        "claims are grounded in verbatim passages from Open Access literature (Europe PMC). "
        "AOP-Wiki was used as a structure source only (identity, adjacency, titles): its "
        "descriptions, evidence text and ratings were not consulted.",
        "**Scope of Evidence:** This assessment covers the Open Access full-text literature "
        "available via Europe PMC, bounded by the configured retrieval caps (MAX_FULL_TEXT articles, "
        "MAX_ARTICLES total search hits) and the 15-year publication window. The resulting evidence "
        "base is **representative of the OA literature within these constraints, NOT an exhaustive "
        "search** of all published evidence. Large, paywalled, or non-indexed studies are not included.",
        "Ratings are qualitative (High / Moderate / Low / Not Specified) and are assigned "
        "by LLM reasoning over the grounded supporting and counter-evidence, using the "
        "Becker et al. (2015) Table 1 descriptors verbatim as the rubric. There is no "
        "numeric score, no weighting formula, and no aggregation rule (Becker defers MCDA "
        "to future work; Collier 2003 warns against quantitative aggregation of the ordinal "
        "scale). The rating itself is reasoned, never counted. Two things are reported "
        "beside it and set neither of them: the number of distinct sources behind the "
        "supporting statements, and a characterisation of the evidence base as resting on "
        "experiments designed to address the element or on inference from studies designed "
        "for other ends, written by a call separate from the rating call and carrying no "
        "grade of its own. An advisory count anchor applies to empirical support only, over "
        "studies showing a dependent change in both key events under a distinct stressor. "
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
        "Ratings are stable in practice but not reproducible byte for byte. The pipeline does "
        "not run at temperature 0: that parameter is rejected by the models it uses, so no call "
        "is sampled deterministically. " + _MEASURED_REPRODUCIBILITY,
        f"Search terms used: {', '.join(record.search_terms_used)}",
        _filters_applied_line(record),
        _retrieval_limits_line(record),
        "Human validation of individual evidence statements is required before use in "
        "regulatory or scientific decision-making.",
    ]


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

    # The page follows the AOP-Wiki KER page order. Everything that is Ponder's
    # own (the WoE evaluation, run configuration, provenance, how the report was
    # produced) sits after the references, under "About this Ponder draft".
    lines += [
        f"# Causality Assessment: KER {ker_label}",
        "",
        f"**Upstream KE [KE {up_label}]:** [{record.upstream_ke.title}]({event_url(record.upstream_ke.aop_wiki_id, record.upstream_ke.id)})  ",
        f"{label_md(record.upstream_ke, field='Upstream event')}  ",
        f"**Downstream KE [KE {dn_label}]:** [{record.downstream_ke.title}]({event_url(record.downstream_ke.aop_wiki_id, record.downstream_ke.id)})  ",
        f"{label_md(record.downstream_ke, field='Downstream event')}  ",
        f"**AOP-Wiki Snapshot:** {_snapshot_label(record.aop_wiki_snapshot_version)}  ",
        f"{label_md(record.source_ref or record.ker_structure, field='This record')}  ",
        f"**Evaluation ID:** {record.id}  ",
        f"**Version:** {record.version}  ",
        f"**Generated:** {record.created_at.strftime('%Y-%m-%d %H:%M UTC')}  ",
        "",
        "---",
        "",
    ]

    from backend.synthesis.ke_block import ke_block_data, ke_block_md
    lines += ke_block_md(ke_block_data(
        record, _snapshot_label(record.aop_wiki_snapshot_version)))
    lines += ["---", ""]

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
        else:
            from backend.assessment.citations import reference_entry
            entry, _complete = reference_entry(m, pmcid)
            lines.append(f"- {entry}{_pubmed_suffix(m, pmcid)}{lic}")

    # Everything that is Ponder's own comes last, in a fixed order: the WoE
    # evaluation, run configuration, provenance, how the report was produced,
    # expert actions and methodology.
    lines += ["", "---", "", "## About this Ponder draft", ""]
    lines += _woe_appendix_md(record)

    # The configuration behind every number above (R-08). The report is what
    # leaves the application, so it names the models and the code version.
    lines += _run_configuration_lines(record)

    from backend.synthesis.export_bundle import provenance_md
    lines.append(provenance_md(record).replace("\n## Provenance", "\n### Provenance", 1))

    lines += ["", "### How this report was produced", "",
              f"> **Independence.** {INDEPENDENCE_STATEMENT}", "",
              f"> **Disclaimer.** {DISCLAIMER}", ""]

    # What the run read, and which papers it did not. A partial run may be
    # exported, so the unread set appears here as well as in the interface.
    lines += _completeness_lines(record)

    # Study selection, rendered from the one flow model (prisma_figure.py) that
    # also draws the SVG figure, so the Markdown report and the HTML/PDF report
    # cannot disagree about a number or a phrase.
    pc = record.prisma_counts or {}
    if pc:
        from backend.synthesis.prisma_figure import render_table_md
        flow_lines = render_table_md(record)
        if flow_lines:
            lines += [""] + [("#" + ln if ln.startswith("## ") else ln) for ln in flow_lines]

        # Statement-level counts describe what was extracted from the reports
        # that survived selection, so they sit beside the flow, not inside it.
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

        # An exclusion reason the pipeline recorded that no arm of the flow
        # carries is printed rather than dropped.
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

    # Prompts behind the assessment: which instruction produced which part.
    _prompts = prompts_for(record)
    if _prompts:
        lines += [
            "#### Prompts used in this assessment",
            "",
            PROMPTS_INTRO,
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

    # Expert actions: active overrides + rejected statements
    from backend.models import StatementStatus as _SS
    active_overrides = [o for o in record.rating_overrides if not o.released]
    rejected_stmts = [s for s in record.statements if s.status == _SS.REJECTED]
    if active_overrides or rejected_stmts:
        lines += ["", "### Expert actions", ""]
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

    lines += ["", "### Methodology note", ""]
    for para in methodology_paragraphs(record):
        lines += [para, ""]

    lines += [
        "---",
        "",
        f"*Generated by {APP_VERSIONED} · {GITHUB_URL}*",
        "",
        f"*{INDEPENDENCE_STATEMENT}*",
    ]

    return "\n".join(lines)
