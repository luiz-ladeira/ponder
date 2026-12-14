"""
NA-19: the mapping from Ponder's concepts onto EMOD, stated up front.

EMOD is the Evidence Model, named as the published AOP-Wiki LinkML schema
names it. The 2026-12-09 plan used "Effect Model Description" for the same
thing; the schema's own term wins, because the schema is what an export is
validated against and two names for one vocabulary is how a mapping drifts.
Mapping to it after the fact means
discovering, at export time, that a Ponder concept has no EMOD counterpart and
inventing one. The three correspondences the plan names are therefore declared
here, at the source boundary, and asserted by a test:

    Ponder                                EMOD
    ───────────────────────────────────── ────────────
    KE measurement                        Assay
    StudyEvidenceRecord, per key event    Observation
    KER axis evidence                     Evidence

What this module does NOT claim. It is a vocabulary correspondence, not a
serialiser: nothing here writes EMOD XML, and a Ponder record is not an EMOD
record until something validates it against the EMOD schema. Keeping the two
apart is deliberate — a mapping that is also the writer cannot be reviewed
without reading the writer.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConceptMapping:
    """One Ponder concept and the EMOD class it corresponds to."""
    ponder: str
    emod: str
    note: str


#: The declared correspondences. Append-only: removing one silently changes the
#: meaning of every export that has already been produced.
MAPPINGS: tuple[ConceptMapping, ...] = (
    ConceptMapping(
        ponder="ke_measurement",
        emod="Assay",
        note="How a key event is measured. In AOP-Wiki XML this is "
             "measurement-methodology, which the parser reads and, until NA-08, "
             "discards.",
    ),
    ConceptMapping(
        ponder="study_evidence_record",
        emod="Observation",
        note="One study's reading of one key event: what was measured, in what "
             "system, with what result. One record per key event per study.",
    ),
    ConceptMapping(
        ponder="ker_axis_evidence",
        emod="Evidence",
        note="The graded evidence on one axis of one relationship (biological "
             "plausibility, empirical support, quantitative understanding).",
    ),
)

#: Ponder concept → EMOD class.
PONDER_TO_EMOD: dict[str, str] = {m.ponder: m.emod for m in MAPPINGS}

#: EMOD class → Ponder concept. Injective by construction; the test asserts it.
EMOD_TO_PONDER: dict[str, str] = {m.emod: m.ponder for m in MAPPINGS}


def emod_class(ponder_concept: str) -> str:
    """The EMOD class for a Ponder concept. Raises for an unmapped concept."""
    try:
        return PONDER_TO_EMOD[ponder_concept]
    except KeyError:
        raise KeyError(
            f"{ponder_concept!r} has no declared EMOD correspondence; "
            f"declared: {', '.join(sorted(PONDER_TO_EMOD))}"
        ) from None
