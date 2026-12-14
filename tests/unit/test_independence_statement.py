"""NH-22: the fixed independence statement, and the authority-word rule.

Two assertions the tracker states: a grep test finds the constant in every
renderer, and a rendered-output test finds "endorsed", "reviewed", "approved"
and "validated" only inside quoted AOP-Wiki values or qualified with
"in Ponder".
"""

from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree

from backend.synthesis.policy_text import (
    AUTHORITY_WORDS,
    INDEPENDENCE_STATEMENT,
    unqualified_authority_words,
)

SYNTHESIS = Path(__file__).resolve().parents[2] / "backend" / "synthesis"

#: Every module that renders a surface a reader sees.
RENDERERS = ("report.py", "aopwiki_page.py", "aop_page.py", "xml_builder.py")


def test_the_statement_is_one_constant_with_the_mandated_wording():
    assert INDEPENDENCE_STATEMENT == (
        "Ponder is an independent third-party tool, not part of AOP-Wiki or the "
        "AOP-KB. AI-generated or AI-assisted content here has no authoritative "
        "status unless it goes through expert review in the AOP-KB process."
    )


@pytest.mark.parametrize("module", RENDERERS)
def test_every_renderer_imports_the_constant(module):
    src = (SYNTHESIS / module).read_text(encoding="utf-8")
    assert "INDEPENDENCE_STATEMENT" in src, f"{module} does not render the statement"
    assert "Ponder is an independent third-party tool" not in src, \
        f"{module} re-types the statement instead of importing the constant"


def test_every_rendered_ker_surface_carries_the_statement(wiki_ker_record):
    from backend.synthesis.aopwiki_page import (
        build_aopwiki_page_bundle, build_aopwiki_page_html,
    )
    from backend.synthesis.report import render_report
    from backend.synthesis.xml_builder import build_ker_xml

    outputs = {
        "markdown report": render_report(wiki_ker_record),
        "HTML page": build_aopwiki_page_html(wiki_ker_record),
        "ZIP bundle": build_aopwiki_page_bundle(wiki_ker_record)["AOP-Wiki.htm"],
        "XML": etree.tostring(build_ker_xml(wiki_ker_record), encoding="unicode"),
    }
    for name, out in outputs.items():
        assert INDEPENDENCE_STATEMENT in out or _html_equivalent(out), \
            f"{name} does not carry the independence statement"


def test_every_rendered_aop_surface_carries_the_statement(wiki_aop_record):
    from backend.synthesis.aop_page import (
        build_aop_page_html, build_aop_xml, render_aop_report,
    )

    outputs = {
        "HTML page": build_aop_page_html(wiki_aop_record),
        "markdown report": render_aop_report(wiki_aop_record),
        "XML": etree.tostring(build_aop_xml(wiki_aop_record), encoding="unicode"),
    }
    for name, out in outputs.items():
        assert INDEPENDENCE_STATEMENT in out or _html_equivalent(out), \
            f"{name} does not carry the independence statement"


def _html_equivalent(out: str) -> bool:
    """The HTML escapes the statement's punctuation; compare on the escaped form."""
    import html as _html

    return _html.escape(INDEPENDENCE_STATEMENT) in out


# ── the authority words ──────────────────────────────────────────────────────

def test_the_scanner_catches_an_unqualified_claim():
    bad = unqualified_authority_words("This assessment was reviewed and approved.")
    assert {w for w, _ in bad} == {"reviewed", "approved"}


def test_the_scanner_allows_in_ponder_a_quoted_wiki_value_and_a_negation():
    assert not unqualified_authority_words("Checked in Ponder by L. Ladeira")
    assert not unqualified_authority_words("AI-drafted, not expert reviewed")
    assert not unqualified_authority_words(
        "wiki status: EAGMST approved per AOP-Wiki snapshot 2026-10-01",
        quoted_values=["EAGMST approved"])


@pytest.mark.parametrize("word", AUTHORITY_WORDS)
def test_rendered_output_uses_the_authority_words_only_as_allowed(
        wiki_ker_record, wiki_aop_record, word):
    from backend.synthesis.aop_page import build_aop_page_html, render_aop_report
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html
    from backend.synthesis.report import render_report
    from backend.synthesis.xml_builder import build_ker_xml

    quoted = _quoted_wiki_values(wiki_ker_record) + _quoted_wiki_values(wiki_aop_record)
    outputs = {
        "KER markdown": render_report(wiki_ker_record),
        "KER HTML": build_aopwiki_page_html(wiki_ker_record),
        "KER XML": etree.tostring(build_ker_xml(wiki_ker_record), encoding="unicode"),
        "AOP HTML": build_aop_page_html(wiki_aop_record),
        "AOP markdown": render_aop_report(wiki_aop_record),
    }
    for name, out in outputs.items():
        found = [(w, ctx) for w, ctx in
                 unqualified_authority_words(_prose_only(out), quoted_values=quoted)
                 if w.lower() == word]
        assert not found, f"{name} claims {word!r} for Ponder content: {found[:2]}"


def _prose_only(out: str) -> str:
    """The rendered page without its vendored stylesheets.

    The AOP-Wiki pages inline bootstrap, whose form-validation classes contain
    ``was-validated``. That is third-party CSS, not a claim about the content,
    so the scan runs over everything else.
    """
    import re as _re

    return _re.sub(r"<(style|script)\b[^>]*>.*?</\1>", " ", out, flags=_re.S)


def _quoted_wiki_values(record) -> list[str]:
    """The AOP-Wiki status strings this record quotes, which may contain the words."""
    values: list[str] = []
    status = getattr(record, "status", None)
    if isinstance(status, dict):
        values += [str(v) for v in status.values() if v]
    ref = getattr(record, "source_ref", None)
    if ref is not None:
        values += [v for v in (ref.wiki_status.oecd_status,
                               ref.wiki_status.saaop_status,
                               ref.wiki_status.wiki_development_status,
                               ref.wiki_status.wiki_license) if v]
    return values
