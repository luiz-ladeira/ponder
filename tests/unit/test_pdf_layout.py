"""The exported PDF fits the page, carries one provenance line and calls no model.

The layout is checked on WeasyPrint's own page boxes, so no PDF parser is needed.
"""
from __future__ import annotations

import sys

import pytest

pytest.importorskip("weasyprint")

from weasyprint import HTML  # noqa: E402

from backend.synthesis.aopwiki_page import _paras, clean_text  # noqa: E402
from backend.synthesis.source_labels import STRUCTURE_NOTE  # noqa: E402
from backend.synthesis.workspace_export import report_html, report_pdf  # noqa: E402
from tests.unit.test_aopwiki_page import _record as _ker_record  # noqa: E402
from tests.unit.test_workspace_exports import _aop_record, _ke_record  # noqa: E402

CASES = {"ker": _ker_record, "ke": _ke_record, "aop": _aop_record}


def _walk(box):
    yield box
    for child in getattr(box, "children", None) or []:
        yield from _walk(child)


def _body_boxes(page):
    return [b for c in page._page_box.children if type(c).__name__ != "MarginBox"
            for b in _walk(c)]


def _margin_text(page) -> str:
    return " ".join(b.text for c in page._page_box.children
                    if type(c).__name__ == "MarginBox" for b in _walk(c) if hasattr(b, "text"))


@pytest.mark.parametrize("kind", CASES)
def test_nothing_runs_past_the_right_margin(kind):
    doc = HTML(string=report_html(kind, CASES[kind]())).render()
    assert 1 <= len(doc.pages) <= 30
    for page in doc.pages:
        root = page._page_box
        limit = root.content_box_x() + root.width
        assert round(root.margin_width()) == 794  # A4 at 96 dpi
        for b in _body_boxes(page):
            if hasattr(b, "text") and hasattr(b, "position_x"):
                assert b.position_x + b.width <= limit + 1, b.text


def test_long_unbroken_strings_wrap_in_ke_and_aop_pages():
    long = "https://example.org/" + "a1b2c3" * 40
    ke = _ke_record()
    ke.structure.stressors = [{"id": "9", "name": long}]
    ke.structure.components = [{"process": long, "object": "x", "action": "y"}]
    aop = _aop_record()
    aop.title = long
    for kind, record in (("ke", ke), ("aop", aop)):
        doc = HTML(string=report_html(kind, record)).render()
        for page in doc.pages:
            limit = page._page_box.content_box_x() + page._page_box.width
            for b in _body_boxes(page):
                if hasattr(b, "text") and hasattr(b, "position_x"):
                    assert b.position_x + b.width <= limit + 1, (kind, b.text)


@pytest.mark.parametrize("kind", CASES)
def test_the_pdf_has_a_clean_footer_and_one_provenance_banner(kind):
    record = CASES[kind]()
    assert report_pdf(kind, record)[:5] == b"%PDF-"
    html = report_html(kind, record)
    assert "Submission proposal" not in html
    doc = HTML(string=html).render()
    footer = _margin_text(doc.pages[-1])
    assert "Ponder proposal" not in footer
    assert "Ponder draft, not an AOP-Wiki record" in footer
    assert f"page {len(doc.pages)} of {len(doc.pages)}" in footer
    shown = " ".join(b.text for p in doc.pages for b in _body_boxes(p) if hasattr(b, "text"))
    assert shown.count(STRUCTURE_NOTE) <= 2


def test_the_pdf_path_calls_no_model(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    for module in ("anthropic", "openai"):
        monkeypatch.setitem(sys.modules, module, None)  # any import now raises
    assert report_pdf("ker", _ker_record())[:5] == b"%PDF-"


def test_pills_have_no_outline_and_bootstrap_print_width_is_undone():
    from backend.synthesis.aopwiki_page import page_css
    css = page_css(_ker_record())
    assert ".badge{font-size:85%;font-weight:600;border:0" in css
    assert "min-width: 0 !important" in css


def test_hyphen_lines_become_a_list_and_entities_are_decoded():
    html = _paras("Evidence was collected deterministically from this run:\n- one\n\u00b7 two")
    assert "<ul><li>one</li><li>two</li></ul>" in html
    assert clean_text("A &lt;i&gt;Mus&lt;/i&gt; study &amp; more") == "A Mus study & more"
