"""Does this relationship have a QUANTITATIVE OBJECT in the evidence at all?

Across the twenty-run study, quantitative understanding read Low in 20 of 20 runs.
Two explanations fit that: the rubric is unreachable from the evidence Ponder can
cite, or the corpus never contained a quantitative object to cite. They call for
opposite fixes, and nothing in the record distinguished them — so this module
answers the question deterministically, from the admitted statements and the
dossier's quantitative register, with no LLM call and no judgement.

A quantitative object is one of three things:

* an EQUATION or fitted model relating the two events;
* a POINT ESTIMATE with units — a BMD, EC/IC value, threshold or slope factor;
* a MEASURED LAG — a time to effect read off a time course, not inferred.

The detector is deliberately conservative about prose. "Increased in a
dose-dependent manner" is a direction, not a quantity, and treating it as one is
exactly how a Low rating would come to look unjustified.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

#: A number with a unit, which is what separates a measurement from a mention.
#: The unit list is the one that actually occurs in this literature; an unlisted
#: unit yields a miss rather than a guess, and a miss is reported as such.
_UNIT = (
    r"(?:[pnµumcdk]?[gMLl]|mol|mmol|µmol|nmol|pmol|mg|µg|ng|kg|g|mL|L|"
    r"mg/kg|mg/kg/day|µg/L|ng/mL|mg/L|ppm|ppb|%|fold|h|hr|hrs|hours|min|"
    r"minutes|s|sec|days?|weeks?|months?|nM|µM|mM|M)"
)
_NUMBER = r"\d+(?:[.,]\d+)?(?:\s*[x×]\s*10\s*[-−^]?\d+)?"

#: A named point estimate. The name is required: a bare number with a unit is a
#: dose that was administered, which every study reports and which says nothing
#: about the relationship between the two events.
_POINT_ESTIMATE = re.compile(
    r"\b("
    r"BMDL?\d*|benchmark\s+dose|"
    r"[EIL]C\d{1,3}|ED\d{1,3}|LD\d{1,3}|"
    r"K[dim]|IC\d{1,3}|"
    r"NOA?EL|LOA?EL|"
    r"threshold|slope\s+factor|potency|half[-\s]?maximal"
    r")\b[^.\n]{0,40}?" + _NUMBER + r"\s*" + _UNIT,
    re.IGNORECASE,
)

#: An explicit functional form or fitted model.
_EQUATION = re.compile(
    r"(?:"
    r"[A-Za-z]\s*=\s*[^.\n]{3,60}|"
    r"\b(?:Hill|logistic|sigmoid(?:al)?|exponential|linear|power[-\s]law|"
    r"Michaelis[-\s]?Menten|Emax)\b[^.\n]{0,30}?\b(?:model|equation|fit|curve|"
    r"function|regression)\b|"
    r"\b(?:model|equation|fit|curve|regression)\b[^.\n]{0,30}?\b(?:R\s*\^?2|R2|"
    r"r\s*=\s*[.0]|adjusted\s+R)"
    r")",
    re.IGNORECASE,
)

#: A measured lag: a time with a unit tied to an observation of a change.
_MEASURED_LAG = re.compile(
    r"\b(?:within|after|by|at|following|lag|latency|onset|time[-\s]to)\b"
    r"[^.\n]{0,30}?" + _NUMBER + r"\s*"
    r"(?:h|hr|hrs|hours?|min|minutes?|s|sec|seconds?|days?|weeks?)\b",
    re.IGNORECASE,
)

#: Phrases that describe a direction rather than a quantity. Present here so the
#: reason a statement did NOT count is explicit when it is reported.
_DIRECTION_ONLY = re.compile(
    r"\b(?:dose[-\s]dependent(?:ly)?|concentration[-\s]dependent(?:ly)?|"
    r"time[-\s]dependent(?:ly)?|increased?|decreased?|elevated|reduced|"
    r"correlat(?:ed|ion)|associated)\b",
    re.IGNORECASE,
)


@dataclass
class QuantitativeObject:
    """What was found, and where. Empty is a finding, not a failure."""
    has_equation: bool = False
    has_point_estimate: bool = False
    has_measured_lag: bool = False
    #: (kind, pmcid, the matched text) — so a reader can check every hit.
    evidence: list[tuple[str, str, str]] = field(default_factory=list)
    #: Statements that look quantitative but state only a direction. Reported
    #: because "nothing quantitative was found" invites the objection that the
    #: detector missed the obvious, and this is the answer to it.
    direction_only_count: int = 0

    @property
    def found(self) -> bool:
        return self.has_equation or self.has_point_estimate or self.has_measured_lag

    def summary(self) -> str:
        if not self.found:
            return (
                "No quantitative object was found in the literature read for this "
                "run: no equation or fitted model relating the two events, no "
                "benchmark dose, EC/IC value or threshold with units, and no lag "
                "measured from a time course."
                + (f" {self.direction_only_count} statement(s) describe a "
                   f"dose- or time-dependent DIRECTION without a quantity, which "
                   f"is not a quantitative characterisation."
                   if self.direction_only_count else "")
            )
        kinds = [k for k, present in (
            ("an equation or fitted model", self.has_equation),
            ("a point estimate with units", self.has_point_estimate),
            ("a lag measured from a time course", self.has_measured_lag),
        ) if present]
        return (
            "Quantitative object(s) present in the evidence: "
            + ", ".join(kinds)
            + f" ({len(self.evidence)} supporting span(s))."
        )


def detect(record) -> QuantitativeObject:
    """Scan the admitted statements and the dossier's quantitative register.

    Pure: reads the record, writes nothing. Both sources are scanned because they
    fail in opposite directions — a statement carries the claim but may paraphrase
    the number away, while a register row carries the number but only where a paper
    was asked for one.
    """
    from backend.models import StatementStatus

    out = QuantitativeObject()

    def _scan(text: str, pmcid: str) -> None:
        if not text:
            return
        for kind, pattern, flag in (
            ("equation", _EQUATION, "has_equation"),
            ("point_estimate", _POINT_ESTIMATE, "has_point_estimate"),
            ("measured_lag", _MEASURED_LAG, "has_measured_lag"),
        ):
            m = pattern.search(text)
            if m:
                setattr(out, flag, True)
                out.evidence.append((kind, pmcid, m.group(0).strip()[:120]))

    for stmt in (record.statements or []):
        if stmt.status == StatementStatus.REJECTED:
            continue
        pmcid = stmt.span.pmcid if stmt.span else "?"
        quote = stmt.span.verbatim_quote if stmt.span else ""
        before = len(out.evidence)
        # The QUOTE is scanned, not the claim: the claim is the model's paraphrase
        # and a number in it that is not in the quote is not grounded.
        _scan(quote, pmcid)
        if len(out.evidence) == before and _DIRECTION_ONLY.search(quote or ""):
            out.direction_only_count += 1

    for row in (getattr(record, "quantitative_findings", None) or []):
        # A register row's own value field, plus the sentence it points at.
        _scan(f"{row.statement} {row.value or ''}", row.pmcid)
        if row.span and row.span.verbatim_quote:
            _scan(row.span.verbatim_quote, row.pmcid)

    # A grounded dose on BOTH arms of one study record is a measured relationship
    # between the two events even when no sentence states it as one: the dose and
    # the response are each verified, and the record pairs them.
    for rec in (getattr(record, "study_records", None) or []):
        if rec.up_dose_span is not None and rec.dn_dose_span is not None:
            out.has_point_estimate = True
            out.evidence.append(
                ("paired_doses", rec.pmcid,
                 f"upstream {rec.up_dose} / downstream {rec.dn_dose}"))
        elif rec.up_dose_span is not None and rec.dn_incidence_span is not None:
            out.has_point_estimate = True
            out.evidence.append(
                ("dose_and_incidence", rec.pmcid,
                 f"{rec.up_dose} \u2192 {rec.dn_incidence}"))

    return out


#: Which Annex 2 cells a verbatim-quotable corpus can actually reach. Deterministic
#: and the same for every run, so it belongs in the methods note rather than in a
#: narrative that might phrase it differently each time.
REACHABILITY_NOTE = (
    "Reachability of the Annex 2 descriptors from this evidence base. Both High and "
    "Moderate quantitative understanding require that the state of the downstream "
    "event be predictable from a measured value of the upstream event \u2014 High "
    "without, Moderate with, known modulating factors accounted for. A narrative "
    "passage cannot establish that: it takes an equation, a fitted model, or a "
    "point estimate with units, and those appear in figures, tables and "
    "supplementary files more often than in quotable prose. Where this run found no "
    "such object, a Low rating reports the state of the citable evidence rather than "
    "a judgement that the relationship is unquantified in the wider literature, and "
    "the three subsections above are the substantive output of this section."
)
