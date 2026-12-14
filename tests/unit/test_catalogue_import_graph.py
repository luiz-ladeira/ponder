"""
NM-08: the methods catalogue stays out of KER weight-of-evidence.

The plan's rule for 7F is one sentence: "the catalogue stays out of KER
weight-of-evidence". A catalogue row says a method exists and measures a key
event; it says nothing about how strongly the evidence supports a relationship.
If a prompt or a verdict module could read the catalogue, that separation would
hold only as long as nobody wrote the import.

The test walks the AST rather than grepping, so a string mentioning the module
is not an offence and an import inside a function still is.
"""

from __future__ import annotations

import ast
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"

#: The modules that build prompts, score evidence or produce a verdict. A
#: catalogue import in any of these would put method metadata inside the
#: weight-of-evidence path.
VERDICT_MODULES: tuple[str, ...] = (
    "assessment/prompts.py",
    "assessment/aop_prompts.py",
    "assessment/prompt_registry.py",
    "assessment/verdict_engine.py",
    "assessment/reviewers.py",
    "assessment/assessor.py",
    "assessment/topic_engine.py",
    "assessment/topics.py",
    "assessment/rating_vote.py",
    "assessment/statement_bank.py",
    "assessment/statement_selection.py",
    "assessment/study_extractor.py",
    "assessment/essentiality.py",
    "assessment/evidence_anchors.py",
    "assessment/citation_guard.py",
    "assessment/bio_levels.py",
    "agent/orchestrator.py",
    "agent/aop_orchestrator.py",
    "synthesis/report.py",
    "synthesis/xml_builder.py",
)

#: Every module outside ``backend/catalogue/`` that may import it, with the
#: reason. An enumerated list rather than a prefix rule, for the reason Phase 5
#: gave for the AOP-Wiki mention allowlist: a prefix rule grows silently, and
#: the question this file answers is "who can read the catalogue", which is a
#: list of names and not a shape.
ALLOWED_IMPORTERS: dict[str, str] = {
    "api/catalogue_routes.py": "serves the catalogue (NM-07)",
    "export/catalogue_export.py": "writes the catalogue out (NF-06)",
    "ontology/obsolescence.py": "records a provenance row when a term is re-annotated (NO-11)",
    "sources/aopwikirdf.py": "registers the pinned RDF release as a source (NR-01)",
}

def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def test_no_verdict_or_prompt_module_imports_the_catalogue():
    offenders = []
    for relative in VERDICT_MODULES:
        path = BACKEND / relative
        if not path.exists():          # a module renamed by another lane
            continue
        for name in _imported_modules(path):
            if name.startswith("backend.catalogue"):
                offenders.append(f"{relative} imports {name}")
    assert offenders == [], "; ".join(offenders)


def _catalogue_importers() -> set[str]:
    found = set()
    for path in sorted(BACKEND.rglob("*.py")):
        relative = path.relative_to(BACKEND).as_posix()
        if relative.startswith(("catalogue/", "store/")):
            continue
        if any(name.startswith("backend.catalogue") for name in _imported_modules(path)):
            found.add(relative)
    return found


def test_the_catalogue_is_imported_only_where_the_list_says():
    unlisted = sorted(_catalogue_importers() - set(ALLOWED_IMPORTERS))
    assert unlisted == [], (
        "these modules import the methods catalogue and are not on the list; "
        "add the module with its reason, or do not read the catalogue from it: "
        + ", ".join(unlisted))


def test_the_allowlist_has_nothing_stale_in_it():
    """A list naming a module that no longer imports the catalogue would let a
    real offender in under a name nobody checks."""
    importers = _catalogue_importers()
    stale = sorted(name for name in ALLOWED_IMPORTERS if name not in importers)
    assert stale == [], (
        "these entries no longer import the catalogue and should be removed: "
        + ", ".join(stale))


def test_the_catalogue_does_not_import_the_verdict_path_either():
    """The separation runs both ways.

    A catalogue that imported the verdict engine would be able to read a rating
    and store it, which is the same leak in the other direction.
    """
    offenders = []
    for path in sorted((BACKEND / "catalogue").rglob("*.py")):
        for name in _imported_modules(path):
            if name.startswith(("backend.assessment.verdict", "backend.assessment.rating",
                                "backend.assessment.reviewers",
                                "backend.assessment.topic_engine")):
                offenders.append(f"catalogue/{path.name} imports {name}")
    assert offenders == [], "; ".join(offenders)


def test_the_module_list_still_describes_real_files():
    """A list naming files that no longer exist would pass while testing nothing."""
    present = [relative for relative in VERDICT_MODULES if (BACKEND / relative).exists()]
    assert len(present) >= len(VERDICT_MODULES) - 2, (
        "most named verdict modules must exist, or this test has gone stale: "
        f"missing {[r for r in VERDICT_MODULES if not (BACKEND / r).exists()]}")
