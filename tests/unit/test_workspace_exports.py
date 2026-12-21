"""Report, PDF and workspace ZIP for a relationship, a key event and an AOP.

The submission proposal is gone from every export, the pages follow the AOP-Wiki
section order, and Ponder's own material sits in a trailing section.
"""
from __future__ import annotations

import io
import zipfile

import pytest

from backend.models.aop import AopEvaluationRecord
from backend.models.ke import KeEvaluationRecord
from backend.models.xsd_types import KeyEventStructure
from backend.store import entities_db
from backend.store.aop_db import AopStore
from backend.synthesis import pdf as pdf_module
from backend.synthesis.workspace_export import readme_text, report_html, workspace_zip
from tests.unit.test_project_summary import _ker, world  # noqa: F401  (fixture)

ZIP_FILES = {"report.txt", "report.pdf", "log.txt", "README.txt"}
KE_ORDER = ["ke_title", "ke_components", "ke_aops", "ke_stressors", "ke_context",
            "ke_applicability", "ke_description", "ke_measured", "ke_domain",
            "ke_references", "about_ponder"]
AOP_ORDER = ["aop_title", "aop_graphic", "aop_abstract",
             "aop_background", "aop_strategy", "aop_summary", "aop_overall",
             "aop_applications", "aop_references", "aop_app1", "aop_app2", "aop_about"]


def _ke_record() -> KeEvaluationRecord:
    return KeEvaluationRecord(
        id="KE-1", ke_id="77", structure=KeyEventStructure(
            id="77", title="Reduced testosterone", short_name="Low T", description="",
            components=[{"process": "synthesis", "object": "testosterone",
                        "action": "decreased"}],
            stressors=[{"id": "9", "name": "Flutamide"}]))


def _aop_record() -> AopEvaluationRecord:
    return AopEvaluationRecord(id="AE-9", aop_id="42", title="Liver fibrosis",
                               progress_log=["step one", "step two"])


def _order(html: str, ids: list[str]) -> list[int]:
    return [html.index(f'id="{i}"') for i in ids]


# ── the pages ────────────────────────────────────────────────────────────────

def test_the_ke_page_follows_the_ke_order_and_says_not_completed():
    record = _ke_record()
    html = report_html("ke", record)
    at = _order(html, KE_ORDER)
    assert at == sorted(at)
    assert "Not completed." in html
    assert "Flutamide" in html and "synthesis" in html
    assert "Submission proposal" not in html and "proposal for a human" not in html


def test_the_ke_markdown_lists_every_section_in_order():
    from backend.synthesis.ke_page import render_ke_report
    md = render_ke_report(_ke_record())
    heads = ["## Title and short name", "## Key event components", "## AOPs including this key event",
             "## Stressors", "## Biological context", "## Taxonomic, life stage and sex applicability",
             "## Description", "## How it is measured or detected", "## Domain of applicability",
             "## References", "## About this Ponder draft"]
    at = [md.index(h) for h in heads]
    assert at == sorted(at)
    assert "Submission proposal" not in md


def test_the_aop_page_follows_the_aop_order_with_appendices():
    html = report_html("aop", _aop_record())
    at = _order(html, AOP_ORDER)
    assert at == sorted(at)
    assert "Appendix 1: Key Events" in html and "Appendix 2: Key Event Relationships" in html
    assert "Not completed." in html
    assert "Submission proposal" not in html and "proposal for a human" not in html
    assert "OECD Information and Status" not in html
    assert "Point of Contact, Contributors and Coaches" not in html


def test_the_aop_markdown_has_references_and_appendices():
    from backend.synthesis.aop_page import render_aop_report
    md = render_aop_report(_aop_record())
    for h in ("## References", "## Appendix 1: Key events", "## Appendix 2: Key event relationships",
              "## About this Ponder draft"):
        assert h in md, h
    assert "Submission proposal" not in md and "proposal for a human" not in md


# ── the zip and the readme ───────────────────────────────────────────────────

def test_a_workspace_zip_holds_the_four_files_for_every_kind():
    pytest.importorskip("weasyprint")
    for kind, record in (("ke", _ke_record()), ("aop", _aop_record())):
        z = zipfile.ZipFile(io.BytesIO(workspace_zip(kind, record)))
        assert set(z.namelist()) == ZIP_FILES, kind
        assert z.read("report.pdf")[:5] == b"%PDF-"
        readme = z.read("README.txt").decode()
        for name in ZIP_FILES:
            assert name in readme
        assert "Submission proposal" not in z.read("report.txt").decode()


def test_the_zip_omits_the_pdf_and_says_so_when_there_is_no_engine(monkeypatch):
    def refuse(_html):
        raise pdf_module.PdfEngineUnavailable("no engine")
    monkeypatch.setattr("backend.synthesis.workspace_export.render_pdf", refuse)
    z = zipfile.ZipFile(io.BytesIO(workspace_zip("ke", _ke_record())))
    assert set(z.namelist()) == ZIP_FILES - {"report.pdf"}
    assert "no PDF engine" in z.read("README.txt").decode()


def test_the_readme_avoids_the_retired_wording():
    text = readme_text("ker", "KER 1", has_pdf=True)
    assert "\u2014" not in text and "proposal" not in text.lower()


# ── the routes ───────────────────────────────────────────────────────────────

def test_ker_report_html_pdf_and_zip(world):
    pytest.importorskip("weasyprint")
    _ker(world, 1, "1688")
    c, h = world["c"], world["reader"]
    html = c.get("/evaluation/EV-1/report.html", headers=h)
    assert html.status_code == 200 and html.headers["content-type"].startswith("text/html")
    assert "Submission proposal" not in html.text
    assert html.text.index('id="rel_title"') < html.text.index('id="about_ponder"')
    pdf = c.get("/evaluation/EV-1/report.pdf", headers=h)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["content-disposition"].startswith("attachment; filename=")
    assert pdf.content[:5] == b"%PDF-"
    zipped = c.get("/evaluation/EV-1/export.zip", headers=h)
    assert zipped.status_code == 200 and zipped.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(zipped.content))
    assert set(z.namelist()) == ZIP_FILES
    assert "Submission proposal" not in z.read("report.txt").decode()
    assert z.read("report.txt").decode().index("## References") < z.read(
        "report.txt").decode().index("## About this Ponder draft")


def test_ker_pdf_is_a_clear_501_without_an_engine(world, monkeypatch):
    _ker(world, 1, "1688")

    def refuse(_html):
        raise pdf_module.PdfEngineUnavailable("No server-side PDF engine is installed here.")
    monkeypatch.setattr("backend.synthesis.workspace_export.render_pdf", refuse)
    r = world["c"].get("/evaluation/EV-1/report.pdf", headers=world["owner"])
    assert r.status_code == 501 and "PDF engine" in r.json()["detail"]


def test_a_stranger_is_refused_the_new_ker_exports(world):
    _ker(world, 1, "1688")
    for path in ("report.html", "report.pdf", "export.zip"):
        assert world["c"].get(f"/evaluation/EV-1/{path}",
                              headers=world["outsider"]).status_code == 404, path


def test_aop_routes_html_pdf_zip(world):
    pytest.importorskip("weasyprint")
    AopStore(world["store"]).save(_aop_record())
    entities_db.add_item_to_project(world["store"].conn, project_id=world["pid"],
                                    kind="aop_eval", item_id="AE-9", allow_share=True)
    c, h = world["c"], world["reader"]
    assert 'id="aop_app2"' in c.get("/aop/AE-9/report.html", headers=h).text
    assert c.get("/aop/AE-9/report.pdf", headers=h).content[:5] == b"%PDF-"
    z = zipfile.ZipFile(io.BytesIO(c.get("/aop/AE-9/export.zip", headers=h).content))
    assert set(z.namelist()) == ZIP_FILES
    assert "step two" in z.read("log.txt").decode()
    assert c.get("/aop/AE-9/export.zip", headers=world["outsider"]).status_code == 404


def test_the_retired_proposal_routes_are_gone(world):
    _ker(world, 1, "1688")
    c, h = world["c"], world["owner"]
    for path in ("/evaluation/EV-1/aopwiki.html", "/evaluation/EV-1/aopwiki.zip",
                 "/ke-eval/KE-1/proposal.zip", "/aop/AE-9/aopwiki.zip"):
        assert c.get(path, headers=h).status_code == 404, path
