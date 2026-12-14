"""
A minimal OBO reader, for pinned local subsets (NM-02, OD-09).

Deliberately small. The full OBO format carries far more than Ponder uses, and
a general parser would make the loaded content depend on a library version
rather than on the pinned file. What is read is exactly what the schema stores:
the term's id, its label, whether it is obsolete, what replaced it, and its
``is_a`` parents, which is what the ancestor closure needs.

What is NOT read, and why: logical axioms, cross-products, synonyms and
cross-references. Ponder annotates with terms and searches by parent; nothing it
does requires a reasoner, and claiming to read axioms it ignores would be worse
than not reading them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class OboTerm:
    """One ``[Term]`` stanza, reduced to what the store keeps."""
    curie: str
    label: str = ""
    obsolete: bool = False
    replaced_by: str = ""
    parents: list[str] = field(default_factory=list)


@dataclass
class OboDocument:
    """A parsed subset: its header's data-version and its terms."""
    data_version: str = ""
    terms: list[OboTerm] = field(default_factory=list)


#: Tags carry hyphens ("data-version", "format-version"), so the class is
#: not [A-Za-z_]: a tag regex that excluded the hyphen silently dropped the
#: data-version and every release was then identified by its digest alone.
_TAG = re.compile(r"^([A-Za-z_][A-Za-z_\-]*):\s*(.*)$")
#: ``is_a: GO:0008150 ! biological_process`` — the comment after ``!`` is dropped.
_COMMENT = re.compile(r"\s*!.*$")


def _value(line: str) -> tuple[str, str] | None:
    match = _TAG.match(line)
    if not match:
        return None
    tag, raw = match.groups()
    return tag, _COMMENT.sub("", raw).strip()


def parse_obo(text: str) -> OboDocument:
    """Parse OBO text into the terms Ponder stores.

    A stanza that is not ``[Term]`` is skipped entirely, including ``[Typedef]``:
    a relation is not a term, and storing one as a term would make it findable
    as an annotation target.
    """
    doc = OboDocument()
    stanza: str | None = None
    current: OboTerm | None = None

    def flush() -> None:
        if current is not None and current.curie:
            doc.terms.append(current)

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            flush()
            stanza = line[1:-1]
            current = OboTerm(curie="") if stanza == "Term" else None
            continue
        parsed = _value(line)
        if parsed is None:
            continue
        tag, value = parsed
        if stanza is None:          # header
            if tag == "data-version":
                doc.data_version = value
            continue
        if current is None:
            continue
        if tag == "id":
            current.curie = value
        elif tag == "name":
            current.label = value
        elif tag == "is_obsolete":
            current.obsolete = value.lower() == "true"
        elif tag in ("replaced_by", "consider") and not current.replaced_by:
            # ``replaced_by`` is the authoritative one; ``consider`` is a
            # suggestion and is taken only when no replacement is declared.
            if tag == "replaced_by" or not current.replaced_by:
                current.replaced_by = value
        elif tag == "is_a":
            current.parents.append(value)
    flush()
    return doc


def parse_obo_file(path: str | Path) -> OboDocument:
    """Parse an OBO file from disk."""
    return parse_obo(Path(path).read_text(encoding="utf-8"))
