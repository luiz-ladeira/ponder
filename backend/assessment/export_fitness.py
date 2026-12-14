"""TX-03. Whether an assessment is fit to leave Ponder as an AOP-Wiki page.

The gap this closes. The only automated gate between a Ponder assessment and an
AOP-Wiki page export was ``not comp.partial``. ``partial`` is a RETRIEVAL-failure
measure: the fraction of papers the run was asked to read and did not, with
``beyond_cap`` excluded by construction. It is correct about what it measures and
it cannot see evidence adequacy. KER 31 v11 passed it with 16,749 papers
identified, 25 full texts retrieved, 125 beyond the cap, 7 papers contributing a
statement, zero in-domain study records and zero human-validated statements.

So ``partial`` stays exactly as it is, and this module adds a separate object
that answers the question the gate was being asked. Four quantities, reported
individually:

* the **read-to-identified ratio**, from ``prisma_counts``;
* the **distinct source count per rated axis**;
* the **in-domain study-record count** against the authored applicability;
* the **human-validated fraction**, per axis and overall.

**No composite score.** A single number would be ranked, thresholded and then
quoted, and there is no defensible weighting between "read 0.15 per cent of the
pool" and "zero statements reviewed by a person". The four stand separately and a
reader does the integration.

**This is a Ponder safety check and never an approval status.** A record that
passes it has not been validated, endorsed or approved by anyone; it has cleared
the minimum Ponder will let out of the door. The refusal reason and the passing
summary both say so, in those words, because the distinction is the one the
interface has been shown to blur.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The axes a KER page publishes a rating for.
RATED_AXES = ("biological_plausibility", "empirical_support",
              "quantitative_understanding")

#: The one blocking condition. Everything else is rendered and not gated: the
#: audit asked for exactly one refusal, and a second one added quietly here would
#: be a policy change wearing a bug fix's clothes.
BLOCK_REASON_NO_VALIDATION = (
    "No statement behind this rating has been validated by a person. Ponder's own "
    "interface states that human validation is required before any use of its "
    "outputs, and an AOP-Wiki page export is a use. This is a Ponder safety check, "
    "not an approval status: clearing it would mean the minimum was met, never that "
    "the assessment was validated, endorsed or approved."
)


@dataclass
class AxisFitness:
    axis: str
    rated: bool
    rating: str | None
    n_admissible: int
    n_accepted: int
    n_distinct_sources: int
    abstention_kind: str | None = None

    @property
    def human_validated_fraction(self) -> float | None:
        if not self.n_admissible:
            return None
        return self.n_accepted / self.n_admissible

    def to_dict(self) -> dict:
        return {
            "axis": self.axis, "rated": self.rated, "rating": self.rating,
            "n_admissible": self.n_admissible, "n_accepted": self.n_accepted,
            "n_distinct_sources": self.n_distinct_sources,
            "abstention_kind": self.abstention_kind,
            "human_validated_fraction": self.human_validated_fraction,
            "human_validated_sentence": (
                f"{self.n_accepted} of {self.n_admissible} statement(s) behind this "
                f"rating have been validated by a person."
                if self.n_admissible else
                "No statement was admitted for this axis."),
        }


@dataclass
class ExportFitness:
    """The four quantities, the refusal, and the sentence that frames them."""
    evaluation_id: str
    ker_id: str
    identified: int
    fulltext_retrieved: int
    papers_contributing: int
    beyond_cap: int
    read_to_identified: float | None
    study_records_total: int
    study_records_in_domain: int
    authored_domain_declared: bool
    axes: list[AxisFitness] = field(default_factory=list)
    partial: bool | None = None
    may_export: bool = False
    block_reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def human_validated_total(self) -> tuple[int, int]:
        return (sum(a.n_accepted for a in self.axes),
                sum(a.n_admissible for a in self.axes))

    def to_dict(self) -> dict:
        accepted, admissible = self.human_validated_total
        return {
            "evaluation_id": self.evaluation_id,
            "ker_id": self.ker_id,
            "read_to_identified": {
                "identified": self.identified,
                "fulltext_retrieved": self.fulltext_retrieved,
                "papers_contributing": self.papers_contributing,
                "beyond_cap": self.beyond_cap,
                "ratio": self.read_to_identified,
                "sentence": (
                    f"{self.fulltext_retrieved} of {self.identified} identified "
                    f"record(s) were read as full text"
                    + (f" ({self.read_to_identified:.4%})"
                       if self.read_to_identified is not None else "")
                    + f"; {self.papers_contributing} contributed at least one "
                    f"statement; {self.beyond_cap} were never requested because a "
                    f"cap was met."),
            },
            "per_axis": [a.to_dict() for a in self.axes],
            "study_records": {
                "total": self.study_records_total,
                "in_domain": self.study_records_in_domain,
                "authored_domain_declared": self.authored_domain_declared,
                "sentence": (
                    f"{self.study_records_in_domain} of {self.study_records_total} "
                    f"study record(s) fall inside the authored applicability domain."
                    if self.authored_domain_declared else
                    f"{self.study_records_total} study record(s); the KER authors "
                    f"declared no applicability domain, so none can be placed inside "
                    f"or outside it."),
            },
            "human_validated": {
                "accepted": accepted, "admissible": admissible,
                "fraction": (accepted / admissible) if admissible else None,
                "sentence": (f"{accepted} of {admissible} admitted statement(s) "
                             f"across all rated axes have been validated by a person."),
            },
            "partial": self.partial,
            "partial_note": (
                "`partial` is the retrieval-failure measure and is reported "
                "unchanged. It answers whether the run read what it was asked to "
                "read, not whether the evidence is adequate."),
            "may_export": self.may_export,
            "block_reasons": list(self.block_reasons),
            "status_note": (
                "export_fitness is a Ponder safety check. It is never an approval "
                "status, and clearing it is not validation, endorsement or approval "
                "by Ponder, the AOP-Wiki or the OECD."),
            "composite_score": None,
            "composite_note": (
                "Deliberately absent. There is no defensible weighting between the "
                "four quantities above; a reader integrates them."),
            "notes": list(self.notes),
        }


def _axis_result(record: Any, axis: str):
    """The per-axis result, whether ``tailored_bh`` is a dict or the typed model.

    A record built in memory carries a dict; one loaded from the store carries a
    ``TailoredBHAssessment``. Reading only the dict form is how a gate passes in a
    unit test and reports "no axis carries a rating" against a stored record.
    """
    tb = getattr(record, "tailored_bh", None)
    if tb is None:
        return None
    if isinstance(tb, dict):
        return tb.get(axis)
    return getattr(tb, axis, None)


def compute_export_fitness(record: Any) -> ExportFitness:
    """Build the fitness object from a stored record. Reads, never writes."""
    prisma = dict(getattr(record, "prisma_counts", {}) or {})
    identified = int(prisma.get("identified") or 0)
    retrieved = int(prisma.get("fulltext_retrieved") or 0)
    contributing = int(prisma.get("with_statement") or 0)
    comp = getattr(record, "completeness", None)
    beyond_cap = int(getattr(comp, "beyond_cap", 0) or 0)
    ratio = (retrieved / identified) if identified else None

    axes: list[AxisFitness] = []
    for axis in RATED_AXES:
        result = _axis_result(record, axis)
        if result is None:
            axes.append(AxisFitness(axis=axis, rated=False, rating=None,
                                    n_admissible=0, n_accepted=0,
                                    n_distinct_sources=0,
                                    abstention_kind="not_present"))
            continue
        rating = _get(result, "rating")
        rating = getattr(rating, "value", rating)
        axes.append(AxisFitness(
            axis=axis,
            rated=bool(rating) and str(rating) != "Not Specified",
            rating=str(rating) if rating is not None else None,
            n_admissible=int(_get(result, "n_admissible") or 0),
            n_accepted=int(_get(result, "n_accepted") or 0),
            n_distinct_sources=int(_get(result, "n_distinct_sources") or 0),
            abstention_kind=_get(result, "abstention_kind"),
        ))

    records = list(getattr(record, "study_records", None) or [])
    in_domain = sum(1 for r in records if _get(r, "domain_scope") == "in_domain")
    declared = _authored_domain_declared(record)

    fitness = ExportFitness(
        evaluation_id=str(getattr(record, "id", "")),
        ker_id=str(getattr(record, "ker_id", "")),
        identified=identified, fulltext_retrieved=retrieved,
        papers_contributing=contributing, beyond_cap=beyond_cap,
        read_to_identified=ratio,
        study_records_total=len(records), study_records_in_domain=in_domain,
        authored_domain_declared=declared,
        axes=axes,
        partial=bool(getattr(comp, "partial", False)) if comp else None,
    )

    rated_axes = [a for a in axes if a.rated]
    starved = [a.axis for a in rated_axes if a.n_accepted == 0]
    if not rated_axes:
        fitness.block_reasons.append(
            "No axis carries a rating, so there is no page to export.")
    elif starved:
        fitness.block_reasons.append(
            f"{BLOCK_REASON_NO_VALIDATION} Axes with zero validated statements: "
            f"{', '.join(starved)}.")

    if records and not declared:
        fitness.notes.append(
            "The KER authors declared no applicability domain, so the in-domain "
            "count is 0 by absence of a domain rather than by a study falling "
            "outside one. The two are different findings and the page block says "
            "which this is.")
    if ratio is not None and ratio < 0.05:
        fitness.notes.append(
            f"{retrieved} of {identified} identified records were read "
            f"({ratio:.4%}). The rating rests on that sample and on the relevance "
            f"ranking that chose it, not on the identified pool.")

    fitness.may_export = not fitness.block_reasons
    return fitness


def _get(obj: Any, name: str):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _authored_domain_declared(record: Any) -> bool:
    """True when the KER authors declared an applicability domain to test against."""
    try:
        from backend.assessment.domain_scope import authored_domain
    except Exception:                       # pragma: no cover - import guard only
        return False
    applicability = _get(record, "applicability")
    if applicability is None:
        structure = _get(record, "ker_structure") or {}
        applicability = _get(structure, "applicability")
    try:
        return not authored_domain(applicability).is_empty
    except Exception:
        return False


def page_block(fitness: ExportFitness) -> list[str]:
    """The lines rendered under every exported page, export or refusal.

    Rendered whether or not the export proceeds. A refused export still tells the
    user what the assessment rests on; a page that only appears when the numbers
    are good is a page whose numbers nobody reads.
    """
    payload = fitness.to_dict()
    lines = [
        "Export fitness (a Ponder safety check, not an approval status)",
        payload["read_to_identified"]["sentence"],
        payload["study_records"]["sentence"],
        payload["human_validated"]["sentence"],
    ]
    for axis in payload["per_axis"]:
        lines.append(
            f"- {axis['axis'].replace('_', ' ')}: "
            + (f"rated {axis['rating']}" if axis["rated"] else "not rated")
            + f"; {axis['n_distinct_sources']} distinct source(s); "
            + axis["human_validated_sentence"])
    lines.append(payload["partial_note"])
    lines.extend(payload["notes"])
    return lines
