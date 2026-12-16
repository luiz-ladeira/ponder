"""The PRISMA surface: does the figure draw the funnel, and does it tell the truth?

Three things are under test here, in rising order of how much they matter.

1. The figure renders, in both renditions, from the stored counts, and survives
   WeasyPrint (which is how the report becomes a PDF).
2. The arms TILE. Every exclusion arm plus its downstream box equals its upstream
   box. They did not before: ``not_screened_for_fulltext`` was computed across two
   transitions and double-counted anything the publication-type filter had already
   removed. ``test_runs/KER31_r1_record.json`` is the archived evidence.
3. The ceiling arm is not described as an eligibility exclusion. This is the
   regression for the single most misleading sentence on the PRISMA surface: 4278
   of 4429 records (96.6%) on ``test_runs/KER302_r1_record.json`` sat in a box
   labelled "Excluded by Europe PMC OA + 15-year date filter" when the OA and date
   clauses were inside the query that produced the 4429.
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

import pytest

from backend.models import (
    EvaluationRecord, GroundedStatement, KERDetailLevel, KERStructure,
    KeyEventStructure, PassageSpan,
)
from backend.store.prisma_compat import (
    CANONICAL_FLOW, EXCLUSION_PHRASES, canonical_counts, canonical_excluded,
    check_flow, derive_arms,
)
from backend.synthesis.prisma import populate_prisma_counts
from backend.synthesis.prisma_figure import (
    flow_model, render_figure_html, render_svg, render_table_md,
)

REPO = Path(__file__).resolve().parents[2]
ARCHIVED = sorted((REPO / "test_runs").glob("*_record.json"))


def _ke(i):
    return KeyEventStructure(id=i, title=f"KE {i}", short_name=i, description="")


def _record(**counts) -> EvaluationRecord:
    rec = EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="302", version=3,
        aop_wiki_snapshot_version="test-snapshot",
        ker_structure=KERStructure(id="ker1", upstream_ke_id="ke1",
                                   downstream_ke_id="ke2",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=_ke("ke1"), downstream_ke=_ke("ke2"),
    )
    rec.prisma_counts.update(counts)
    return rec


class _Art:
    def __init__(self, pmcid):
        self.pmcid = pmcid


def _stmt(rec, pmcid: str, origin: str, n: int) -> GroundedStatement:
    return GroundedStatement(
        id=f"s{n}", evaluation_id=rec.id,
        consideration_key="tbh_biological_plausibility",
        claim=f"claim {n}", supports=True, origin=origin,
        span=PassageSpan(pmcid=pmcid, section_xpath="body/sec[1]/p[1]",
                         paragraph_index=0, char_start=0, char_end=10,
                         verbatim_quote="some quote"),
    )


def _full_record() -> EvaluationRecord:
    """Every canonical stage and every named exclusion arm populated."""
    rec = _record(
        identified=4429, duplicates_removed=36, after_date_oa_filter=151,
        fulltext_queued=148, fulltext_attempted=60, fulltext_404=3,
        fulltext_unrenderable=1, fulltext_retrieved=56, with_statement=47,
        total_statements=151, papers_reused_from_bank=4, sources_cited=50,
    )
    rec.prisma_excluded.update({"review_excluded": 3})
    rec.prisma_exclusion_reasons.update({
        "review_excluded": "Review / guideline / meta-analysis source excluded "
                           "by the pub-type filter (reviews not selected).",
        "not_retrieved_within_search_ceiling":
            "Not examined. These records matched the search ... but were never "
            "downloaded: the per-arm result ceiling (MAX_ARTICLES) stopped the walk.",
    })
    return rec


# ── 1. the figure exists and is complete ─────────────────────────────────────

def test_every_stage_and_every_exclusion_appears():
    rec = _full_record()
    model = flow_model(rec)
    svg = render_svg(rec)
    md = "\n".join(render_table_md(rec))

    assert [s["key"] for s in model["stages"]] == list(CANONICAL_FLOW)
    for stage in model["stages"]:
        assert stage["label"] in svg, stage["key"]
        assert stage["label"] in md, stage["key"]
        assert f"n = {stage['n']}" in svg

    # Every arm the record carries is drawn, under its phrase and with its count.
    drawn = {item["key"] for arm in model["arms"] for item in arm["items"]}
    assert {"duplicates_removed", "not_retrieved_within_search_ceiling",
            "review_excluded", "not_screened_for_fulltext",
            "fulltext_404", "fulltext_unrenderable",
            "no_grounded_statement"} <= drawn
    for key in drawn:
        assert EXCLUSION_PHRASES[key] in svg, key
        assert EXCLUSION_PHRASES[key] in md, key


def test_no_renderer_prints_a_raw_dict_key():
    """``by_date_oa_filter`` is not English and was printed at readers verbatim."""
    rec = _full_record()
    svg, md = render_svg(rec), "\n".join(render_table_md(rec))
    for raw in ("by_date_oa_filter", "not_screened_for_fulltext",
                "after_date_oa_filter", "with_statement", "fulltext_404"):
        assert raw not in svg, raw
        assert raw not in md, raw


# ── 2. the arms tile ─────────────────────────────────────────────────────────

def _assert_tiles(counts, excluded, label):
    c = canonical_counts(counts)
    for arm in derive_arms(counts, excluded):
        total = sum(i["n"] for i in arm["items"])
        assert total + c[arm["to"]] == c[arm["from"]], (
            f"{label}: {arm['from']}={c[arm['from']]} does not equal "
            f"{arm['to']}={c[arm['to']]} plus arms {arm['items']}"
        )


@pytest.mark.parametrize("path", ARCHIVED, ids=lambda p: p.stem)
def test_arms_tile_on_every_archived_record(path):
    """The 21 archived study records, under the canonical vocabulary."""
    d = json.loads(path.read_text(encoding="utf-8"))
    _assert_tiles(d.get("prisma_counts"), d.get("prisma_excluded"), path.stem)


def test_arms_tile_when_the_publication_type_filter_fires():
    """The case that did NOT tile before: a run that drops reviews.

    Stored on test_runs/KER31_r1_record.json as ``not_screened_for_fulltext=90``
    where the queue lost 88, because ``review_excluded=2`` was counted on both
    the filter arm and the retrieval-cap arm.
    """
    counts = {"identified": 11864, "after_date_oa_filter": 150,
              "fulltext_queued": 148, "fulltext_attempted": 60,
              "fulltext_retrieved": 60, "with_statement": 34}
    excluded = {"review_excluded": 2}
    _assert_tiles(counts, excluded, "synthetic review_excluded")
    arms = {a["to"]: a for a in derive_arms(counts, excluded)}
    cap_arm = arms["fulltext_attempted"]["items"]
    assert cap_arm == [{"key": "not_screened_for_fulltext", "n": 88}]


def test_a_named_arm_bigger_than_its_transition_is_reported_not_absorbed():
    """If the pipeline records more exclusions than the transition lost, say so.

    The number is NOT clamped to make the picture add up — altering a recorded
    count to fit a diagram is how accounting defects get hidden. The arm keeps
    the recorded value, ``tiles`` goes False, and the figure draws its banner.
    """
    counts = {"after_date_oa_filter": 150, "fulltext_queued": 148}
    excluded = {"review_excluded": 9}
    arm = derive_arms(counts, excluded)[0]
    assert arm["lost"] == 2
    assert arm["items"] == [{"key": "review_excluded", "n": 9}]
    assert arm["tiles"] is False

    rec = _record(**counts)
    rec.prisma_excluded.update(excluded)
    model = flow_model(rec)
    assert any("more than the 2 records" in v for v in model["violations"])
    assert "This flow is inconsistent" in render_svg(rec)


def test_populate_writes_arms_that_tile():
    rec = _record()
    rec.statements = [_stmt(rec, "PMC1", "epmc", 1), _stmt(rec, "PMC2", "epmc", 2)]
    populate_prisma_counts(rec, identified=900,
                           articles=[_Art(f"PMC{i}") for i in range(40)],
                           screened=12, fulltext_retrieved=9)
    _assert_tiles(rec.prisma_counts, rec.prisma_excluded, "freshly populated")


# ── 3. the ceiling arm tells the truth ───────────────────────────────────────

def test_the_ceiling_arm_is_not_called_an_eligibility_exclusion():
    rec = _full_record()
    svg = render_svg(rec)
    md = "\n".join(render_table_md(rec))
    model = flow_model(rec)

    phrase = EXCLUSION_PHRASES["not_retrieved_within_search_ceiling"]
    assert "never downloaded" in phrase and "result ceiling" in phrase
    for surface in (svg, md, json.dumps(model)):
        assert phrase in surface
        assert "Excluded by Europe PMC OA" not in surface
        assert "date filter" not in surface


def test_the_stored_reason_says_resource_limit_not_eligibility():
    rec = _record()
    populate_prisma_counts(rec, identified=4429,
                           articles=[_Art(f"PMC{i}") for i in range(151)],
                           screened=60, fulltext_retrieved=60)
    reason = rec.prisma_exclusion_reasons["not_retrieved_within_search_ceiling"]
    assert "resource limit, not an eligibility criterion" in reason
    assert "never downloaded" in reason
    assert "date filter" not in reason
    assert "by_date_oa_filter" not in rec.prisma_excluded


def test_the_old_key_still_renders_from_a_stored_record():
    """A record written before the rename must keep rendering, unrewritten."""
    rec = _record(identified=4429, after_date_oa_filter=151,
                  fulltext_retrieved=60, with_statement=47)
    rec.prisma_excluded.update({"by_date_oa_filter": 4278})
    assert canonical_excluded(rec.prisma_excluded)["not_retrieved_within_search_ceiling"] == 4278
    svg = render_svg(rec)
    assert EXCLUSION_PHRASES["not_retrieved_within_search_ceiling"] in svg
    assert "4278" in svg


# ── the bank aside, outside the flow ─────────────────────────────────────────

def test_bank_papers_are_rendered_outside_the_flow():
    rec = _full_record()
    svg = render_svg(rec)
    model = flow_model(rec)

    assert model["aside"]["papers_reused_from_bank"] == 4
    assert "not from this run's search" in svg
    # Drawn with the dash pattern, i.e. not a box of the funnel.
    assert 'stroke-dasharray' in svg
    # And in no stage box.
    assert "papers_reused_from_bank" not in [s["key"] for s in model["stages"]]
    for arm in model["arms"]:
        for item in arm["items"]:
            assert item["key"] != "papers_reused_from_bank"


def test_sources_cited_is_the_union_of_both_routes():
    """Two epmc statements and two bank statements sharing one pmcid.

    ``sources_cited`` is neither ``with_statement`` (2) nor
    ``with_statement + papers_reused_from_bank`` (4): the sets overlap on PMC1,
    and the reference list has three entries.
    """
    rec = _record()
    rec.statements = [
        _stmt(rec, "PMC1", "epmc", 1), _stmt(rec, "PMC2", "epmc", 2),
        _stmt(rec, "PMC1", "bank", 3), _stmt(rec, "PMC9", "bank", 4),
    ]
    populate_prisma_counts(rec, identified=100,
                           articles=[_Art(f"PMC{i}") for i in range(10)],
                           screened=4, fulltext_retrieved=3)
    pc = rec.prisma_counts
    assert pc["with_statement"] == 2
    assert pc["papers_reused_from_bank"] == 2
    assert pc["sources_cited"] == 3
    assert pc["sources_cited"] != pc["with_statement"]
    assert pc["sources_cited"] != pc["with_statement"] + pc["papers_reused_from_bank"]
    assert len({s.span.pmcid for s in rec.statements}) == pc["sources_cited"]


# ── a funnel that grew is loud ───────────────────────────────────────────────

def test_a_broken_funnel_renders_a_banner():
    rec = _record(identified=10, after_date_oa_filter=50, fulltext_retrieved=5,
                  with_statement=2)
    assert check_flow(rec.prisma_counts)          # precondition
    model = flow_model(rec)
    assert model["violations"]
    svg = render_svg(rec)
    assert "This flow is inconsistent" in svg
    assert "after_date_oa_filter=50 exceeds identified=10" in svg
    assert "This flow is inconsistent" in "\n".join(render_table_md(rec))


# ── WeasyPrint ───────────────────────────────────────────────────────────────

def test_svg_is_weasyprint_safe():
    svg = render_svg(_full_record())
    # WeasyPrint's SVG renderer lays nothing out: no HTML-in-SVG, no CSS layout.
    assert "foreignObject" not in svg
    assert "display:flex" not in svg and "display:grid" not in svg
    assert "<script" not in svg and "<style" not in svg
    # Nothing is fetched at render time.
    assert "http://" not in svg.replace("http://www.w3.org/2000/svg", "")
    assert re.search(r'viewBox="0 0 \d+ \d+"', svg)
    # Every text element is absolutely positioned, because SVG text does not flow.
    for text_el in re.findall(r"<text [^>]*>", svg):
        assert ' x="' in text_el and ' y="' in text_el
    for tspan in re.findall(r"<tspan [^>]*>", svg):
        assert ' x="' in tspan and ' dy="' in tspan
    # Accessible: role, title and desc carrying the alt text.
    assert 'role="img"' in svg and "<title>" in svg and "<desc>" in svg


def test_nothing_overflows_its_box():
    """Pre-wrapped text must fit the box it is drawn in, and boxes must not overlap.

    SVG text does not wrap, so a label too wide for its box silently runs over
    the border — and it does so in the PDF, where nobody looks until the figure
    is already circulated. The width estimate used here is the renderer's own
    (``prisma_figure._text_px``), so this does not prove the metrics are right
    for the substituted font; what it does prove is that no label was wrapped to
    a width other than the width of the box it ends up in, which is the mistake
    that actually happens. ``_WRAP_SAFETY`` leaves the margin for the rest.
    """
    from backend.synthesis import prisma_figure as pf

    svg = render_svg(_full_record())
    rects = [tuple(float(v) for v in m) for m in re.findall(
        r'<rect x="(-?[\d.]+)" y="(-?[\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)]
    boxes = [r for r in rects if not (r[0] == 0.0 and r[1] == 0.0)]
    assert boxes

    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            overlap = (a[0] < b[0] + b[2] and b[0] < a[0] + a[2]
                       and a[1] < b[1] + b[3] and b[1] < a[1] + a[3])
            assert not overlap, f"boxes overlap: {a} {b}"

    width = float(re.search(r'viewBox="0 0 (\d+)', svg).group(1))
    for block in re.findall(r"<text ([^>]*)>(.*?)</text>", svg, re.S):
        attrs, body = block
        size = float(re.search(r'font-size="([\d.]+)"', attrs).group(1))
        y = float(re.search(r'y="(-?[\d.]+)"', attrs).group(1))
        for x_s, dy_s, line in re.findall(
                r'<tspan x="(-?[\d.]+)" dy="(-?[\d.]+)">(.*?)</tspan>', body):
            x, y = float(x_s), y + float(dy_s)
            end = x + pf._text_px(line, size)
            assert end <= width + 1, f"{line!r} runs past the canvas"
            for bx, by, bw, bh in boxes:
                if bx <= x <= bx + bw and by <= y <= by + bh:
                    assert end <= bx + bw, (
                        f"{line!r} overflows the box at x={bx} w={bw}")


def test_the_pdf_path_renders():
    weasyprint = pytest.importorskip(
        "weasyprint", reason="WeasyPrint needs Pango/Cairo; see backend/synthesis/pdf.py")
    html = ("<html><head><style>@page{size:A4;margin:14mm}</style></head><body>"
            + render_figure_html(_full_record()) + "</body></html>")
    pdf = weasyprint.HTML(string=html).write_pdf()
    assert pdf[:5] == b"%PDF-"
    assert len(pdf) > 4000


def test_figure_html_avoids_a_page_break_through_the_figure():
    html = render_figure_html(_full_record())
    assert "break-inside:avoid" in html and "page-break-inside:avoid" in html
    assert html.count("<svg") == 1


# ── the claim the product makes ──────────────────────────────────────────────

def test_the_figure_states_what_it_is_not():
    svg = render_svg(_full_record())
    assert "not a systematic review" in svg
    md = "\n".join(render_table_md(_full_record()))
    assert "not a systematic review" in md
    for departure in ("No title/abstract screening", "No registered protocol",
                      "No risk-of-bias instrument", "single non-independent reviewer"):
        assert departure.lower() in svg.lower(), departure


def test_the_markdown_report_no_longer_claims_a_systematic_review():
    from backend.synthesis.report import render_report

    rec = _full_record()
    md = render_report(rec)
    assert "Systematic Review (PRISMA) Flow" not in md
    assert "Study selection (PRISMA 2020 flow-diagram layout)" in md
    assert "Ponder is not a systematic review" in md


def test_the_caption_identifies_the_run():
    rec = _full_record()
    caption = flow_model(rec)["caption"]
    assert "KER 302" in caption and "v3" in caption
    assert "test-snapshot" in caption
    assert "counts are from this run only" in caption
    assert caption in render_svg(rec)


# ── the conformance document ─────────────────────────────────────────────────

PRISMA_DOC = REPO / "docs" / "PRISMA.md"


def test_the_conformance_document_covers_every_item():
    """27 PRISMA 2020 items (42 with sub-items) and 16 PRISMA-S items, each with
    a verdict. A conformance claim with a missing item is not a conformance claim."""
    text = PRISMA_DOC.read_text(encoding="utf-8")
    expected_2020 = (
        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10a", "10b", "11", "12"]
        + ["13a", "13b", "13c", "13d", "13e", "13f", "14", "15", "16a", "16b"]
        + ["17", "18", "19", "20a", "20b", "20c", "20d", "21", "22"]
        + ["23a", "23b", "23c", "23d", "24a", "24b", "24c", "25", "26", "27"]
    )
    assert len(expected_2020) == 42
    for item in expected_2020:
        assert re.search(rf"^\| {re.escape(item)} \| ", text, re.M), f"PRISMA 2020 item {item}"
    for n in range(1, 17):
        assert re.search(rf"^\| S{n} \| ", text, re.M), f"PRISMA-S item S{n}"


def test_the_conformance_document_states_the_verdict_plainly():
    text = PRISMA_DOC.read_text(encoding="utf-8")
    assert "Ponder is not a systematic review" in text
    assert "PRISMA-informed record-keeping over one database" in text
    for absence in ("no registered protocol", "no screening",
                    "no dual independent review", "one information source",
                    "no risk-of-bias instrument"):
        assert absence in text, absence
    # The measured defect and its numbers, so the document can be checked.
    assert "4429" in text and "4278" in text and "96.6%" in text


def test_the_conformance_document_carries_the_replacement_strings():
    """The handoff surfaces this cluster does not own must be copyable verbatim."""
    text = PRISMA_DOC.read_text(encoding="utf-8")
    for surface in ("EvaluationPanel.tsx:1639", "app.py:1669", "app.py:2050",
                    "app.py:2258", "AboutPanel.tsx:119", "AboutPanel.tsx:167"):
        assert surface in text, surface
    assert "Search and screening for this run" in text
    assert "9. Study selection" in text
