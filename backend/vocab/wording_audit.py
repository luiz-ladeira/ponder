"""
NO-07: do the reports and the interface use the words the vocabulary defines?

This is an audit, not a rewrite. It reads the strings a user sees — report
builders, page renderers, the frontend's own vocabulary file — and reports
three things:

* **near misses**: a word that is almost a term ("Not specified", "NOT
  SPECIFIED", "not-specified" where the vocabulary says "Not Specified"). These
  are the ones that break a filter, because a filter compares exactly.
* **off-vocabulary status words**: "validated", "verified", "approved",
  "confirmed" standing unqualified over Ponder-produced content. Phase 3's
  ``policy_text`` already forbids these on the evidence surfaces; the audit
  carries the same list to the places it does not reach.
* **coverage**: which schemes appear in the user-visible text at all. A scheme
  nobody renders is either dead or rendered under another name.

NO-07 gates NO-08: a Terms appendix built over wording that does not match the
vocabulary would list terms that are not the ones on the page.
"""

from __future__ import annotations

import re
from pathlib import Path

from backend.vocab.terms import SCHEMES

ROOT = Path(__file__).resolve().parents[2]

#: Where user-visible wording lives.
SEARCH_PATHS: tuple[str, ...] = (
    "backend/synthesis",
    "backend/api",
    "frontend/src",
)

#: Suffixes worth reading.
SUFFIXES: frozenset[str] = frozenset({".py", ".ts", ".tsx"})

#: Words that must not stand unqualified over Ponder-produced content. The same
#: list Phase 3's NH-22 work uses, carried here so the audit and the policy
#: cannot drift.
UNQUALIFIED_CLAIMS: tuple[str, ...] = (
    "validated", "verified", "approved", "endorsed", "certified",
)

#: A qualifier near the word makes the claim admissible ("checked in Ponder by",
#: "not expert reviewed").
QUALIFIERS: tuple[str, ...] = ("in ponder", "not ", "never ", "un", "ponder's")

_STRING = re.compile(r'"([^"\n]{2,120})"' + r"|'([^'\n]{2,120})'")


def _user_strings(root: Path | None = None) -> list[tuple[str, int, str]]:
    root = root or ROOT
    out: list[tuple[str, int, str]] = []
    for relative in SEARCH_PATHS:
        base = root / relative
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.suffix not in SUFFIXES or "node_modules" in path.parts:
                continue
            for number, line in enumerate(
                    path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                for match in _STRING.finditer(line):
                    text = match.group(1) or match.group(2) or ""
                    if text.strip():
                        out.append((str(path.relative_to(root)), number, text))
    return out


def _notations() -> dict[str, tuple[str, str]]:
    """notation (lowercased, punctuation removed) → (scheme, exact notation)."""
    index: dict[str, tuple[str, str]] = {}
    for key, scheme in SCHEMES.items():
        for concept in scheme.concepts:
            index[_fold(concept.notation)] = (key, concept.notation)
    return index


def _fold(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


#: Characters that mark a string as code, a template or a log line rather than
#: wording a reader sees. Without this the audit reports ``", user["`` as a near
#: miss for the ``user`` term, which is noise and buries the real findings.
_CODEY = re.compile(r"[\[\]{}<>%\\|=]|^\s*[,;:.]|\bf\"")


def _is_wording(text: str) -> bool:
    stripped = text.strip()
    return (len(_fold(stripped)) >= 3
            and not _CODEY.search(stripped)
            and not stripped.startswith(("http", "/", "--", "#")))


def near_misses(root: Path | None = None) -> list[dict]:
    """Strings that fold onto a term but are not spelled like it."""
    index = _notations()
    found = []
    for path, line, text in _user_strings(root):
        if not _is_wording(text):
            continue
        folded = _fold(text)
        if folded in index:
            scheme, exact = index[folded]
            if text != exact:
                found.append({"file": path, "line": line, "written": text,
                              "scheme": scheme, "term": exact})
    return found


def unqualified_claims(root: Path | None = None) -> list[dict]:
    found = []
    for path, line, text in _user_strings(root):
        if not _is_wording(text):
            continue
        lowered = text.lower()
        for word in UNQUALIFIED_CLAIMS:
            position = lowered.find(word)
            if position < 0:
                continue
            window = lowered[max(0, position - 24):position + len(word) + 24]
            if any(qualifier in window for qualifier in QUALIFIERS):
                continue
            found.append({"file": path, "line": line, "written": text, "word": word})
    return found


def scheme_coverage(root: Path | None = None) -> dict[str, int]:
    """How many user-visible strings each scheme's terms account for."""
    index = _notations()
    counts = {key: 0 for key in SCHEMES}
    for _path, _line, text in _user_strings(root):
        hit = index.get(_fold(text))
        if hit:
            counts[hit[0]] += 1
    return counts


def audit(root: Path | None = None) -> dict:
    return {
        "near_misses": near_misses(root),
        "unqualified_claims": unqualified_claims(root),
        "coverage": scheme_coverage(root),
    }


def as_markdown(result: dict) -> str:
    lines = ["# Wording audit (NO-07)", ""]
    lines.append(f"- near misses: {len(result['near_misses'])}")
    lines.append(f"- unqualified claim words: {len(result['unqualified_claims'])}")
    uncovered = [k for k, v in result["coverage"].items() if v == 0]
    lines.append(f"- schemes with no user-visible occurrence: {', '.join(uncovered) or 'none'}")
    lines.append("")
    if result["near_misses"]:
        lines += ["## Near misses", "", "| file | line | written | term |", "|---|---|---|---|"]
        for item in result["near_misses"]:
            lines.append(f"| {item['file']} | {item['line']} | `{item['written']}` | "
                         f"`{item['term']}` |")
        lines.append("")
    return "\n".join(lines) + "\n"
