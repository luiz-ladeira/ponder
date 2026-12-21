"""Workspace exports: one item's complete report, PDF, session log and README.

The same four files are produced for a single relationship, key event or AOP and
for each item of a project ZIP, so a download of one item and the same item in a
project export cannot differ.

``report.txt``  the complete report as text, in the AOP-Wiki page order, with
                Ponder's own material in a trailing "About this Ponder draft"
``report.pdf``  the same report laid out for reading and printing, rendered
                from the HTML report
``log.txt``     the session log
``README.txt``  what each file is

The PDF needs WeasyPrint with Pango and Cairo. When the engine is missing the
ZIP omits ``report.pdf`` and its README says so; the single-file PDF routes
answer 501 with the same reason.
"""
from __future__ import annotations

import io
import zipfile
from datetime import UTC, datetime

from backend.app_info import APP_VERSIONED
from backend.synthesis.pdf import PdfEngineUnavailable, render_pdf
from backend.synthesis.policy_text import INDEPENDENCE_STATEMENT

KINDS = ("ker", "ke", "aop")
_LABEL = {"ker": "Key event relationship", "ke": "Key event", "aop": "Adverse outcome pathway"}


def report_html(kind: str, record, children: dict | None = None) -> str:
    """The complete HTML report: the page the interface shows and the PDF is made from."""
    if kind == "ker":
        from backend.synthesis.aopwiki_page import build_aopwiki_page_html
        return build_aopwiki_page_html(record)
    if kind == "ke":
        from backend.synthesis.ke_page import build_ke_page_html
        return build_ke_page_html(record)
    from backend.synthesis.aop_page import build_aop_page_html
    return build_aop_page_html(record, children)


def report_text(kind: str, record, children: dict | None = None) -> str:
    if kind == "ker":
        from backend.synthesis.report import render_report
        return render_report(record)
    if kind == "ke":
        from backend.synthesis.ke_page import render_ke_report
        return render_ke_report(record)
    from backend.synthesis.aop_page import render_aop_report
    return render_aop_report(record, children)


def session_log(kind: str, record, statements=None, children: dict | None = None) -> str:
    from backend.synthesis import session_log as log
    if kind == "ker":
        return log.render_ker_log(record, statements or [])
    if kind == "ke":
        return log.render_progress_log("Key event", f"KE {record.ke_id}: {record.structure.title}", record)
    return log.render_progress_log("AOP", f"AOP {record.aop_id}: {record.title}", record, children)


def report_pdf(kind: str, record, children: dict | None = None) -> bytes:
    """The PDF. Raises :class:`PdfEngineUnavailable` when no engine is installed."""
    return render_pdf(report_html(kind, record, children))


def item_label(kind: str, record) -> str:
    if kind == "ker":
        return f"KER {record.ker_structure.aop_wiki_id or record.ker_id}"
    if kind == "ke":
        return f"KE {record.ke_id}"
    return f"AOP {record.aop_id}"


def readme_text(kind: str, label: str, *, has_pdf: bool, note: str = "") -> str:
    lines = [
        f"Ponder workspace export: {label}",
        f"{_LABEL[kind]}. Exported {datetime.now(UTC):%Y-%m-%d %H:%M UTC} by {APP_VERSIONED}.",
        "",
        "Files",
        "  report.txt   The complete report as plain text with Markdown markup. The sections",
        "               follow the AOP-Wiki page order. Everything that is Ponder's own (the",
        "               weight-of-evidence evaluation, run configuration, provenance, how the",
        "               report was produced, expert actions and methodology) sits in the",
        "               trailing section \"About this Ponder draft\". The reference list holds",
        "               only the papers the assessment rests on; the papers it met but did not",
        "               use follow it under \"References not used\", each with a reason.",
    ]
    if has_pdf:
        lines += ["  report.pdf   The same report laid out for reading and printing."]
    lines += [
        "  log.txt      The session log: settings, counts, progress messages and, where the",
        "               run kept them, ratings, unread papers, statements and the references",
        "               not used, each with its reason.",
        "  README.txt   This file.",
    ]
    if note:
        lines += ["", note]
    lines += ["", "Ponder is an independent tool and its drafts are for expert review.",
              INDEPENDENCE_STATEMENT, ""]
    return "\n".join(lines)


def item_files(kind: str, record, *, statements=None, children: dict | None = None) -> dict[str, str | bytes]:
    """The four files of one item, keyed by their name in the ZIP."""
    files: dict[str, str | bytes] = {
        "report.txt": report_text(kind, record, children),
        "log.txt": session_log(kind, record, statements, children),
    }
    note = ""
    try:
        files["report.pdf"] = report_pdf(kind, record, children)
    except PdfEngineUnavailable:
        note = ("report.pdf is not included because this server has no PDF engine. "
                "Ask the administrator to install WeasyPrint with Pango and Cairo.")
    files["README.txt"] = readme_text(kind, item_label(kind, record),
                                      has_pdf="report.pdf" in files, note=note)
    return files


def workspace_zip(kind: str, record, *, statements=None, children: dict | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in item_files(kind, record, statements=statements,
                                        children=children).items():
            zf.writestr(name, content)
    return buf.getvalue()


def aop_children(record, store) -> dict:
    """The stored relationship assessments of an AOP, keyed by relationship id."""
    out = {}
    for link in record.ker_links:
        if link.evaluation_id:
            child = store.get_evaluation(link.evaluation_id)
            if child is not None:
                out[link.ker_id] = child
    return out
