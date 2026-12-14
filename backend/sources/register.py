"""
The sources register, read from ``docs/SOURCES.yaml`` (NF-02).

One list of what Ponder reads, cites, vendors or applies a rule from, with the
version, licence, access date and checksum of each. It exists so a reader can
check a claim Ponder makes about a source without reading the code, and so an
attribution file cannot name something the register does not hold.

The register is DATA. This module only reads it and states what a complete
entry is; the content lives beside the documentation it describes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

#: Fields every entry states. ``checksum`` is required only where the source is
#: a file Ponder pins, which the entry declares with ``checksum_applicable``.
REQUIRED_FIELDS = ("name", "identifier", "version", "licence", "access_date",
                   "used_for", "verified")

#: How well a source was checked. "summary" is its own value because a citation
#: drawn from a summary of a document is not a citation of the document.
VERIFICATION_LEVELS = ("full", "partial", "summary", "none")

REGISTER_PATH = Path(__file__).resolve().parents[2] / "docs" / "SOURCES.yaml"


def load(path: Path | None = None) -> dict[str, Any]:
    import yaml

    data = yaml.safe_load((path or REGISTER_PATH).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "sources" not in data:
        raise ValueError("the sources register has no 'sources' list")
    return data


def entries(path: Path | None = None) -> list[dict[str, Any]]:
    return list(load(path)["sources"])


def incomplete_entries(path: Path | None = None) -> list[tuple[str, str]]:
    """``(source name, what is missing)`` for every entry that is not complete."""
    problems: list[tuple[str, str]] = []
    for entry in entries(path):
        name = str(entry.get("name") or "<unnamed>")
        for field in REQUIRED_FIELDS:
            if not entry.get(field):
                problems.append((name, f"missing {field}"))
        if entry.get("verified") not in VERIFICATION_LEVELS:
            problems.append((name, f"verified={entry.get('verified')!r} is not one "
                                   f"of {', '.join(VERIFICATION_LEVELS)}"))
        if (entry.get("checksum_applicable") and entry.get("checksum") is None
                and not entry.get("checksum_pending")):
            problems.append((name, "pins a file but records no checksum"))
    return problems


def pending_checksums(path: Path | None = None) -> list[tuple[str, str]]:
    """Sources that will be pinned, with the reason they are not pinned yet.

    A source Ponder will depend on but has not yet fixed to a digest is a known
    gap, not a complete entry. It is declared here rather than left to a blank
    field, which reads the same as "no checksum applies".
    """
    return [(str(e.get("name", "")), str(e.get("checksum_pending", "")))
            for e in entries(path)
            if e.get("checksum_applicable") and e.get("checksum") is None]


def names(path: Path | None = None) -> set[str]:
    return {str(e.get("name", "")) for e in entries(path)}


def unregistered_names(attributions: list[str], path: Path | None = None) -> list[str]:
    """Names in an attribution file that the register does not hold."""
    known = names(path)
    return [n for n in attributions if n and n not in known]


__all__ = ["REGISTER_PATH", "REQUIRED_FIELDS", "VERIFICATION_LEVELS", "entries",
           "incomplete_entries", "load", "names", "pending_checksums",
           "unregistered_names"]
