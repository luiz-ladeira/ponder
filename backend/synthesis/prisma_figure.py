"""The study-selection flow, drawn once and rendered three ways.

Ponder stored every count needed to draw a PRISMA 2020 flow diagram and drew
none of them: the HTML report printed five unheaded count cards, the Markdown
report an eight-row table, and the screen five boxes in a row with no exclusion
arm. A reader could not see where the records went.

This module builds ONE flow model from ``record.prisma_counts`` and
``record.prisma_excluded`` — through ``prisma_compat``, so the key vocabulary,
the reader-facing phrases, the arm structure and the monotonicity guard are
shared with everything else that reads those counts — and renders it as

* an inline SVG figure for the HTML report, the print path and the PDF,
* a Markdown table for the Markdown report and any plain-text surface,
* a JSON-able dict for a screen renderer.

All three read the same model, so they cannot disagree about a number.

WHY THE SVG LOOKS HAND-LAID-OUT. The HTML report is rendered to PDF by
WeasyPrint (``backend/synthesis/pdf.py:139``), version 70.0 here. WeasyPrint has
its own SVG renderer, and it was probed rather than assumed: an inline
``<svg>`` with ``<rect>``, ``<line>``, ``<path>``, ``<text>``/``<tspan dy>`` and
``stroke-dasharray`` renders (8 kB PDF, 63 text-showing operators, four
rectangles and a dash array in the content stream). What it does NOT do is lay
anything out for you — there is no ``foreignObject``, no CSS flexbox or grid
inside the SVG, and ``<text>`` does not wrap in any SVG renderer. So every
coordinate here is absolute, every label is pre-wrapped into ``<tspan>`` lines by
:func:`_wrap`, and every box height is computed from its line count. Arrowheads
are drawn as explicit ``<path>`` triangles rather than ``<marker>`` elements,
because a marker's placement is one more thing a renderer can decline to do and
the triangle costs four numbers.

THE FIGURE IS DELIBERATELY MONOTONE. Strokes ``#2b3136``, fills ``#fcfcfb`` and
``#f6f7f4``, one dash pattern for the non-funnel aside, no rating hues at all —
so it is legible in greyscale by construction and needs nothing from the colour
work elsewhere in the codebase.
"""

from __future__ import annotations

from html import escape

from backend.store.prisma_compat import (
    CANONICAL_FLOW,
    EXCLUSION_PHRASES,
    FLOW_PHRASES,
    PRISMA_SCHEMA_VERSION,
    canonical_counts,
    canonical_excluded,
    check_flow,
    derive_arms,
)

#: Where this account departs from a systematic review, stated on the figure
#: itself rather than in a document the reader of the figure will not open. Each
#: line is a fact about the pipeline, not a hedge: see docs/PRISMA.md for the
#: item-by-item assessment these six summarise.
DEPARTURES: tuple[str, ...] = (
    "One information source: Europe PMC, restricted to its open-access full-text subset. "
    "No second database, no registry, no citation chasing, no grey literature.",
    "No title/abstract screening. Every downloaded record was eligible for full-text "
    "retrieval; the corpus was bounded by Europe PMC relevance rank and two configured caps.",
    "The largest exclusion is a resource limit. Records beyond the per-arm result ceiling "
    "matched the search and were never examined, so they cannot be listed or characterised.",
    "A single non-independent reviewer. Extraction is one model pass with span verification; "
    "there is no second independent screener or extractor and no reconciliation step.",
    "No registered protocol. The search strategy is generated per run from the relationship "
    "being assessed, so there is no pre-specified strategy to register.",
    "No risk-of-bias instrument. Study type is recorded as a descriptor; it is not a "
    "SYRCLE, OHAT or ToxRTool judgement, and no reporting-bias assessment is made.",
)

#: Notes attached to individual boxes. Keyed by canonical stage key.
STAGE_NOTES: dict[str, str] = {
    "identified": (
        "Summed over the run's search arms. The query already contains the open-access, "
        "full-text, non-preprint, publication-type and date clauses, so no record below is "
        "excluded by those criteria. A record returned by two arms is counted once per arm "
        "here and removed once at the next box."
    ),
    "fulltext_queued": (
        "No relevance screening stands between this box and the one above it: the only "
        "records removed are those the publication-type filter excludes."
    ),
    "with_statement": (
        "A grounded statement is a claim carrying a verbatim quotation whose character span "
        "was checked against the stored full text."
    ),
}

#: The aside: evidence that did not come from this run's search.
_ASIDE_HEADING = "Evidence from another route \u2014 not from this run's search"
_ASIDE_NOTE = (
    "Reports reused from the statement bank: grounded and span-checked in an earlier "
    "assessment of a mechanistically similar relationship and matched to this one by "
    "similarity. This run never searched for, screened or fetched them, so they are in no "
    "box of the flow above."
)

# ── geometry ─────────────────────────────────────────────────────────────────
_W = 840
_GUTTER_X, _GUTTER_W = 8, 64
_BOX_X, _BOX_W = 84, 330
_ARM_X, _ARM_W = 456, 376
_PAD = 8
_FS = 9.5           # body font size, px
_LH = 12            # line height, px
_FS_SMALL = 8.0
_LH_SMALL = 10
_GAP = 26           # vertical gap between stage boxes (the arrow lives here)

_STROKE = "#2b3136"
_FILL_STAGE = "#fcfcfb"
_FILL_ARM = "#f6f7f4"
_FONT = "Helvetica, Arial, sans-serif"

#: PRISMA 2020 phase bands, as (label, first stage of the band).
_BANDS: tuple[tuple[str, str], ...] = (
    ("Identification", "identified"),
    ("Screening", "fulltext_queued"),
    ("Eligibility", "fulltext_attempted"),
    ("Included", "with_statement"),
)

# Approximate Helvetica advance widths as a fraction of the font size. SVG text
# does not wrap, so a width estimate is unavoidable; these are deliberately a
# little generous, because a label that wraps one line early is invisible and a
# label that overflows its box is the classic bug that ships unnoticed because it
# only shows in the PDF.
_NARROW = set("ijl.,:;'|!()[]/ ")
_WIDE = set("mwMW@%")
_UPPER = set("ABCDEFGHIJKLMNOPQRSTUVXYZ")


def _char_em(ch: str) -> float:
    if ch in _NARROW:
        return 0.30
    if ch in _WIDE:
        return 0.88
    if ch in _UPPER:
        return 0.70
    if ch.isdigit():
        return 0.58
    return 0.54


def _text_px(s: str, size: float) -> float:
    return sum(_char_em(c) for c in s) * size


#: Shrink every wrap target by this much before measuring. The advance widths
#: above are an estimate of Helvetica; the renderer may substitute a wider face
#: (DejaVu Sans, the usual Linux fallback, is about 6% wider), and a label that
#: overflows its box shows up only in the PDF, which is how this bug normally
#: ships unnoticed. A line that wraps one word early costs nothing.
_WRAP_SAFETY = 0.92


def _wrap(text: str, width_px: float, size: float = _FS) -> list[str]:
    """Break ``text`` into lines that fit ``width_px`` at ``size``.

    Long unbreakable words are allowed to overhang rather than being chopped: a
    truncated accession number is worse than a slightly wide line.
    """
    width_px = width_px * _WRAP_SAFETY
    words = str(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for word in words[1:]:
        trial = f"{cur} {word}"
        if _text_px(trial, size) <= width_px:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


# ── the model ────────────────────────────────────────────────────────────────

def flow_model(record) -> dict:
    """The one flow model every rendition reads.

    Shape::

        {"schema_version": int,
         "stages": [{"key", "label", "n", "note"}],
         "arms":   [{"from", "to", "lost", "items": [{"key","label","n","reason"}]}],
         "aside":  {"papers_reused_from_bank", "sources_cited", "heading", "note"},
         "departures": [str], "violations": [str], "caption": str, "alt": str}

    Derived, never stored: the record carries the counts, and a second persisted
    copy of a derivation is a thing that can go stale.
    """
    counts = canonical_counts(getattr(record, "prisma_counts", None))
    excluded = canonical_excluded(getattr(record, "prisma_excluded", None))
    reasons = dict(getattr(record, "prisma_exclusion_reasons", None) or {})

    stages = [
        {
            "key": key,
            "label": FLOW_PHRASES.get(key, key),
            "n": int(counts[key]),
            "note": STAGE_NOTES.get(key, ""),
        }
        for key in CANONICAL_FLOW
        if isinstance(counts.get(key), int)
    ]

    arms = []
    for arm in derive_arms(counts, excluded):
        arms.append({
            "from": arm["from"],
            "to": arm["to"],
            "lost": arm["lost"],
            "tiles": arm["tiles"],
            "items": [
                {
                    "key": item["key"],
                    "label": EXCLUSION_PHRASES.get(item["key"], item["key"]),
                    "n": item["n"],
                    "reason": reasons.get(item["key"], ""),
                }
                for item in arm["items"]
            ],
        })

    aside = {
        "papers_reused_from_bank": int(counts.get("papers_reused_from_bank", 0) or 0),
        "sources_cited": int(counts.get("sources_cited", 0) or 0),
        "total_statements": int(counts.get("total_statements", 0) or 0),
        "heading": _ASIDE_HEADING,
        "note": _ASIDE_NOTE,
    }

    # A transition whose recorded exclusions exceed the whole transition is an
    # accounting defect of the same family as a funnel that grows, so it is
    # reported through the same channel and lands in the same banner.
    violations = list(check_flow(counts))
    for arm in arms:
        if not arm["tiles"]:
            violations.append(
                f"the exclusions recorded between {arm['from']} and {arm['to']} "
                f"sum to {sum(i['n'] for i in arm['items'])}, more than the "
                f"{arm['lost']} records that transition lost."
            )

    model = {
        "schema_version": PRISMA_SCHEMA_VERSION,
        "stages": stages,
        "arms": arms,
        "aside": aside,
        "departures": list(DEPARTURES),
        "violations": violations,
        "caption": caption_text(record),
    }
    model["alt"] = _alt_from(model, record)
    return model


def caption_text(record) -> str:
    """One line identifying what was rendered and from which run."""
    ker = getattr(record, "ker_id", "?")
    version = getattr(record, "version", "?")
    snapshot = getattr(record, "aop_wiki_snapshot_version", "") or "unknown"
    stamp = getattr(record, "last_recomputed_at", None) or getattr(record, "created_at", None)
    when = ""
    if stamp is not None:
        try:
            when = stamp.strftime("%Y-%m-%d %H:%M UTC")
        except Exception:      # noqa: BLE001 — a stored string date must not break the figure
            when = str(stamp)
    fp = getattr(record, "run_fingerprint", None)
    fp_id = getattr(fp, "id", None) or getattr(fp, "fingerprint", None) or ""
    bits = [f"Study selection for KER {ker} v{version}",
            "counts are from this run only",
            f"AOP-Wiki snapshot {snapshot}"]
    if fp_id:
        bits.append(f"run {fp_id}")
    if when:
        bits.append(f"rendered {when}")
    return "Figure. " + " \u00b7 ".join(bits) + "."


def alt_text(record) -> str:
    """Alt text for the figure: the whole funnel as one sentence per stage."""
    return _alt_from(flow_model(record), record)


def _alt_from(model: dict, record) -> str:
    parts = ["PRISMA 2020-layout flow diagram of study selection."]
    arms_by_from = {a["from"]: a for a in model["arms"]}
    for stage in model["stages"]:
        parts.append(f"{stage['label']}: {stage['n']}.")
        arm = arms_by_from.get(stage["key"])
        if arm:
            for item in arm["items"]:
                parts.append(f"Excluded here \u2014 {item['label']}: {item['n']}.")
    aside = model["aside"]
    if aside["papers_reused_from_bank"]:
        parts.append(
            f"Outside the flow, reports reused from the statement bank: "
            f"{aside['papers_reused_from_bank']}."
        )
    if model["violations"]:
        parts.append("This flow is inconsistent: " + " ".join(model["violations"]))
    return " ".join(parts)


# ── SVG ──────────────────────────────────────────────────────────────────────

def _esc(s) -> str:
    """For ATTRIBUTE values: quotes must be entity-encoded."""
    return escape(str(s), quote=True)


def _esc_text(s) -> str:
    """For TEXT nodes: only ``&``, ``<`` and ``>`` are special.

    Kept separate from :func:`_esc` so that an apostrophe inside a label stays an
    apostrophe in the drawing. Encoding it as ``&#x27;`` is valid XML and renders
    identically, but it makes the SVG unreadable to anyone diffing it and makes a
    plain substring search over the output — which is how these labels are
    tested — fail for the wrong reason.
    """
    return escape(str(s), quote=False)


def _text_block(x: float, y: float, lines: list[str], *, size: float = _FS,
                lh: float = _LH, weight: str = "normal",
                fill: str = "#111418") -> tuple[str, float]:
    """A pre-wrapped text block. Returns (svg, y after the block)."""
    if not lines:
        return "", y
    spans = "".join(
        f'<tspan x="{x:.0f}" dy="{0 if i == 0 else lh:.0f}">{_esc_text(line)}</tspan>'
        for i, line in enumerate(lines)
    )
    svg = (
        f'<text x="{x:.0f}" y="{y + size:.0f}" font-family="{_FONT}" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'xml:space="preserve">{spans}</text>'
    )
    return svg, y + size + lh * (len(lines) - 1)


def _box(x: float, y: float, w: float, h: float, *, fill: str,
         dashed: bool = False) -> str:
    dash = ' stroke-dasharray="5 3"' if dashed else ""
    return (
        f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" rx="3" '
        f'fill="{fill}" stroke="{_STROKE}" stroke-width="1"{dash}/>'
    )


def _arrow_down(x: float, y0: float, y1: float, *, dashed: bool = False) -> str:
    dash = ' stroke-dasharray="5 3"' if dashed else ""
    head = (f'<path d="M {x - 4:.0f} {y1 - 7:.0f} L {x + 4:.0f} {y1 - 7:.0f} '
            f'L {x:.0f} {y1:.0f} Z" fill="{_STROKE}"/>')
    return (f'<line x1="{x:.0f}" y1="{y0:.0f}" x2="{x:.0f}" y2="{y1 - 6:.0f}" '
            f'stroke="{_STROKE}" stroke-width="1"{dash}/>' + head)


def _arrow_up(x: float, y0: float, y1: float, *, dashed: bool = False) -> str:
    """An arrow from y0 (lower) to y1 (upper)."""
    dash = ' stroke-dasharray="5 3"' if dashed else ""
    head = (f'<path d="M {x - 4:.0f} {y1 + 7:.0f} L {x + 4:.0f} {y1 + 7:.0f} '
            f'L {x:.0f} {y1:.0f} Z" fill="{_STROKE}"/>')
    return (f'<line x1="{x:.0f}" y1="{y0:.0f}" x2="{x:.0f}" y2="{y1 + 6:.0f}" '
            f'stroke="{_STROKE}" stroke-width="1"{dash}/>' + head)


def _arrow_right(y: float, x0: float, x1: float) -> str:
    head = (f'<path d="M {x1 - 7:.0f} {y - 4:.0f} L {x1 - 7:.0f} {y + 4:.0f} '
            f'L {x1:.0f} {y:.0f} Z" fill="{_STROKE}"/>')
    return (f'<line x1="{x0:.0f}" y1="{y:.0f}" x2="{x1 - 6:.0f}" y2="{y:.0f}" '
            f'stroke="{_STROKE}" stroke-width="1"/>' + head)


def render_svg(record) -> str:
    """The figure as a standalone inline SVG string.

    Safe to drop into an HTML document rendered by WeasyPrint, and safe to write
    to a ``.svg`` file in an export bundle: it carries no external asset, no
    script and no CSS layout.
    """
    model = flow_model(record)
    parts: list[str] = []
    y = 10.0

    # Violation banner. A funnel that grew must be visible in the figure and not
    # only in the server log — warn_flow_on_read already takes that position for
    # the stored record; this extends it to the thing a human actually looks at.
    if model["violations"]:
        lines = _wrap("This flow is inconsistent and is drawn as stored: "
                      + " ".join(model["violations"]), _W - 2 * _PAD - 16, _FS)
        h = 2 * _PAD + _LH * len(lines)
        parts.append(_box(_GUTTER_X, y, _W - 2 * _GUTTER_X, h, fill="#f1eeea"))
        block, _ = _text_block(_GUTTER_X + _PAD, y + _PAD, lines, weight="bold")
        parts.append(block)
        y += h + 14

    arms_by_from = {a["from"]: a for a in model["arms"]}
    band_at = {stage: label for label, stage in _BANDS}
    stage_boxes: list[tuple[dict, float, float]] = []   # (stage, top, height)

    for i, stage in enumerate(model["stages"]):
        if stage["key"] in band_at:
            block, y2 = _text_block(
                _GUTTER_X + 2, y, [band_at[stage["key"]]],
                size=_FS_SMALL, lh=_LH_SMALL, weight="bold", fill="#444a50")
            parts.append(block)
            y = y2 + 3

        label_lines = _wrap(stage["label"], _BOX_W - 2 * _PAD, _FS)
        count_lines = [f"n = {stage['n']}"]
        box_h = 2 * _PAD + _LH * (len(label_lines) + len(count_lines))
        arm = arms_by_from.get(stage["key"])

        # The arm box for the transition LEAVING this stage, sized first so the
        # row can be made tall enough for whichever of the two is taller.
        arm_svg = ""
        arm_h = 0.0
        if arm and i + 1 < len(model["stages"]):
            arm_lines: list[str] = [f"Removed at this step (n = {arm['lost']}):"]
            for item in arm["items"]:
                arm_lines += _wrap(f"\u2022 {item['label']} \u2014 n = {item['n']}",
                                   _ARM_W - 2 * _PAD, _FS)
            arm_h = 2 * _PAD + _LH * len(arm_lines)

        parts.append(_box(_BOX_X, y, _BOX_W, box_h, fill=_FILL_STAGE))
        block, yy = _text_block(_BOX_X + _PAD, y + _PAD, label_lines, weight="bold")
        parts.append(block)
        block, _ = _text_block(_BOX_X + _PAD, yy + 2, count_lines)
        parts.append(block)
        stage_boxes.append((stage, y, box_h))

        if arm_h:
            arm_top = y + max(0.0, (box_h - arm_h) / 2)
            parts.append(_box(_ARM_X, arm_top, _ARM_W, arm_h, fill=_FILL_ARM))
            arm_lines = [f"Removed at this step (n = {arm['lost']}):"]
            block, ay = _text_block(_ARM_X + _PAD, arm_top + _PAD, arm_lines,
                                    weight="bold")
            parts.append(block)
            for item in arm["items"]:
                item_lines = _wrap(f"\u2022 {item['label']} \u2014 n = {item['n']}",
                                   _ARM_W - 2 * _PAD, _FS)
                block, ay = _text_block(_ARM_X + _PAD, ay + 2, item_lines)
                parts.append(block)
            parts.append(_arrow_right(y + box_h / 2, _BOX_X + _BOX_W, _ARM_X))

        row_h = max(box_h, arm_h or 0.0)
        if i + 1 < len(model["stages"]):
            parts.append(_arrow_down(_BOX_X + _BOX_W / 2, y + row_h,
                                     y + row_h + _GAP))
        y += row_h + _GAP

    # The bank aside: below the Included box, dashed, joined to it by a dashed
    # arrow pointing up. Dashed and outside the column because these reports are
    # in no box of the funnel; drawn at all because they are in the evidence base
    # and hiding them would be the dishonest option.
    aside = model["aside"]
    if aside["papers_reused_from_bank"] or aside["sources_cited"]:
        y += 4
        _aside_w = (_ARM_X + _ARM_W) - _BOX_X
        heading = _wrap(aside["heading"], _aside_w - 2 * _PAD, _FS)
        body = _wrap(aside["note"], _aside_w - 2 * _PAD, _FS)
        figures = [
            f"\u2022 Reports reused from the statement bank \u2014 n = "
            f"{aside['papers_reused_from_bank']}",
            f"\u2022 Reports cited in total, both routes \u2014 n = {aside['sources_cited']}",
            f"\u2022 Grounded statements in the evidence base \u2014 n = "
            f"{aside['total_statements']}",
        ]
        fig_lines: list[str] = []
        for f in figures:
            fig_lines += _wrap(f, _aside_w - 2 * _PAD, _FS)
        h = 2 * _PAD + _LH * (len(heading) + len(body) + len(fig_lines)) + 8
        if stage_boxes:
            last_stage, last_top, last_h = stage_boxes[-1]
            parts.append(_arrow_up(_BOX_X + _BOX_W / 2, y, last_top + last_h,
                                   dashed=True))
        parts.append(_box(_BOX_X, y, _aside_w, h, fill=_FILL_ARM, dashed=True))
        block, ay = _text_block(_BOX_X + _PAD, y + _PAD, heading, weight="bold")
        parts.append(block)
        block, ay = _text_block(_BOX_X + _PAD, ay + 2, fig_lines)
        parts.append(block)
        block, _ = _text_block(_BOX_X + _PAD, ay + 4, body,
                               size=_FS_SMALL, lh=_LH_SMALL, fill="#3a4046")
        parts.append(block)
        y += h + 18

    # Notes on individual boxes.
    notes = [(s["label"], s["note"]) for s in model["stages"] if s["note"]]
    if notes:
        block, y = _text_block(_GUTTER_X, y, ["Notes on the boxes"],
                               size=_FS_SMALL, lh=_LH_SMALL, weight="bold",
                               fill="#444a50")
        y += 4
        for label, note in notes:
            lines = _wrap(f"{label}: {note}", _W - 2 * _GUTTER_X, _FS_SMALL)
            block, y = _text_block(_GUTTER_X, y, lines, size=_FS_SMALL,
                                   lh=_LH_SMALL, fill="#3a4046")
            parts.append(block)
            y += 6
        y += 8

    # The departures. On the figure, because the figure is what gets circulated.
    block, y = _text_block(
        _GUTTER_X, y,
        _wrap("What this is not: Ponder keeps PRISMA-informed records of one "
              "search over one database. It is not a systematic review.",
              _W - 2 * _GUTTER_X, _FS_SMALL),
        size=_FS_SMALL, lh=_LH_SMALL, weight="bold", fill="#444a50")
    parts.append(block)
    y += 6
    for dep in model["departures"]:
        lines = _wrap("\u2022 " + dep, _W - 2 * _GUTTER_X, _FS_SMALL)
        block, y = _text_block(_GUTTER_X, y, lines, size=_FS_SMALL,
                               lh=_LH_SMALL, fill="#3a4046")
        parts.append(block)
        y += 4
    y += 8

    cap_lines = _wrap(model["caption"], _W - 2 * _GUTTER_X, _FS_SMALL)
    block, y = _text_block(_GUTTER_X, y, cap_lines, size=_FS_SMALL,
                           lh=_LH_SMALL, fill="#3a4046")
    parts.append(block)
    height = y + 12

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_W} {height:.0f}" '
        f'width="{_W}" height="{height:.0f}" role="img" '
        f'aria-label="{_esc(model["alt"])}">'
        f'<title>{_esc_text("Study selection flow")}</title>'
        f'<desc>{_esc_text(model["alt"])}</desc>'
        f'<rect x="0" y="0" width="{_W}" height="{height:.0f}" fill="#ffffff"/>'
        + "".join(parts) +
        "</svg>"
    )


def render_figure_html(record, *, heading: str = "Study selection") -> str:
    """The figure wrapped for the HTML report (and therefore the PDF).

    ``break-inside: avoid`` is set inline rather than in a stylesheet so the rule
    travels with the figure into any page that embeds it.
    """
    model = flow_model(record)
    svg = render_svg(record)
    return (
        '<figure style="margin:1.4rem 0;break-inside:avoid;page-break-inside:avoid">'
        f'<h2 style="font-size:1.05rem;margin:0 0 .5rem">{_esc(heading)}</h2>'
        '<p style="font-size:.8rem;color:#475569;margin:0 0 .6rem">'
        'Drawn in the PRISMA 2020 flow-diagram layout so that every record is '
        'accounted for. Ponder is not a systematic review; the departures are '
        'listed on the figure.</p>'
        f'<div style="max-width:100%;overflow:hidden">{svg}</div>'
        f'<figcaption style="font-size:.72rem;color:#64748b;margin-top:.4rem">'
        f'{_esc(model["caption"])}</figcaption>'
        '</figure>'
    )


# ── Markdown / text ──────────────────────────────────────────────────────────

def render_table_md(record) -> list[str]:
    """The same flow as a Markdown table, for the Markdown report.

    Returns a list of lines (the report builder works in lines). The table is the
    figure's content, not a summary of it: one row per stage, one row per
    exclusion arm beneath the stage it leaves, phrases rather than dict keys, and
    the same aside, departures and caption the SVG carries.
    """
    model = flow_model(record)
    if not model["stages"]:
        return []

    lines: list[str] = [
        "## Study selection (PRISMA 2020 flow-diagram layout)",
        "",
        "Ponder is not a systematic review. This table uses the PRISMA 2020 layout "
        "so that every record retrieved is accounted for; the departures are listed "
        "beneath it.",
        "",
        "| Stage | n | Removed at this step | n |",
        "|---|---:|---|---:|",
    ]
    arms_by_from = {a["from"]: a for a in model["arms"]}
    for stage in model["stages"]:
        lines.append(f"| **{stage['label']}** | **{stage['n']}** | | |")
        arm = arms_by_from.get(stage["key"])
        if arm:
            for item in arm["items"]:
                lines.append(f"| | | {item['label']} | {item['n']}  |")
    lines.append("")

    aside = model["aside"]
    lines += [
        f"**{aside['heading']}**",
        "",
        f"- Reports reused from the statement bank: {aside['papers_reused_from_bank']}",
        f"- Reports cited in total, both routes: {aside['sources_cited']}",
        f"- Grounded statements in the evidence base: {aside['total_statements']}",
        "",
        aside["note"],
        "",
    ]

    reasons_seen: list[tuple[str, str]] = []
    for arm in model["arms"]:
        for item in arm["items"]:
            if item["reason"] and (item["label"], item["reason"]) not in reasons_seen:
                reasons_seen.append((item["label"], item["reason"]))
    if reasons_seen:
        lines += ["**Why each step removed what it removed**", ""]
        lines += [f"- *{label}* — {reason}" for label, reason in reasons_seen]
        lines.append("")

    notes = [(s["label"], s["note"]) for s in model["stages"] if s["note"]]
    if notes:
        lines += ["**Notes on the boxes**", ""]
        lines += [f"- *{label}* — {note}" for label, note in notes]
        lines.append("")

    lines += [
        "**What this is not.** Ponder keeps PRISMA-informed records of one search "
        "over one database. It is not a systematic review, for these reasons:",
        "",
    ]
    lines += [f"- {dep}" for dep in model["departures"]]
    lines += ["", f"*{model['caption']}*", ""]

    if model["violations"]:
        lines += [
            "**This flow is inconsistent and is reported as stored.** "
            + " ".join(model["violations"]),
            "",
        ]
    return lines
