"""The one place a download filename is built.

Ponder names what it exports. Before this module there were roughly fifteen
f-strings doing that, each in the route or renderer that happened to need a
name, and they did not agree: ``sample.zip`` for every AOP-Wiki ZIP (so a second
download silently became ``sample (1).zip``), ``KER-log-<uuid8>.txt``,
``aop_<id>_v<n>.zip``, ``ke_<id>_v<n>_proposal.zip``, ``KER-report-<uuid8>.txt``,
``KER-<id>-v<n>.txt``. Six grammars, none documented, and the reason there were
six is that there was nowhere to put the seventh except beside the others.

So: one grammar, one module, and ``docs/EXPORTS.md`` describing it. A new export
kind is added to :data:`EXPORT_KINDS` or it cannot be named at all —
:func:`export_filename` raises on a kind it does not know. That refusal is the
point. It is what stops a fifteenth f-string being added quietly.

The grammar
-----------

::

    ponder_<subject>_<kind>_v<version>_<stamp>.<ext>
    ponder_AOP-37_report_v3_20261214T1042Z.md

``<subject>``
    The thing assessed: ``AOP-37``, ``KER-31``, ``KE-100``. An identifier that
    is not an AOP-Wiki accession number — a locally authored entity
    (``PRU00007``, ``uker:<uuid>``) or a from-scratch AOP (``user:<uuid>``) —
    takes an ``x`` on its prefix (``KERx-PRU00007``, ``AOPx-a1b2c3d4``) so a
    reader of the file name cannot mistake a Ponder identifier for a wiki one.

``<kind>``
    What the file is, from the closed vocabulary in :data:`EXPORT_KINDS`.

``<version>``
    The record's own version, so two assessments of the same relationship do
    not collide.

``<stamp>``
    ``YYYYMMDDTHHMMZ``, taken from the record's ``last_recomputed_at`` and
    falling back to ``created_at``. **Never** ``datetime.now()``. This is the
    one decision in the module that earns its keep: downloading an unchanged
    record twice produces the same file name twice, so a reader can tell "the
    same export" from "a different export" by its name alone. The cost is
    stated rather than hidden: re-assessing a record changes every one of its
    export names, so a user who re-downloads after a recompute gets a second
    file beside the first rather than an overwrite. That is correct — it is a
    different artefact — and ``docs/EXPORTS.md`` says so.

Safety is this module's job too. Every component is NFKD-folded to ASCII and
collapsed to ``[A-Za-z0-9-]``, so no name can carry a character Windows forbids
(``: \\ / * ? " < > |``) or a path separator. No name can form a reserved device
name either, because every name begins ``ponder_``.

OWNER DECISION, OPEN. :data:`ZERO_PAD_NUMERIC_IDS` is ``False`` — the default
writes ``AOP-37``, the same way every page and AOP-Wiki itself writes it. Set it
to ``True`` and the same export becomes ``AOP-0037``, which makes a folder of
exports sort in numeric order but writes the identifier differently from every
other surface. Both forms are documented in ``docs/EXPORTS.md``; the question is
in the owner's queue and is deliberately one constant rather than a scattering
of ``zfill`` calls, so flipping it is a one-line change with no call-site edits.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone

#: Numeric identifiers unpadded (``AOP-37``) or zero-padded (``AOP-0037``).
#: See the module docstring: this is an open owner decision and the whole of its
#: implementation.
ZERO_PAD_NUMERIC_IDS = False

#: Width used when :data:`ZERO_PAD_NUMERIC_IDS` is on. Four digits covers every
#: AOP, KE and KER accession AOP-Wiki has issued, with room to spare.
NUMERIC_ID_WIDTH = 4

#: ``YYYYMMDDTHHMMZ``. Minutes, not seconds: two recomputes a minute apart are a
#: pathological case, two on the same day are not, and a date alone would make
#: them share a name.
STAMP_FORMAT = "%Y%m%dT%H%MZ"

#: Caps. The subject is the only unbounded component (a from-scratch AOP id is a
#: uuid), and 120 characters leaves room for a long download directory on a
#: filesystem with a 255-byte path limit.
SUBJECT_MAX = 48
NAME_MAX = 120

#: Reserved for other work, declared here so that work does not have to edit
#: this module to name its files. ``pathway`` and ``ker-graph`` are the figures
#: the visualisation lane exports; ``prisma`` is the study-selection flow. None
#: of the three is produced by any caller of this module today.
RESERVED_KINDS = frozenset({"pathway", "ker-graph", "prisma"})

#: The closed vocabulary. Anything outside it is not a nameable export.
EXPORT_KINDS = frozenset({
    "handbook-assessment",  # the Handbook §4A–4G account
    "summary-rollup",       # the KER confidence summary, outside the Handbook
    "report",               # the Markdown or plain-text assessment
    "page",                 # the styled HTML page
    "workspace",            # the workspace ZIP: report, PDF, log and README
    "aopwiki-xml",          # the AOP-Wiki XML rendition
    "origins",              # origins.csv on its own
    "provenance",           # PROVENANCE.txt on its own
    "prov",                 # the PROV-O JSON-LD sidecar
    "readme",               # the bundle README on its own
    "session-log",          # the run's session log
    "job-log",              # a failed job's log, the one name no record can give
}) | RESERVED_KINDS

#: Which kinds each record type can actually produce, for :func:`names_for`.
#: Deliberately not "all of them": a payload that advertises a name for a file
#: no route serves is a promise the API does not keep.
_KINDS_BY_SUBJECT = {
    "AOP": ("report", "page", "workspace", "aopwiki-xml",
            "handbook-assessment", "summary-rollup"),
    "KER": ("report", "page", "workspace", "aopwiki-xml", "session-log", "prov"),
    "KE": ("report", "page", "workspace", "aopwiki-xml", "prov"),
}

#: Extension per kind, so a caller does not have to remember that ``proposal``
#: is a ZIP and ``prov`` is JSON-LD.
_EXT_BY_KIND = {
    "handbook-assessment": "md",
    "summary-rollup": "md",
    "report": "md",
    "page": "html",
    "workspace": "zip",
    "aopwiki-xml": "xml",
    "origins": "csv",
    "provenance": "txt",
    "prov": "jsonld",
    "readme": "md",
    "session-log": "txt",
    "job-log": "txt",
    "pathway": "svg",
    "ker-graph": "png",
    "prisma": "svg",
}

_UNSAFE = re.compile(r"[^A-Za-z0-9]+")
_DIGITS = re.compile(r"^[0-9]+$")


def _slug(value: object, *, cap: int = SUBJECT_MAX) -> str:
    """ASCII, hyphen-collapsed, capped. The only thing that touches a raw id."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = text.encode("ascii", "ignore").decode("ascii")
    text = _UNSAFE.sub("-", text).strip("-")
    return text[:cap].strip("-")


def _subject_prefix(record) -> tuple[str, object] | tuple[None, None]:
    """``('AOP', '37')`` and friends, from whichever id field the record has.

    Duck-typed rather than isinstance-checked so this module imports no model
    and the models do not import it: a naming convention that can only be
    applied to a type it has imported is a naming convention with a dependency
    cycle waiting in it.
    """
    for attr, prefix in (("aop_id", "AOP"), ("ker_id", "KER"), ("ke_id", "KE")):
        value = getattr(record, attr, None)
        if value not in (None, ""):
            return prefix, value
    return None, None


def subject_of(record) -> str:
    """The ``<subject>`` component: what this export is *about*.

    A bare accession number keeps the prefix every page uses (``KER-31``). An
    identifier Ponder minted itself takes an ``x`` (``KERx-PRU00007``), because
    the file name is often the only thing a reader keeps, and a Ponder
    identifier read as a wiki accession is a citation to something that does not
    exist. A record with no identifier at all — only possible for a stub — falls
    back to the evaluation's own uuid prefix, stated rather than silent.
    """
    prefix, raw = _subject_prefix(record)
    if prefix is None:
        return "record-" + _slug(str(getattr(record, "id", "") or "unknown")[:8])
    text = str(raw).strip()
    if _DIGITS.match(text):
        number = text.zfill(NUMERIC_ID_WIDTH) if ZERO_PAD_NUMERIC_IDS else text
        return f"{prefix}-{number}"
    # Already written as its own accession, e.g. "AOP 37" or "KER-31".
    bare = _slug(text)
    head = bare.upper().replace("-", "")
    if head.startswith(prefix) and _DIGITS.match(head[len(prefix):] or "x"):
        number = head[len(prefix):]
        if ZERO_PAD_NUMERIC_IDS:
            number = number.zfill(NUMERIC_ID_WIDTH)
        return f"{prefix}-{number}"
    slug = _slug(bare, cap=SUBJECT_MAX - len(prefix) - 2) or "unnamed"
    return f"{prefix}x-{slug}"


def _as_utc(value) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        # EvaluationRecord still defaults to datetime.utcnow(), which is naive
        # but is UTC; reading it as local time would move the stamp by hours.
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def stamp_of(record) -> str:
    """The content time: when the record last changed, not when it was asked for.

    ``last_recomputed_at`` first, ``created_at`` second. If a record carries
    neither — only a hand-built stub does — the stamp is ``undated`` rather than
    today's date, because a name that looks stamped but is not is worse than one
    that admits it has no stamp.
    """
    for attr in ("last_recomputed_at", "created_at"):
        moment = _as_utc(getattr(record, attr, None))
        if moment is not None:
            return moment.strftime(STAMP_FORMAT)
    return "undated"


def extension_for(kind: str) -> str:
    """The usual extension for a kind. Callers may override it."""
    _check_kind(kind)
    return _EXT_BY_KIND[kind]


def _check_kind(kind: str) -> None:
    if kind not in EXPORT_KINDS:
        raise ValueError(
            f"{kind!r} is not an export kind. The vocabulary is closed on "
            "purpose: add it to EXPORT_KINDS in backend/synthesis/export_names.py "
            "and document it in docs/EXPORTS.md, or the name cannot be built. "
            f"Known kinds: {', '.join(sorted(EXPORT_KINDS))}."
        )


def export_filename(record, kind: str, ext: str | None = None) -> str:
    """``ponder_<subject>_<kind>_v<version>_<stamp>.<ext>``, and nothing else.

    Pure: the same record and kind give the same string for as long as the
    record does not change. ``ext`` defaults to the kind's usual extension.
    """
    _check_kind(kind)
    suffix = (ext if ext is not None else _EXT_BY_KIND[kind]).lstrip(".").lower()
    suffix = _UNSAFE.sub("", suffix) or "txt"
    version = getattr(record, "version", None) or 1
    stem = f"ponder_{subject_of(record)}_{kind}_v{int(version)}_{stamp_of(record)}"
    budget = NAME_MAX - len(suffix) - 1
    if len(stem) > budget:
        stem = stem[:budget].rstrip("-_")
    return f"{stem}.{suffix}"


#: The design proposal called this ``export_name``; ``backend/api/app.py`` calls
#: it ``export_filename``. Both names are kept so neither caller has to change.
export_name = export_filename


def bundle_stem(record) -> str:
    """The stem a ZIP and its entries share: everything but the kind and the ext.

    A bundle is one artefact in several renditions, so its entries differ only
    in kind: ``ponder_KER-31_aopwiki-xml_v1_<stamp>.xml`` beside
    ``ponder_KER-31_report_v1_<stamp>.md``. Callers build each entry with
    :func:`export_filename` and use this only where a kindless stem is wanted.
    """
    version = getattr(record, "version", None) or 1
    return f"ponder_{subject_of(record)}_v{int(version)}_{stamp_of(record)}"


def content_disposition(record, kind: str, ext: str | None = None, *,
                        inline: bool = False) -> dict[str, str]:
    """The response header, as a dict a route can splat into ``headers=``.

    ``inline`` for a page a reader opens in a tab: the browser still shows it,
    and Save-as still offers the right name. ``attachment`` for everything else.
    """
    name = export_filename(record, kind, ext)
    disposition = "inline" if inline else "attachment"
    return {"Content-Disposition": f'{disposition}; filename="{name}"'}


def names_for(record) -> dict[str, str]:
    """Every name this record's exports will have, for an API payload.

    The server is authoritative for export names and the client only displays
    them. That is deliberate: the client cannot know ``last_recomputed_at`` to
    the minute without being told, and a client that builds its own name is how
    ``KER-report-<uuid8>.txt`` outlived the four grammars it was meant to
    replace.
    """
    prefix, _ = _subject_prefix(record)
    kinds = _KINDS_BY_SUBJECT.get(prefix or "", ("report",))
    return {kind.replace("-", "_"): export_filename(record, kind) for kind in kinds}


__all__ = [
    "EXPORT_KINDS", "NAME_MAX", "NUMERIC_ID_WIDTH", "RESERVED_KINDS",
    "STAMP_FORMAT", "SUBJECT_MAX", "ZERO_PAD_NUMERIC_IDS", "bundle_stem",
    "content_disposition", "export_filename", "export_name", "extension_for",
    "names_for", "stamp_of", "subject_of",
]
