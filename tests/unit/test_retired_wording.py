"""Phase 4 (NA-22, NA-26, NH-01): phrases that have been withdrawn stay withdrawn.

Each phrase below was removed because it asserted something Ponder does not do.
A grep is the acceptance test the plan asks for; this file is that grep, run on
every suite so the phrase cannot come back unnoticed.

Scope: ``backend/`` and ``frontend/src``, excluding test files and fixtures, which
may quote a retired phrase deliberately.

Not retired: "no AOP-Wiki page" and "has no AOP-Wiki page". Those sentences say
that an entity authored in Ponder does not exist on aopwiki.org, which is true and
is the opposite of the claim being withdrawn.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ROOTS = (ROOT / "backend", ROOT / "frontend" / "src")
SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx"}

#: phrase -> why it was retired
RETIRED: dict[str, str] = {
    r"\breplica\b":
        "NA-22: an export is a proposal for human submission, never a replica of an "
        "AOP-Wiki page.",
    r"AOP-Wiki-ready":
        "NA-26: Ponder does not certify that anything is ready for AOP-Wiki.",
    r"matches AOP-Wiki KER page layout":
        "NA-26: the report order is Ponder's own, following Handbook section order.",
    r"export(ed)? as an AOP-Wiki page":
        "NA-22: the export is a submission proposal.",
    r"indirect by construction":
        "NH-01: non-adjacency is a topology fact, not a weaker-evidence fact.",
    r"carries no weight-of-evidence rating":
        "NH-01: a non-adjacent relationship is rated under the same rubric.",
    r"no rating policy for indirect linkage":
        "NH-01: the A-11 rating cap is withdrawn.",
}


def _sources() -> list[Path]:
    out: list[Path] = []
    for root in ROOTS:
        for p in root.rglob("*"):
            if p.suffix not in SUFFIXES or not p.is_file():
                continue
            parts = set(p.parts)
            if "__tests__" in parts or "__pycache__" in parts or "fixtures" in parts:
                continue
            if p.name.startswith("test_") or ".test." in p.name:
                continue
            out.append(p)
    return out


SOURCES = _sources()


def test_the_source_tree_was_found():
    """A path mistake here would make every assertion below vacuous."""
    assert len(SOURCES) > 100


@pytest.mark.parametrize("phrase,reason", sorted(RETIRED.items()))
def test_retired_phrase_is_absent(phrase: str, reason: str):
    rx = re.compile(phrase, re.IGNORECASE)
    hits = []
    for p in SOURCES:
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if rx.search(line):
                hits.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()[:110]}")
    assert not hits, f"retired phrase {phrase!r} is back. {reason}\n" + "\n".join(hits)
