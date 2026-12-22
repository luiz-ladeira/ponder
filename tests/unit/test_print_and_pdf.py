"""NA-15: print-ready HTML that shows the source sha256, and the PDF engine.

OD-16 accepts a server-side PDF dependency. It is not installed in this
sandbox, so what is tested here is the half that matters when it is missing:
the refusal names the system libraries rather than failing as a 500, and the
print path works with no engine at all.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agent import aop_orchestrator as orch
from backend.ingestion import AopWikiSnapshot, fetch_aop
from backend.synthesis import pdf
from backend.synthesis.aop_page import build_aop_page_html
from backend.synthesis.export_bundle import provenance_facts

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def record():
    snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
    return orch.build_record_from_structure(fetch_aop("42", snap), snapshot=snap)


def test_the_printed_page_carries_the_source_checksum(record):
    html = build_aop_page_html(record)
    checksum = provenance_facts(record)["checksum"]
    assert checksum in html
    assert "@media print" in html
    assert "@bottom-left" in html
    assert "size:A4" in html.replace("size: A4", "size:A4")


def test_the_aop_page_has_no_status_or_contact_sections(record):
    html = build_aop_page_html(record)
    for hid in ("aop_people", "aop_status"):
        assert f'id="{hid}"' not in html
        assert f'href="#{hid}"' not in html


def test_the_checksum_is_in_the_page_body_too(record):
    """A margin box is not honoured by every engine, so the line is also an
    element. Both or neither; one alone silently drops the checksum."""
    html = build_aop_page_html(record)
    body = html.split("</head>")[1]
    assert "ponder-print-footer" in body
    assert provenance_facts(record)["checksum"] in body


def test_the_ke_page_carries_it_as_well():
    from backend.agent.ke_orchestrator import build_ke_record
    from backend.synthesis.ke_page import build_ke_page_html

    snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
    rec = build_ke_record("100", snapshot=snap)
    html = build_ke_page_html(rec)
    assert "ponder-print-footer" in html
    assert provenance_facts(rec)["checksum"] in html


def test_the_engine_status_names_what_is_missing():
    status = pdf.engine_status()
    assert status["engine"] == "weasyprint"
    if status["available"]:
        pytest.skip("WeasyPrint is installed here; the refusal path is untestable")
    assert status["system_packages"] == list(pdf.SYSTEM_PACKAGES)
    assert "Pango" in status["cost"] and "Cairo" in status["cost"]


def test_rendering_without_the_engine_refuses_and_names_the_dependency():
    if pdf.engine_status()["available"]:
        pytest.skip("WeasyPrint is installed here")
    with pytest.raises(pdf.PdfEngineUnavailable) as exc:
        pdf.render_pdf("<html><body>x</body></html>")
    message = str(exc.value)
    assert "libpango-1.0-0" in message
    assert "libcairo2" in message
    assert "Print to PDF" in message


def test_the_cost_note_states_both_halves_of_the_cost():
    """OD-16 asks what the dependency costs. Size and attack surface, not one."""
    assert "MB" in pdf.IMAGE_COST_NOTE
    assert "CVE" in pdf.IMAGE_COST_NOTE


# ── OD7E-06: the engine is in the image ───────────────────────────────────────
#
# Answered A on 2026-12-11. Three things follow and each is asserted below:
# the dependency is DECLARED, the declaration and the system-library register
# AGREE, and where the engine is present it actually RENDERS.


def _declared_dependencies() -> list[str]:
    """``[project].dependencies``, parsed rather than split.

    Parsed with ``tomllib`` because the obvious string split is wrong here:
    the first ``]`` after ``dependencies = [`` belongs to
    ``uvicorn[standard]``, not to the list.
    """
    import tomllib

    root = Path(__file__).resolve().parents[2]
    with (root / "pyproject.toml").open("rb") as fh:
        return tomllib.load(fh)["project"]["dependencies"]


def test_the_pdf_engine_is_a_declared_dependency():
    """OD7E-06. Not an optional extra and not an undeclared import."""
    deps = _declared_dependencies()
    assert any("weasyprint" in d.lower() for d in deps), (
        "WeasyPrint is not in [project].dependencies. OD7E-06 put the engine "
        f"in the image, which means it is a dependency, not a suggestion. "
        f"Found: {deps}")


def test_the_engine_pin_is_exact_like_the_other_engine_pin():
    """The reason OD5-03 pins duckdb exactly applies to a renderer too.

    A renderer's patch releases are visible in the output: pagination, font
    fallback and the page-margin boxes NA-15's printed checksum rides in have
    all moved in a WeasyPrint minor release before.
    """
    deps = _declared_dependencies()
    line = [d for d in deps if "weasyprint" in d.lower()]
    assert line, "no weasyprint dependency found"
    assert "==" in line[0], (
        f"weasyprint must be pinned exactly, as duckdb is under OD5-03; "
        f"found {line[0]!r}")
    assert any("==" in d for d in deps if d.lower().startswith("duckdb")), (
        "duckdb's exact pin (OD5-03) has gone; this test compares against it")


def test_the_engine_is_reported_as_expected_whether_or_not_it_is_present():
    """The difference OD7E-06 made: absence is now a misconfiguration.

    Before the decision an absent engine was an accepted state. It is now an
    environment that was not built to spec, and the payload says so either
    way, so a caller can tell the two apart.
    """
    status = pdf.engine_status()
    assert status["expected"] is True
    assert pdf.ENGINE_IS_EXPECTED is True
    if not status["available"]:
        assert "declared dependency" in status["note"]


def test_the_system_library_list_and_the_register_agree():
    """docs/legal/IMAGE_COMPONENTS.md and pdf.SYSTEM_PACKAGES cannot drift apart.

    This repository has no image build, so nothing else holds the two
    together: the register is where the image build will read the list from,
    and the code is where the refusal message reads it from.
    """
    root = Path(__file__).resolve().parents[2]
    register = root / "docs/legal/IMAGE_COMPONENTS.md"
    assert register.exists(), "docs/legal/IMAGE_COMPONENTS.md is missing (OD7E-06)"
    text = register.read_text(encoding="utf-8")
    missing = [pkg for pkg in pdf.SYSTEM_PACKAGES if pkg not in text]
    assert missing == [], (
        f"these system packages are in pdf.SYSTEM_PACKAGES but not recorded "
        f"in docs/legal/IMAGE_COMPONENTS.md: {missing}")


def test_the_register_names_a_licence_for_every_component_it_lists():
    """No blank cells, and NOASSERTION only where nothing is declared."""
    root = Path(__file__).resolve().parents[2]
    text = (root / "docs/legal/IMAGE_COMPONENTS.md").read_text(encoding="utf-8")
    rows = [ln for ln in text.splitlines()
            if ln.startswith("|") and ln.count("|") >= 5
            and not ln.startswith("|---") and "Declared licence" not in ln]
    assert rows, "no component rows found in docs/legal/IMAGE_COMPONENTS.md"
    for row in rows:
        cells = [c.strip() for c in row.strip("|").split("|")]
        licence = cells[2]
        assert licence, f"a component row carries no licence: {row.strip()}"


def test_the_cost_note_says_the_image_now_carries_the_engine():
    """The note changed meaning when the decision was taken.

    It was a decision aid — what the engine WOULD cost. It now states a cost
    the image HAS, and the operating obligation that comes with it. The two
    underlying facts are unchanged, so the size and CVE clauses still hold.
    """
    note = pdf.IMAGE_COST_NOTE
    assert "MB" in note and "CVE" in note
    assert "OD7E-06" in note
    assert "carries them" in note


def test_the_engine_renders_a_pdf_where_it_is_installed():
    """OD7E-06's acceptance: in the image, a PDF comes out.

    Skipped, with the reason named, on a bare checkout that has no system
    libraries — which is the path the two refusal tests above cover.
    """
    status = pdf.engine_status()
    if not status["available"]:
        pytest.skip(
            "no PDF engine in this environment: "
            f"{status.get('missing_system_library') or status.get('reason')}. "
            "Install docs/legal/IMAGE_COMPONENTS.md §2 to exercise the in-image path.")
    out = pdf.render_pdf("<html><body><h1>Ponder</h1></body></html>")
    assert out[:5] == b"%PDF-", f"not a PDF: first bytes were {out[:8]!r}"
    assert len(out) > 500


def test_a_real_assessment_page_renders_where_the_engine_is_installed(record):
    """The same, through the actual export path rather than a toy document."""
    status = pdf.engine_status()
    if not status["available"]:
        pytest.skip("no PDF engine in this environment")
    out = pdf.render_pdf(build_aop_page_html(record))
    assert out[:5] == b"%PDF-"
    assert len(out) > 1000
