"""Read the graded reference out of the pinned AOP-Wiki snapshot.

What the AOP-Wiki publishes as a GRADE, and what it publishes as prose, is the
fact this module exists to enforce. `reference/aop-wiki.xsd:385-386` types
``biological-plausibility`` and ``emperical-support-linkage`` as ``xs:string``;
`:507-508` types ``evidence`` and ``quantitative-understanding-value`` as
``confidence-level-type``. So a graded reference exists for the integrated
``evidence`` value and for quantitative understanding, and does NOT exist for the
two axes a benchmark would most like to compare. Any comparison of those two axes
needs a human arm.

The grade is a property of the relationship **within an AOP**, not of the
relationship. The same KER graded by two endorsed AOPs can carry two different
grades, and in this snapshot it often does. The unit returned here is therefore
one ``(AOP, KER, field)`` grading, with the KER carried as the clustering
variable.
"""
from __future__ import annotations

import hashlib
import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

_NS = {"a": "http://www.aopkb.org/aop-xml"}

#: The two fields the snapshot publishes as a graded confidence level.
GRADED_FIELDS: tuple[str, ...] = ("evidence", "quantitative-understanding-value")

#: OECD status strings. "Endorsed" is the tier a benchmark should default to;
#: anything wider must be reported as a stratum, not merged.
ENDORSED = "WPHA/WNT Endorsed"
UNDER_REVIEW = "Under Review"


@dataclass(frozen=True)
class ReferenceGrading:
    """One graded ``(AOP, KER, field)`` slot, with the stratum it came from."""
    aop_id: str
    ker_id: str
    field: str
    level: str
    adjacency: str
    oecd_status: str


@dataclass(frozen=True)
class SnapshotIdentity:
    """What was read, so a regenerated file can be compared to this one."""
    path: str
    release: str | None
    sha256: str
    size_bytes: int


def default_snapshot_path() -> Path:
    return Path(os.getenv("AOPWIKI_DUMP_PATH", "data/aop-wiki-snapshot.xml"))


def snapshot_identity(path: Path | str) -> SnapshotIdentity:
    """Hash the snapshot. The release string comes from the sidecar when present."""
    path = Path(path)
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    release = None
    meta = Path(str(path) + ".meta.json")
    if meta.exists():
        import json
        try:
            release = json.loads(meta.read_text()).get("release")
        except Exception:                  # pragma: no cover - a bad sidecar is not fatal
            release = None
    return SnapshotIdentity(path=str(path), release=release,
                            sha256=digest.hexdigest(), size_bytes=path.stat().st_size)


def read_gradings(path: Path | str, *,
                  statuses: tuple[str, ...] = (ENDORSED,)) -> list[ReferenceGrading]:
    """Every ``(AOP, KER, field)`` grading in the snapshot, filtered by OECD status.

    Empty and missing elements are skipped; ``Not Specified`` is KEPT, because its
    rate is a reported quantity even though it enters no ordinal statistic.
    """
    root = ET.parse(str(path)).getroot()
    vendor = root.find("a:vendor-specific", _NS)
    ker_ids: dict[str, str] = {}
    aop_ids: dict[str, str] = {}
    if vendor is not None:
        ker_ids = {r.get("id", ""): r.get("aop-wiki-id", "")
                   for r in vendor.findall("a:key-event-relationship-reference", _NS)}
        aop_ids = {r.get("id", ""): r.get("aop-wiki-id", "")
                   for r in vendor.findall("a:aop-reference", _NS)}

    out: list[ReferenceGrading] = []
    for aop in root.findall("a:aop", _NS):
        status_el = aop.find("a:status", _NS)
        status = ""
        if status_el is not None:
            status = (status_el.findtext("a:oecd-status", default="", namespaces=_NS) or "").strip()
        if statuses and status not in statuses:
            continue
        aop_guid = aop.get("id", "")
        aop_id = aop_ids.get(aop_guid) or aop_guid
        parent = aop.find("a:key-event-relationships", _NS)
        if parent is None:
            continue
        for rel in parent.findall("a:relationship", _NS):
            guid = rel.get("id", "")
            ker_id = ker_ids.get(guid) or guid
            adjacency = (rel.findtext("a:adjacency", default="", namespaces=_NS) or "").strip()
            for field in GRADED_FIELDS:
                level = (rel.findtext(f"a:{field}", default="", namespaces=_NS) or "").strip()
                if not level:
                    continue
                out.append(ReferenceGrading(
                    aop_id=str(aop_id), ker_id=str(ker_id), field=field,
                    level=level, adjacency=adjacency, oecd_status=status))
    out.sort(key=lambda g: (g.field, g.ker_id, g.aop_id))
    return out


def universe_census(gradings: list[ReferenceGrading]) -> dict:
    """How many slots a benchmark could draw from, and over how many KERs.

    A sample size means nothing without this: a plan that names ``n = 150`` is
    consuming a stated fraction of a finite universe, and must name the held-out
    complement.
    """
    by_field: dict[str, dict] = {}
    for field in GRADED_FIELDS:
        rows = [g for g in gradings if g.field == field]
        by_field[field] = {
            "slots": len(rows),
            "distinct_kers": len({g.ker_id for g in rows}),
            "distinct_aops": len({g.aop_id for g in rows}),
        }
    return by_field
