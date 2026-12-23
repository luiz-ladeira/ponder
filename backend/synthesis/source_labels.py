"""
One source label, consumed by every renderer (NA-21).

Every surface that shows AOP-Wiki-derived content shows where that content came
from: the source, the release, the checksum prefix, the retrieval time, and the
two statuses — AOP-Wiki's own, quoted as ingested, and Ponder's, which is local
quality control. The labels are per field and per block, never once per page: a
page footer naming a snapshot tells a reader nothing about the paragraph in
front of them, which may have been drafted here. The one exception is the AOP page
(issue #101): its AOP-Wiki source and status notice appears once per page; the KER
page keeps the per-field labels.

The label text is built in exactly one place so the Markdown report, the HTML
KER page, the HTML AOP page, the XML export, the ZIP bundles, the API payloads,
the docs page and the catalogue cannot drift apart. The renderers differ only
in how they wrap it: :func:`label_md`, :func:`label_html`, :func:`label_attrs`.

Two rules this module enforces by construction:

* ``wiki_status`` and ``ponder_status`` are rendered as two labelled clauses
  and are never concatenated into one status string (plan §3.3).
* A block that mixes AOP-Wiki text with Ponder text carries both labels, each
  naming what it covers (:func:`block_label`), and the mixed-block note. One
  label over mixed content would attribute all of it to whichever source was
  named. AOP-Wiki serves as structure only (ids, titles, adjacency), so no
  block holds its free text and the note is never raised by the renderers.
"""

from __future__ import annotations

import html as _html
from collections.abc import Sequence
from typing import Any

from backend.sources.source_ref import (
    LEGACY_CHECKSUM_NOTE,
    SOURCE_DISPLAY,
    PonderStatus,
    SourceKind,
    SourceRef,
)

#: Rendered where a record carries no provenance block at all.
NO_SOURCE_RECORDED = f"Source: not recorded; {LEGACY_CHECKSUM_NOTE}"

#: Introduces the two labels of a mixed block.
MIXED_BLOCK_NOTE = "This block mixes AOP-Wiki text with text produced in Ponder."

#: What every AOP-Wiki-derived label says it was read for.
STRUCTURE_NOTE = "Structure (ids, titles, adjacency) read from AOP-Wiki"

#: The CSS class every HTML label carries, so one rule styles all of them.
LABEL_CLASS = "ponder-source-label"


def _ref_of(obj: Any) -> SourceRef | None:
    if isinstance(obj, SourceRef):
        return obj
    ref = getattr(obj, "source_ref", None)
    if isinstance(ref, SourceRef):
        return ref
    structure = getattr(obj, "structure", None)
    if structure is not None:
        ref = getattr(structure, "source_ref", None)
        if isinstance(ref, SourceRef):
            return ref
    return None


def source_clause(ref: SourceRef) -> str:
    """Source, release, checksum prefix and retrieval time, in that order."""
    parts = [SOURCE_DISPLAY.get(ref.source, ref.source.value)]
    release = ref.release_display()
    if release:
        parts.append(release)
    if ref.source.is_wiki_derived or ref.source is SourceKind.PONDER_FORK:
        # The checksum identifies the source FILE. Content drafted in Ponder has
        # no source file, so the "not recorded" sentence would be read as a gap
        # in provenance where there is nothing to record.
        parts.append(ref.checksum_display())
        parts.append(ref.retrieved_display())
    elif ref.source is SourceKind.STUB:
        parts.append("no structure was resolved; this record cannot be exported")
    if ref.derived_from:
        parts.append(f"derived from AOP-Wiki {ref.derived_from}")
    return "Source: " + ", ".join(parts)


def status_clauses(ref: SourceRef) -> tuple[str, str]:
    """The two statuses, separately. They are never joined into one string."""
    return ref.wiki_status.label(ref.release_date), ref.ponder_status.label()


def label_text(obj: Any, *, field: str = "") -> str:
    """The whole label for one field or block, as plain text.

    ``obj`` may be a :class:`SourceRef`, anything carrying ``source_ref``, or
    anything whose ``structure`` carries one. ``None`` and a record with no
    block render :data:`NO_SOURCE_RECORDED`, which is what a legacy row shows.
    """
    ref = _ref_of(obj)
    head = f"{field} — " if field else ""
    if ref is None:
        return (head + NO_SOURCE_RECORDED + "; "
                + PonderStatus(drafted_by="ingested").label())
    wiki, ponder = status_clauses(ref)
    clauses = [source_clause(ref)]
    if ref.source.is_wiki_derived:
        clauses.insert(0, STRUCTURE_NOTE)
    if ref.source.is_wiki_derived or ref.source is SourceKind.PONDER_FORK:
        clauses.append(wiki)
    clauses.append(ponder)
    return head + "; ".join(clauses)


def label_md(obj: Any, *, field: str = "", prefix: str = "") -> str:
    """One italic Markdown line. ``prefix`` lets a caller quote it in a table."""
    return f"{prefix}*{label_text(obj, field=field)}*"


def label_html(obj: Any, *, field: str = "", tag: str = "div") -> str:
    """One HTML element, carrying the facts as data attributes as well as text.

    The attributes let a reader's tooling read the provenance without parsing
    the sentence, which matters for an export someone else has to check.
    """
    ref = _ref_of(obj)
    attrs = {"class": LABEL_CLASS}
    if ref is not None:
        attrs.update({f"data-{k}": v for k, v in label_attrs(ref).items() if v})
    rendered = " ".join(f'{k}="{_html.escape(str(v), quote=True)}"'
                        for k, v in attrs.items())
    return (f"<{tag} {rendered}>{_html.escape(label_text(obj, field=field))}"
            f"</{tag}>")


def label_attrs(ref: SourceRef | None) -> dict[str, str]:
    """The label as machine-readable fields, for XML and JSON payloads."""
    if ref is None:
        return {"source": "not-recorded", "checksum": LEGACY_CHECKSUM_NOTE}
    wiki, ponder = status_clauses(ref)
    return {
        "source": ref.source.value,
        "release-date": ref.release_date,
        "checksum": ref.checksum_prefix() or LEGACY_CHECKSUM_NOTE,
        "retrieved-at": ref.retrieved_at.isoformat() if ref.retrieved_at else "",
        "platform-version": ref.platform_version,
        "derived-from": ref.derived_from,
        "wiki-status": wiki,
        "ponder-status": ponder,
    }


def block_label(refs: Sequence[Any], *, fields: Sequence[str] = (),
                has_wiki_text: bool = False) -> str:
    """The label for a block whose content came from more than one source.

    The mixed-block note is added only when AOP-Wiki free text is actually in
    the block (``has_wiki_text``); a block that merely carries wiki structure
    beside Ponder text gets the two labels without it.

    Each distinct source gets its own line, naming what it covers. Where the
    caller knows which field came from which source it passes ``fields``,
    positionally.
    """
    seen: list[tuple[str, SourceRef | None]] = []
    for i, obj in enumerate(refs):
        ref = _ref_of(obj)
        key = (ref.model_dump_json() if ref is not None else "none")
        if any(key == k for k, _ in seen):
            continue
        seen.append((key, ref))
    labels = []
    for i, (_, ref) in enumerate(seen):
        field = fields[i] if i < len(fields) else ""
        labels.append(label_text(ref, field=field))
    if len(labels) <= 1:
        return labels[0] if labels else NO_SOURCE_RECORDED
    joined = " | ".join(labels)
    return f"{MIXED_BLOCK_NOTE} {joined}" if has_wiki_text else joined


def block_label_md(refs: Sequence[Any], *, fields: Sequence[str] = ()) -> str:
    return f"*{block_label(refs, fields=fields)}*"


def block_label_html(refs: Sequence[Any], *, fields: Sequence[str] = (),
                     tag: str = "div") -> str:
    text = block_label(refs, fields=fields)
    return f'<{tag} class="{LABEL_CLASS}">{_html.escape(text)}</{tag}>'


__all__ = [
    "LABEL_CLASS", "MIXED_BLOCK_NOTE", "NO_SOURCE_RECORDED", "STRUCTURE_NOTE",
    "block_label",
    "block_label_html", "block_label_md", "label_attrs", "label_html",
    "label_md", "label_text", "source_clause", "status_clauses",
]
