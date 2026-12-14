"""
NA-19: everything that knows about a particular knowledge source lives under
``backend/sources/``.

Before this, ``aopwiki.org`` was written as a literal in nine modules, the
assessor imported ``backend.ingestion.aopwiki`` directly, and the settings
manager downloaded and parsed the wiki's XML. A second source could not be
added without finding all of it, and "which source produced this structure"
could only be answered by reading imports.

Three things are asserted, each the mechanical form of one *Done when*:

1. no module outside ``backend/sources/`` BUILDS an AOP-Wiki URL;
2. no module outside ``backend/sources/`` parses the AOP-Wiki XML;
3. no module outside ``backend/sources/`` imports ``backend.ingestion.aopwiki``.

Point 1 is about construction, not mention. The prose exceptions are enumerated
below with a reason each, and the list is asserted to be exactly as long as it
claims to be: an allowlist that can grow silently is not a constraint.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2] / "backend"
SOURCES = BACKEND / "sources"

#: Modules allowed to MENTION the host in prose that a reader sees. Each entry
#: is (relative path, why). None of them builds a URL: they render text that
#: names the source, which is the opposite of hiding where data came from.
PROSE_EXCEPTIONS: dict[str, str] = {
    "api/app.py":
        "the /docs-page and /about HTML name the source and link to it in prose; "
        "every URL the handlers build goes through backend.sources.aopwiki.links",
    "assessment/essentiality.py":
        "a prompt cites the AOP-Wiki Handbook sections by their published address",
    "synthesis/aopwiki_page.py":
        "the export page reproduces the source's own styling; its navigation "
        "comes from links.NAV_LINKS and its brand href from links.BASE",
    "synthesis/aopwiki_xml.py":
        "the export is an AOP-Wiki-format document and names the format's own "
        "namespace and the source it proposes a revision to; it builds no URL",
    "synthesis/export_bundle.py":
        "the attribution block beside an export has to name the source it "
        "credits, which is what NF-08 requires it to say",
}

#: An AOP-Wiki URL being CONSTRUCTED: an f-string, a format template or a
#: concatenation that produces a path under the host.
_URL_BUILD = re.compile(
    r"https://aopwiki\.org/[A-Za-z_]*/?(\{|\"\s*\+|'\s*\+)"
)
_ANY_HOST = re.compile(r"aopwiki\.org|aop-wiki\.org")

#: Parsing the source's XML. ``lxml.etree.parse`` plus the schema's own element
#: names: a module that reads <key-event-relationship> is parsing AOP-Wiki XML
#: whatever it calls the variable.
_XML_MARKERS = (
    "key-event-relationship-reference",
    "key-event-reference",
    "aop-wiki-id",
)


def _backend_modules() -> list[Path]:
    return sorted(
        p for p in BACKEND.rglob("*.py")
        if SOURCES not in p.parents and p != SOURCES
    )


def _rel(path: Path) -> str:
    return str(path.relative_to(BACKEND)).replace("\\", "/")


def test_no_module_outside_sources_builds_an_aopwiki_url():
    offenders = []
    for path in _backend_modules():
        text = path.read_text(encoding="utf-8", errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            if _URL_BUILD.search(line):
                offenders.append(f"{_rel(path)}:{n}: {line.strip()[:100]}")
    assert offenders == [], (
        "these build an AOP-Wiki URL outside backend/sources/; use "
        "backend.sources.aopwiki.links:\n" + "\n".join(offenders)
    )


def test_every_remaining_mention_is_an_enumerated_prose_exception():
    mentions = {
        _rel(p) for p in _backend_modules()
        if _ANY_HOST.search(p.read_text(encoding="utf-8", errors="replace"))
    }
    assert mentions <= set(PROSE_EXCEPTIONS), (
        "new module(s) mention the source outside backend/sources/: "
        f"{sorted(mentions - set(PROSE_EXCEPTIONS))}"
    )
    # The allowlist does not outlive what it excuses.
    assert set(PROSE_EXCEPTIONS) - mentions == set(), (
        "PROSE_EXCEPTIONS lists modules that no longer mention the source: "
        f"{sorted(set(PROSE_EXCEPTIONS) - mentions)}"
    )


def test_no_module_outside_sources_parses_the_aopwiki_xml():
    offenders = []
    for path in _backend_modules():
        text = path.read_text(encoding="utf-8", errors="replace")
        hits = [m for m in _XML_MARKERS if m in text]
        if hits:
            offenders.append(f"{_rel(path)}: {hits}")
    assert offenders == [], (
        "these parse AOP-Wiki XML outside backend/sources/:\n" + "\n".join(offenders))


def test_no_module_outside_sources_imports_backend_ingestion():
    """The shim is for external callers for one release; backend/ does not use it."""
    offenders = []
    for path in _backend_modules():
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                    "backend.ingestion"):
                offenders.append(f"{_rel(path)}:{node.lineno}: from {node.module}")
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("backend.ingestion"):
                        offenders.append(f"{_rel(path)}:{node.lineno}: import {alias.name}")
    assert offenders == [], (
        "backend/ still imports the ingestion shim:\n" + "\n".join(offenders))


def test_the_shim_still_resolves_for_one_release():
    """An external caller pinned to the old path keeps working, with a warning."""
    import importlib

    with pytest.warns(DeprecationWarning, match="backend.sources.aopwiki"):
        mod = importlib.reload(importlib.import_module("backend.ingestion"))
    assert hasattr(mod, "fetch_ker")
    assert hasattr(mod, "AopWikiSnapshot")
