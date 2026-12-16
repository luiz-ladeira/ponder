"""
Owner rule: AOP-Wiki serves only as structure. Its text, including the
measurement-methodology paragraph, is never content for the methods catalogue.

Grep-style guards on the catalogue modules, the catalogue router and the schema.
"""

from __future__ import annotations

import ast
from pathlib import Path

from backend.api.catalogue_routes import make_catalogue_router
from backend.store import catalogue_map
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables

BACKEND = Path(__file__).resolve().parents[2] / "backend"
CATALOGUE_FILES = sorted((BACKEND / "catalogue").glob("*.py")) + [
    BACKEND / "api" / "catalogue_routes.py",
    BACKEND / "store" / "catalogue_db.py",
    BACKEND / "store" / "methods_db.py",
]

#: Names under which AOP-Wiki text could reach the catalogue.
FORBIDDEN_IMPORTS = ("backend.sources.aopwiki", "backend.sources.bridge")
FORBIDDEN_WORDS = ("measurement_methodology", "measurement-methodology", "wiki_span", "wiki_spans")


def test_no_catalogue_module_imports_the_aopwiki_source():
    for path in CATALOGUE_FILES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            for name in names:
                assert not name.startswith(FORBIDDEN_IMPORTS), f"{path.name} imports {name}"


def test_no_catalogue_code_names_an_aopwiki_text_field():
    for path in CATALOGUE_FILES:
        code = path.read_text(encoding="utf-8")
        for word in FORBIDDEN_WORDS:
            # methods_db.py names the table once, in the migration that drops it.
            allowed = 1 if (path.name == "methods_db.py" and word == "wiki_span") else 0
            assert code.count(word) <= allowed, f"{path.name} mentions {word}"


def test_the_wiki_span_module_is_gone():
    assert not (BACKEND / "catalogue" / "wiki_spans.py").exists()
    assert "wiki_span" not in catalogue_map.TABLE_FILE


def test_the_catalogue_router_has_no_proposal_route():
    router = make_catalogue_router(lambda: None)
    paths = [route.path for route in router.routes]
    assert not [p for p in paths if "proposal" in p or "wiki" in p]


def test_a_migrated_database_has_no_wiki_span_table(tmp_path):
    store = CausalityStore(str(tmp_path / "a.duckdb"))
    ensure_methods_tables(store.conn)
    tables = {r[0] for r in store.conn.execute(
        "SELECT table_name FROM information_schema.tables").fetchall()}
    assert "wiki_span" not in tables
    store.close()
