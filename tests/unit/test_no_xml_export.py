"""WP 1: the AOP-Wiki XML export is gone, and nothing else in the export folder broke.

Plan section 6: no XML route or import left. Ponder never writes AOP-Wiki XML;
the snapshot reader (backend/sources/aopwiki) stays.
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
FRONTEND_SRC = ROOT / "frontend" / "src"

REMOVED_MODULES = ["backend.synthesis.aopwiki_xml", "backend.synthesis.xml_builder"]
REMOVED_NAMES = [
    "build_ker_xml", "validate_xml", "build_aop_xml", "validate_aop_xml",
    "export_aop_to_file", "build_ke_xml_document", "aopwiki_xml", "xml_builder",
    "export_to_file",
]


def _py_files():
    return [p for p in BACKEND.rglob("*.py") if "__pycache__" not in p.parts]


@pytest.mark.parametrize("module", REMOVED_MODULES)
def test_exporter_module_is_gone(module):
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(module)


def test_no_backend_file_mentions_removed_exporters():
    pattern = re.compile(r"\b(" + "|".join(REMOVED_NAMES) + r")\b")
    hits = [f"{p.relative_to(ROOT)}:{i}" for p in _py_files()
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if pattern.search(line)]
    assert hits == []


def test_no_xml_route_registered():
    from backend.api.app import app
    paths = {getattr(r, "path", "") for r in app.routes}
    assert "/evaluation/{eval_id}/xml" not in paths


def test_route_policy_has_no_xml_entry():
    from backend.api import policy
    text = (BACKEND / "api" / "policy.py").read_text(encoding="utf-8")
    assert "/xml" not in text
    assert policy is not None


def test_ke_report_rejects_xml_format():
    text = (BACKEND / "api" / "ke_routes.py").read_text(encoding="utf-8")
    assert '"xml"' not in text and "'xml'" not in text


def test_export_names_have_no_aopwiki_xml_kind():
    from backend.synthesis import export_names
    text = (BACKEND / "synthesis" / "export_names.py").read_text(encoding="utf-8")
    assert "aopwiki-xml" not in text
    assert export_names is not None


def test_synthesis_package_keeps_report_renderer():
    from backend import synthesis
    assert hasattr(synthesis, "render_report")
    assert not hasattr(synthesis, "build_ker_xml")


def test_export_folder_still_imports():
    for m in ("jsonld", "catalogue_export", "release", "attribution", "licence"):
        importlib.import_module(f"backend.export.{m}")


def test_snapshot_reader_stays():
    from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop, fetch_ke, fetch_ker
    assert all([AopWikiSnapshot, fetch_aop, fetch_ke, fetch_ker])


def test_no_schema_constraint_left_for_xml_output():
    """The XSD only served the exporter; no module validates output against it."""
    hits = [str(p.relative_to(ROOT)) for p in _py_files()
            if "import xmlschema" in p.read_text(encoding="utf-8")]
    assert hits == []


def test_frontend_has_no_xml_export_entry():
    hits = []
    for p in FRONTEND_SRC.rglob("*"):
        if p.suffix not in (".ts", ".tsx") or "__tests__" in p.parts:
            continue
        t = p.read_text(encoding="utf-8")
        if re.search(r"AOP-Wiki XML|format=xml|/xml`|/xml'|id: 'aopwiki'", t):
            hits.append(str(p.relative_to(ROOT)))
    assert hits == []


def test_frontend_tests_do_not_expect_xml_export():
    hits = [str(p.relative_to(ROOT)) for p in (FRONTEND_SRC).rglob("*.test.ts*")
            if re.search(r"export-aopwiki|/xml\b", p.read_text(encoding="utf-8"))]
    assert hits == []


def test_user_visible_docs_do_not_advertise_xml_export():
    for rel in ("backend/api/app.py", "docs/EXPORTS.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert not re.search(r"XSD-valid|XML export|aopwiki-xml|may_export_aopwiki", text), rel
