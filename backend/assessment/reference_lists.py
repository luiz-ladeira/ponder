"""The reference list of an assessment, as lines ready to print.

One function turns a partition (``reference_use.partition_references``) and the
article metadata into APA entries for the USED papers only, in APA order, with
the year letters computed over every paper in ``metas``. For an AOP the caller
passes the union of the children's metadata, so a letter means the same on the
AOP page and on each child.

A paper whose author or year was never retrieved cannot be formatted by the
engine; it is listed after the others with the plain fallback sentence of
``citations.reference_entry``.
"""

from __future__ import annotations

import html as _html
from dataclasses import dataclass, field

from backend.assessment import apa
from backend.assessment.citations import reference_entry
from backend.assessment.reference_use import RefPartition, unused_lines


@dataclass
class ListedRef:
    pmcid: str                       # the first used PMCID that names this paper
    text: str
    html: str
    md: str
    complete: bool = True
    pmcids: list[str] = field(default_factory=list)


# The methodology literature the report text cites (Becker et al. 2015, Collier 2003,
# Phillips & Goodman 2004). One constant, so each is listed wherever it is cited.
# Author lists, titles and DOIs are those held in backend/api/app.py (the About page).
METHODOLOGY_REFERENCES: tuple[apa.Ref, ...] = (
    apa.Ref("Becker, R. A., et al.", "2015",
            "Increasing scientific confidence in adverse outcome pathways: Application of tailored "
            "Bradford-Hill considerations for evaluating weight of evidence",
            "Regulatory Toxicology and Pharmacology", "72", "3", "514\u2013537",
            "https://doi.org/10.1016/j.yrtph.2015.04.004"),
    apa.Ref("Collier, A. C.", "2003",
            "The role of structured expert judgment in integrated risk assessment",
            "Human and Ecological Risk Assessment", "9", "4", "971\u2013987",
            "https://doi.org/10.1080/713610016"),
    apa.Ref("Phillips, C. V., & Goodman, K. J.", "2004",
            "The missed lessons of Sir Austin Bradford Hill",
            "Epidemiologic Perspectives & Innovations", "1", "1", "3",
            "https://doi.org/10.1186/1742-5573-1-3"),
)


def methodology_references() -> list[ListedRef]:
    """The methodology references, to follow the evidence papers in a report's list."""
    return [ListedRef("", r.text, r.html, r.md) for r in METHODOLOGY_REFERENCES]


def unique_metas(*groups) -> list[dict]:
    """Metadata dicts from several records, one per PMCID, first seen kept."""
    out: dict[str, dict] = {}
    for group in groups:
        for m in group or []:
            if m and m.get("pmcid"):
                out.setdefault(m["pmcid"], m)
    return list(out.values())


def listed_references(partition: RefPartition, metas) -> list[ListedRef]:
    """APA entries for the used papers, then fallback lines for unciteable ones."""
    metas = unique_metas(metas)
    by_pmcid = {m["pmcid"]: m for m in metas}
    used = [u.pmcid for u in partition.used]
    citable = [p for p in used if _citable(by_pmcid.get(p))]
    entries = apa.build_reference_list(metas, cited_order=citable)
    out: list[ListedRef] = []
    seen: set[str] = set()
    for pmcid, entry in entries.items():
        if entry.key in seen:
            continue
        seen.add(entry.key)
        ref = entry.reference
        out.append(ListedRef(pmcid, ref.text, ref.html, ref.md, True,
                             [p for p in entry.pmcids if p in used]))
    for pmcid in used:
        if pmcid in citable:
            continue
        text, _ = reference_entry(by_pmcid.get(pmcid), pmcid)
        out.append(ListedRef(pmcid, text, _html.escape(text, quote=False), text, False, [pmcid]))
    return out


def _citable(meta: dict | None) -> bool:
    return bool(meta and apa.parse_authors(meta) and str(meta.get("year") or "").strip())


def reference_payload(partition: RefPartition, metas) -> dict:
    """The ``references`` block the interface reads: used and unused papers.

    ``used`` is in APA order (first author, year, title), the order of the
    printed reference list; papers the engine cannot format come last.
    """
    from backend.assessment.reference_use import REASON_LABELS

    metas = unique_metas(metas)
    by_pmcid = {m["pmcid"]: m for m in metas}
    entries = apa.build_reference_list(metas, cited_order=[u.pmcid for u in partition.used])
    rank = {p: i for i, p in enumerate(entries)}
    used = []
    for u in sorted(partition.used, key=lambda u: rank.get(u.pmcid, len(rank))):
        row = u.model_dump()
        row["apa"] = apa_block(entries.get(u.pmcid), by_pmcid.get(u.pmcid), u.pmcid)
        used.append(row)
    unused = [{**u.model_dump(), "label": REASON_LABELS.get(u.reason, u.reason)}
              for u in partition.unused]
    return {"used": used, "unused": unused}


def apa_block(entry, meta: dict | None, pmcid: str) -> dict:
    """``{in_text, in_text_narrative, reference, reference_html}`` for one paper."""
    if entry is not None and _citable(meta):
        return {"in_text": entry.in_text, "in_text_narrative": entry.in_text_narrative,
                "reference": entry.reference.text, "reference_html": entry.reference.html}
    text, _ = reference_entry(meta, pmcid)
    return {"in_text": "", "in_text_narrative": "", "reference": text,
            "reference_html": _html.escape(text, quote=False)}


def apa_by_pmcid(metas, used=None) -> dict[str, dict]:
    """``pmcid -> apa block`` for every paper in ``metas``, computed on read.

    Year letters are computed over the ``used`` PMCIDs only (the papers in the
    reference list), so a letter in prose always matches the list; a paper not
    used is formatted without one.
    """
    metas = unique_metas(metas)
    entries = apa.build_reference_list(metas)
    if used is not None:
        entries.update(apa.build_reference_list(metas, cited_order=list(used)))
    return {m["pmcid"]: apa_block(entries.get(m["pmcid"]), m, m["pmcid"]) for m in metas}


# ── 'References not used' ────────────────────────────────────────────────────

UNUSED_HEADING = "References not used"
UNUSED_INTRO = ("Papers the assessment met but does not rest on, each with the reason "
                "it is not in the reference list above.")


def unused_md(partition: RefPartition) -> list[str]:
    """The Markdown block, or an empty list when every paper met is used."""
    lines = unused_lines(partition)
    if not lines:
        return []
    return ["", f"### {UNUSED_HEADING}", "", UNUSED_INTRO, ""] + [f"- {x}" for x in lines] + [""]


def unused_html(partition: RefPartition) -> str:
    lines = unused_lines(partition)
    if not lines:
        return ""
    items = "".join(f"<li>{_html.escape(x)}</li>" for x in lines)
    return f"<h5>{UNUSED_HEADING}</h5><p>{_html.escape(UNUSED_INTRO)}</p><ul>{items}</ul>"


def attach_references(data: dict, kind: str, record, children=None) -> dict:
    """Add the derived APA fields and the used/unused split to an API payload.

    Nothing here is stored: it is computed on every read from the record, so a
    rejected statement changes the next answer. A KER or KE payload gains
    ``apa`` on each ``articles_metadata`` row; every payload gains ``references``.
    """
    from backend.assessment.reference_use import partition_references

    kids = list(children or [])
    metas = unique_metas(getattr(record, "articles_metadata", None),
                         *[c.articles_metadata for c in kids])
    partition = partition_references(kind, record, kids or None)
    if kind != "aop":
        blocks = apa_by_pmcid(metas, [u.pmcid for u in partition.used])
        rows = [{**m, "apa": blocks[m["pmcid"]]} if m.get("pmcid") in blocks else m
                for m in data.get("articles_metadata") or metas]
        data["articles_metadata"] = rows
    data["references"] = reference_payload(partition, metas)
    _relabel_tables(data, record, kids)
    return data


def _relabel_tables(data: dict, record, kids) -> None:
    """Recompute the citation label of every table reference, so stored text never shows."""
    from backend.assessment.citations import citation_index, relabelled

    index = citation_index(record, kids or None)
    tables = [tr.get("table_rows") for tr in (data.get("topic_results") or {}).values()]
    for end in (data.get("ke_content") or {}).values():
        tables += [end.get("groups"), end.get("measurements")]
    for rows in tables:
        for row in rows or []:
            if isinstance(row, dict) and row.get("references"):
                row["references"] = relabelled(row["references"], record, index)
