"""Issues #48, #87, #88: the app shows no Handbook section marks and no Handbook name.

A section mark is a section sign followed by a digit or letter ("§4A", "§3G-ii").
This test scans the text a reader sees: frontend source strings and fixtures, the
AOP report (Markdown and HTML), the essentiality rubric attribution, the AOP table
anchors, the prompt manager titles and the docs page.

No section sign at all in the frontend, paper paragraph locators included (they read
"paragraph 12"). Exception for the word only: the Landing page and the About panel
were approved by the owner and keep "OECD AOP Developers’ Handbook"; they still
carry no section mark.
"""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

from tests.unit.test_aop_layer import record, snapshot  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[2]
MARK = re.compile(r"§\s*[0-9A-Za-z$]|&sect;|\\u00a7")
APPROVED_COPY = {"LandingPage.tsx", "AboutPanel.tsx"}
HANDBOOK = re.compile(r"Handbook", re.I)
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
LINE_COMMENT = re.compile(r"(?<![:\w])//[^\n]*")


def _frontend_files():
    src = ROOT / "frontend" / "src"
    for p in src.rglob("*"):
        parts = set(p.parts)
        if not p.is_file() or p.suffix not in {".ts", ".tsx", ".json"}:
            continue
        if "__tests__" in parts or "legacy" in parts or ".test." in p.name:
            continue
        yield p


def test_frontend_source_and_fixtures_carry_no_section_mark():
    hits = []
    for p in _frontend_files():
        text = p.read_text(encoding="utf-8")
        if p.suffix != ".json":
            text = LINE_COMMENT.sub("", BLOCK_COMMENT.sub("", text))
        if MARK.search(text):
            hits.append(str(p.relative_to(ROOT)))
    assert not hits, hits


def test_frontend_visible_text_does_not_name_the_handbook():
    # Visible text is what is left of a component after comments, imports and
    # identifiers: look for the word in quoted strings and JSX text only.
    quoted = re.compile(r"""(['"`])((?:(?!\1).)*Handbook(?:(?!\1).)*)\1""")
    jsx_text = re.compile(r">[^<>{}]*Handbook[^<>{}]*<")
    hits = []
    for p in _frontend_files():
        if (p.suffix != ".tsx" and p.name != "engine.ts") or p.name in APPROVED_COPY:
            continue
        text = LINE_COMMENT.sub("", BLOCK_COMMENT.sub("", p.read_text(encoding="utf-8")))
        for line in text.splitlines():
            if line.lstrip().startswith("import "):
                continue
            for m in quoted.finditer(line):
                # Identifiers kept on purpose: the data-testid and the mode key.
                if re.fullmatch(r"[\w\-./]*", m.group(2)) or m.group(2) in {"handbook"}:
                    continue
                hits.append((p.name, m.group(2)[:60]))
            for m in jsx_text.finditer(line):
                hits.append((p.name, m.group(0)[:60]))
    assert not hits, hits


def _assert_clean(label: str, text: str):
    assert not MARK.search(text), (label, MARK.search(text).group(0), text[:80])
    assert not HANDBOOK.search(text), (label, text[:80])


def test_aop_report_and_page_carry_no_section_mark(record):
    from backend.synthesis.aop_page import build_aop_page_html, render_aop_report
    _assert_clean("report", render_aop_report(record))
    # CSS class names are not visible text.
    page = re.sub(r"<style.*?</style>|class=\"[^\"]*\"", "", build_aop_page_html(record), flags=re.S)
    _assert_clean("page", page)


def test_rubric_attribution_and_table_anchors_carry_no_section_mark():
    from backend.assessment.essentiality import (
        ESSENTIALITY_RUBRIC_ATTRIBUTION,
        ESSENTIALITY_RUBRIC_PROVENANCE,
    )
    from backend.synthesis.aop_tables import HANDBOOK_ANCHORS
    _assert_clean("attribution", ESSENTIALITY_RUBRIC_ATTRIBUTION)
    _assert_clean("provenance", ESSENTIALITY_RUBRIC_PROVENANCE)
    for key, value in HANDBOOK_ANCHORS.items():
        _assert_clean(key, value)


def test_prompt_manager_and_aop_topic_names_carry_no_section_mark():
    from backend.assessment.prompt_registry import as_dicts
    for spec in as_dicts():
        _assert_clean(spec.get("prompt_id", "?"), f"{spec.get('title', '')} {spec.get('purpose', '')}")


def test_woe_modes_and_docs_page_carry_no_section_mark():
    from backend.api import app as app_mod
    modes = json.dumps(asyncio.run(app_mod.woe_rollup_modes()), ensure_ascii=False)
    _assert_clean("woe modes", modes.replace('"handbook"', '"separate"'))  # the mode key is an id
    docs = re.sub(r"<style.*?</style>", "", app_mod._build_docs_html(), flags=re.S)
    _assert_clean("docs page", docs)


def test_report_and_attribution_carry_no_annex_reference(record):
    from backend.assessment.essentiality import ESSENTIALITY_RUBRIC_PROVENANCE
    from backend.synthesis.aop_page import render_aop_report
    from backend.synthesis.aop_tables import HANDBOOK_ANCHORS
    assert "Annex" not in ESSENTIALITY_RUBRIC_PROVENANCE
    assert "Annex" not in render_aop_report(record)
    assert not any("Annex" in v for v in HANDBOOK_ANCHORS.values())
