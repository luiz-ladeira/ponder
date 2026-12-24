"""Plain-text session log of an AOP or key-event assessment: its progress messages."""
from __future__ import annotations

from datetime import UTC, datetime

from backend.app_info import APP_NAME, APP_VERSIONED


def _unused_block(kind: str, record, children=None) -> list[str]:
    """The 'REFERENCES NOT USED' block: every paper met but not relied on, with its reason."""
    from backend.assessment.reference_use import partition_references, unused_lines

    partition = partition_references(kind, record, children)
    lines = ["", "REFERENCES NOT USED"]
    lines += [f"  {x}" for x in unused_lines(partition)] or [
        "  None: every paper this run met is used in the assessment."]
    return lines


def render_progress_log(kind: str, label: str, record, children=None) -> str:
    """``kind`` is 'AOP' or 'Key event'; ``label`` names the item, e.g. 'AOP 42'."""
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"{APP_NAME} - Session Log", f"Version:    {APP_VERSIONED}",
             f"Exported:   {now}", f"{kind}:".ljust(12) + label,
             f"Evaluation: {record.id} (version {record.version})", "", "PROGRESS LOG"]
    lines += [f"  {m}" for m in (record.progress_log or [])] or ["  (no messages were recorded)"]
    degradations = getattr(record, "degradations", None)
    if degradations:
        lines += ["", "WHAT THE RUN DID DIFFERENTLY FROM ITS CONFIGURATION"]
        lines += [f"  {d}" for d in degradations]
    lines += _unused_block("aop" if kind == "AOP" else "ke", record, list((children or {}).values()))
    return "\n".join(lines) + "\n"


def render_ker_log(record, stmts) -> str:
    """Plain-text session log of one KER evaluation: settings, counts, progress,
    search terms, ratings, unread papers and statements."""
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"{APP_NAME} - Session Log",
        f"Version:      {APP_VERSIONED}",
        f"Exported:     {now}",
        f"Evaluation:   {record.id}",
        f"KER ID:       {record.ker_id}",
        f"KER:          {record.upstream_ke.title} → {record.downstream_ke.title}",
        "",
        "SETTINGS",
        f"  Date window:            {str(record.date_window_years) + ' years' if record.date_window_years else 'no limit'} (biological plausibility: no limit)",
        f"  Publication type:       {', '.join(record.article_types) + ' (reviews excluded unless selected)' if record.article_types else 'all types'}",
        f"  Source:                 Europe PMC Open Access (OA full text only)",
        "",
        "PRISMA COUNTS",
    ]
    pc = record.prisma_counts or {}
    for k, v in pc.items():
        lines.append(f"  {k}: {v}")
    lines += ["", "PROGRESS LOG"]
    for msg in (record.progress_log or []):
        lines.append(f"  {msg}")
    lines += ["", "SEARCH TERMS"]
    for t in (record.search_terms_used or []):
        lines.append(f"  {t}")
    lines += ["", "TOPIC QUERIES"]
    for k, q in (record.topic_queries or {}).items():
        lines.append(f"  [{k}] {q}")
    lines += ["", "RATINGS"]
    if record.tailored_bh:
        tbh = record.tailored_bh
        lines += [
            f"  Biological Plausibility:   {tbh.biological_plausibility.rating.value}",
            f"  Empirical Support:         {tbh.empirical_support.rating.value}",
        ]
        if tbh.quantitative_understanding:
            lines.append(f"  Quantitative Understanding: {tbh.quantitative_understanding.rating.value}")
        lines.append(f"  KER confidence summary indicator: {tbh.overall_ker_woe.value}")
    # The roll-call of papers that produced no evidence. It lives here rather
    # than in the Review-strategy panel: the panel answers "how complete is this
    # run", which is a number, and the paper-by-paper reason is what you consult
    # when that number prompts a question.
    comp = record.completeness
    lines += ["", "PAPERS THAT PRODUCED NO EVIDENCE"]
    if comp:
        lines.append(
            f"  Read {comp.indexed} of the {comp.target} full text(s) the cap allowed"
            + (f" (full-text read limit {comp.full_text_cap})" if comp.full_text_cap else "")
            + f", from {comp.queued} queued candidate(s)."
        )
        lines.append(
            f"  {comp.beyond_cap} never requested (cap met) \u00b7 "
            f"{comp.retrieval_failed} could not be retrieved \u00b7 "
            f"{comp.unread} unread within the cap."
        )
    _WHY = {
        "not_requested": "never requested - the cap was already met",
        "upstream_error": "upstream error from Europe PMC",
        "not_open_access": "no Open Access full text",
        "not_open_licence": "licence not on the full-text allow list, not downloaded",
        "licence_unknown": "licence could not be read, not downloaded",
        "rate_limited": "rate limited",
        "extraction_failed": "retrieved and indexed, but extraction failed",
    }
    for u in (record.unread_papers or []):
        why = _WHY.get(u.kind, u.kind.replace("_", " "))
        tries = f" after {u.attempts} attempt(s)" if u.attempts else ""
        lines.append(
            f"  {u.pmcid}  {why}{tries}"
            + (f"  ({u.year})" if u.year else "")
            + f"\n      {u.title or '(title unavailable)'}"
            + (f"\n      {u.journal}" if u.journal else "")
        )
    if not (record.unread_papers or []):
        lines.append("  None: every paper this run requested was read.")
    if stmts and not record.statements:
        record = record.model_copy(update={"statements": list(stmts)})
    lines += _unused_block("ker", record)

    lines += ["", "STATEMENTS"]
    for s in stmts:
        q = (s.span.verbatim_quote[:80] + "…") if s.span and len(s.span.verbatim_quote) > 80 else (s.span.verbatim_quote if s.span else "")
        stype = f" [{s.study_type}]" if getattr(s, "study_type", "") else ""
        lines.append(f"  [{s.status.value}] [{'+' if s.supports else ('-' if s.counter else '~')}] [{s.consideration_key}]{stype} {s.span.pmcid if s.span else '?'} | {q}")
    lines += [
        "",
        "DISCLAIMER",
        "This session log was generated automatically by Ponder. It must not be submitted",
        "to AOP-Wiki or any regulatory body without thorough expert review.",
        "",
    ]
    return "\n".join(lines)
