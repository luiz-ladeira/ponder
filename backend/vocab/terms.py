"""
The controlled vocabularies, stated once (NO-01, NO-02).

Every status, level, origin and kind Ponder uses is defined here, in a
SKOS-shaped structure: a concept scheme with a source, and concepts carrying a
notation (the exact string that goes into data and into the XML), a label and a
definition. The Python enums, the TypeScript types and the enum lists in the
prompts are GENERATED from this (``backend.vocab.generate``), so the three
cannot drift and a term cannot be added in one of them alone.

Two rules the data encodes:

* A scheme whose source is the AOP-Wiki XSD is CLOSED and ordered. Its concepts
  are the XSD enumeration, in the XSD's order, and nothing may extend it. The
  test suite compares the scheme against ``reference/aop-wiki.xsd`` itself.
* Two confidence schemes exist and stay separate. ``confidence`` is the
  Handbook rating (High / Moderate / Low / Not Specified); ``evidence_confidence``
  describes the evidence base behind a call (High / Moderate / Low /
  Insufficient). They share three notations and differ in the fourth, which is
  exactly why they were mistaken for duplicates. :data:`CONFIDENCE_CROSSWALK`
  documents the mapping between them; merging them would make "the evidence is
  insufficient" indistinguishable from "the call is Not Specified", and those
  are different findings.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Concept:
    notation: str        # the exact string stored and exported
    label: str           # how it is shown
    definition: str      # what it means, in one sentence


@dataclass(frozen=True)
class Scheme:
    key: str
    title: str
    source: str          # where the vocabulary comes from
    closed: bool         # True when nothing may extend it
    enum_name: str       # the Python/TS type generated from it
    concepts: tuple[Concept, ...] = field(default_factory=tuple)

    @property
    def notations(self) -> tuple[str, ...]:
        return tuple(c.notation for c in self.concepts)


XSD = "reference/aop-wiki.xsd"
PONDER = "Ponder, this module"
#: The Methods2AOP supplementary table, pinned at doi:10.5281/zenodo.18400991
#: (CC BY 4.0). The study types below are the ones that record itself uses.
M2A = "Methods2AOP, doi:10.5281/zenodo.18400991"

SCHEMES: dict[str, Scheme] = {
    "confidence": Scheme(
        key="confidence", title="Confidence level", source=XSD, closed=True,
        enum_name="ConfidenceLevel",
        concepts=(
            Concept("High", "High", "The Handbook's High descriptor for this consideration."),
            Concept("Moderate", "Moderate", "The Handbook's Moderate descriptor."),
            Concept("Low", "Low", "The Handbook's Low descriptor."),
            Concept("Not Specified", "Not Specified",
                    "No call was made; the field is unrated, not rated weak."),
        )),
    "evidence_confidence": Scheme(
        key="evidence_confidence", title="Evidence confidence", source=PONDER,
        closed=True, enum_name="EvidenceConfidence",
        concepts=(
            Concept("High", "High", "The evidence base behind the call is strong."),
            Concept("Moderate", "Moderate", "The evidence base is adequate."),
            Concept("Low", "Low", "The evidence base is thin."),
            Concept("Insufficient", "Insufficient",
                    "Fewer independent sources than the threshold; the call rests on too little."),
        )),
    "biological_level": Scheme(
        key="biological_level", title="Biological organization level", source=XSD,
        closed=True, enum_name="BiologicalOrganizationLevel",
        concepts=tuple(Concept(n, n, f"The {n.lower()} rung of the biological organization ladder.")
                       for n in ("Molecular", "Organelle", "Cellular", "Tissue",
                                 "Organ", "Organ System", "Individual",
                                 "Population", "Species", "Communities",
                                 "Ecosystem", "Biosphere"))),
    "ker_detail_level": Scheme(
        key="ker_detail_level", title="Relationship detail level", source=XSD,
        closed=True, enum_name="KERDetailLevel",
        concepts=tuple(Concept(n, n, f"AOP-Wiki detail level {n}.")
                       for n in ("Hypothetical", "One to One", "Proportional",
                                 "Threshold", "Response-Response"))),
    "key_event_role": Scheme(
        key="key_event_role", title="Key event role", source=XSD, closed=True,
        enum_name="KeyEventRole",
        concepts=(Concept("MIE", "MIE", "Molecular initiating event."),
                  Concept("KE", "KE", "Intermediate key event."),
                  Concept("AO", "AO", "Adverse outcome."))),
    "adjacency": Scheme(
        key="adjacency", title="Adjacency", source=XSD, closed=True,
        enum_name="Adjacency",
        concepts=(Concept("adjacent", "adjacent",
                          "The relationship joins two consecutive key events of this AOP."),
                  Concept("non-adjacent", "non-adjacent",
                          "The relationship skips at least one key event of this AOP."))),
    "review_status": Scheme(
        key="review_status", title="Statement status", source=PONDER, closed=True,
        enum_name="StatementStatus",
        concepts=(Concept("pending", "pending", "Extracted, not yet adjudicated."),
                  Concept("accepted", "accepted", "Accepted into the scored evidence."),
                  Concept("rejected", "rejected",
                          "Excluded from scoring and never deleted, for the audit trail."))),
    "run_state": Scheme(
        key="run_state", title="Relationship run state", source=PONDER, closed=True,
        enum_name="LinkStatus",
        concepts=(Concept("pending", "pending", "Not started."),
                  Concept("running", "running", "An assessment is running."),
                  Concept("done", "done", "Assessed and stored."),
                  Concept("failed", "failed", "The run failed."),
                  Concept("cancelled", "cancelled", "The user stopped the run."))),
    "authored_origin": Scheme(
        key="authored_origin", title="Entity origin", source=PONDER, closed=True,
        enum_name="AuthoredOrigin",
        concepts=(Concept("aopwiki", "AOP-Wiki", "Read from the AOP-Wiki record."),
                  Concept("user", "user-authored", "Authored in Ponder."))),
    "level_origin": Scheme(
        key="level_origin", title="Where a level came from", source=PONDER,
        closed=True, enum_name="LevelOrigin",
        concepts=(Concept("aopwiki", "read from AOP-Wiki", "A lookup."),
                  Concept("inferred", "inferred", "The tool's guess, recorded as one."),
                  Concept("user", "placed by a user", "A person's judgement."))),
    "polarity": Scheme(
        key="polarity", title="Statement polarity", source=PONDER, closed=True,
        enum_name="StatementPolarity",
        concepts=(Concept("supporting", "supporting", "The passage supports the claim."),
                  Concept("counter", "counter-evidence",
                          "The passage weighs against the claim."))),
    # ── 7F / 7G additions: the methods catalogue's own closed vocabularies ──
    # Each is Ponder SKOS (the plan's last vocabulary row). They live here, and
    # not in the catalogue package, because NO-02's rule is one vocabulary
    # module: a second list of statuses is a second answer to "what may this
    # column hold".
    "authority": Scheme(
        key="authority", title="Catalogue row authority", source=PONDER, closed=True,
        enum_name="CatalogueAuthority",
        concepts=(
            Concept("aopwiki_authoritative", "AOP-Wiki authoritative",
                    "Read from the AOP-Wiki record; the wiki is the authority, not Ponder."),
            Concept("ponder_curated", "Ponder curated",
                    "A named person in Ponder checked the row and stands behind it."),
            Concept("ponder_proposed", "Ponder proposed",
                    "Entered in Ponder and not yet checked by a named person."),
            Concept("ponder_llm_proposed", "Ponder, model proposed",
                    "Drafted by a language model and confirmed by nobody."),
        )),
    "observation_polarity": Scheme(
        key="observation_polarity", title="Observation polarity", source=PONDER,
        closed=True, enum_name="ObservationPolarity",
        concepts=(
            Concept("supports", "supports",
                    "The reading is consistent with the key event occurring."),
            Concept("null", "null result",
                    "The method was applied and found no change; a recorded absence, not a gap."),
            Concept("contradicts", "contradicts",
                    "The reading weighs against the key event occurring."),
        )),
    "method_relevance": Scheme(
        key="method_relevance", title="Method relevance to a key event", source=PONDER,
        closed=True, enum_name="MethodRelevance",
        concepts=(
            Concept("direct", "direct",
                    "The method measures the key event itself."),
            Concept("indirect", "indirect",
                    "The method measures something that stands in for the key event."),
            Concept("unrated", "unrated",
                    "No relevance has been recorded; the field is unrated, not rated weak."),
        )),
    "catalogue_status": Scheme(
        key="catalogue_status", title="Catalogue row status", source=PONDER,
        closed=True, enum_name="CatalogueStatus",
        concepts=(
            Concept("proposed", "proposed", "Entered, not yet confirmed by a person."),
            Concept("confirmed", "confirmed", "Confirmed by a named, authenticated person."),
            Concept("rejected", "rejected",
                    "Refused by a person and kept, so the refusal is auditable."),
        )),
    # The scheme first shipped with four concepts - in vitro, in vivo,
    # in chemico, in silico - and because it is CLOSED that was not merely
    # incomplete: ``methods.set_emod_fields`` raises on any value outside the
    # scheme (backend/catalogue/methods.py:84), so a curator could not record a
    # human or an ecological study AT ALL. The Methods2AOP paper's tier 1 names
    # six study types - in vitro, in silico, in vivo, human, ecological and
    # other/unclear - so three of the six were missing outright. They are added
    # here rather than the scheme being opened, because a closed scheme is what
    # keeps free text out of the column.
    "m2a_study_type": Scheme(
        key="m2a_study_type", title="Methods2AOP study type", source=M2A, closed=True,
        enum_name="Methods2AopStudyType",
        concepts=(
            Concept("in vitro", "in vitro", "Carried out in cultured cells or tissue."),
            Concept("in vivo", "in vivo", "Carried out in a living organism."),
            # KEPT although the paper's tier 1 does not list it: the pinned
            # record's own worked-example sheet is named
            # ``EXAMPLE_in chemico_ADRA``, and the ADRA rows in examples.tsv
            # carry study type "in chemico". Dropping the term to match the
            # paper would make the data Ponder actually seeds unrepresentable,
            # and tests/unit/test_methods2aop_seed_data.py asserts every study
            # type in the seed is a concept of this scheme.
            Concept("in chemico", "in chemico",
                    "Carried out on a chemical system with no cells."),
            Concept("in silico", "in silico", "Carried out computationally."),
            # Added with the methods study-type list (2026-12-21): ex vivo and the
            # two human terms. "human" stays for the rows and seed data that carry it;
            # a new entry picks the sharper term.
            Concept("ex vivo", "ex vivo",
                    "Carried out on tissue or an organ taken from an organism."),
            Concept("human", "human",
                    "Carried out in or on human subjects, without saying whether "
                    "observational or clinical. Prefer one of the next two."),
            Concept("human observational", "human observational (epidemiological)",
                    "Observation of people without assigning an intervention, "
                    "epidemiological studies included."),
            Concept("clinical", "clinical",
                    "Carried out in patients or volunteers under a clinical protocol."),
            Concept("ecological", "ecological",
                    "Carried out on a non-human population, community or "
                    "ecosystem rather than on an individual test organism."),
            Concept("other/unclear", "other/unclear",
                    "None of the above, or the publication does not say which. "
                    "Recorded as unclear rather than guessed at."),
        )),
    "prov_activity": Scheme(
        key="prov_activity", title="Catalogue provenance activity", source=PONDER,
        closed=True, enum_name="CatalogueActivity",
        concepts=(
            Concept("extraction", "extraction", "A model read a full text and proposed the row."),
            Concept("seed", "seed", "The row came from a pinned seed dataset."),
            Concept("curation", "curation", "A person accepted, edited or refused the row."),
            Concept("import", "import", "The row came from another system's export."),
            Concept("edit", "edit", "A person changed a field of an existing row."),
        )),
    # Study design of a paper (statement engine P4): three closed fields, assigned
    # once per paper. Codes are stable and stored; labels may change. The system
    # codes mirror ``m2a_study_type`` (the catalogue's scheme) and add ex vivo; the
    # two schemes are NOT merged.
    "record_type": Scheme(
        key="record_type", title="Record type", source=PONDER, closed=True,
        enum_name="RecordType",
        concepts=(
            Concept("PRI", "Primary research", "Reports its own data."),
            Concept("SYS", "Systematic review",
                    "States a search strategy and selection criteria."),
            Concept("MAN", "Meta-analysis",
                    "Pools effect estimates (also systematic: choose this)."),
            Concept("NAR", "Narrative or other review",
                    "A review without a stated systematic method, scoping reviews included."),
            Concept("GDL", "Guideline or consensus",
                    "A practice guideline or a consensus statement."),
            Concept("OTH", "Other",
                    "An editorial, comment, letter, erratum, or a protocol without results."),
        )),
    "paper_system": Scheme(
        key="paper_system", title="System studied", source=PONDER, closed=True,
        enum_name="PaperSystem",
        concepts=(
            Concept("HUM", "Human", "Clinical or epidemiological work on people."),
            Concept("ANI", "Animal in vivo", "Work in living non-human animals."),
            Concept("EXV", "Ex vivo", "Explants or isolated tissue from an organism."),
            Concept("VIT", "In vitro", "Cells, organoids or cell-free work in a dish."),
            Concept("CHM", "In chemico", "A chemical system with no cells."),
            Concept("SIL", "In silico", "Computational work."),
            Concept("FLD", "Field or ecological", "A non-human population or ecosystem."),
            Concept("UNC", "Unclear", "The paper does not say, or the reader could not tell."),
        )),
    "paper_design": Scheme(
        key="paper_design", title="Study design", source=PONDER, closed=True,
        enum_name="PaperDesign",
        concepts=(
            Concept("RCT", "Randomised controlled trial", "Participants randomly allocated."),
            Concept("NRT", "Non-randomised controlled exposure",
                    "A controlled exposure without random allocation."),
            Concept("COH", "Cohort", "A group followed over time."),
            Concept("CCS", "Case-control", "Cases compared with controls."),
            Concept("XSE", "Cross-sectional", "Measured at one point in time."),
            Concept("CAS", "Case series or case report",
                    "An unplanned report of one or a few patients."),
            Concept("EXA", "Controlled experiment",
                    "A controlled animal experiment; the default for animal work."),
            Concept("NA", "Not applicable",
                    "Not human or animal work, or a record that is not primary research."),
        )),
}

#: How the two confidence schemes relate. Documented, not merged: the mapping
#: is lossy in one direction, and the direction it is lossy in is the one that
#: would silently turn "too little evidence to call" into "called Not
#: Specified".
CONFIDENCE_CROSSWALK: dict[str, str] = {
    "High": "High",
    "Moderate": "Moderate",
    "Low": "Low",
    "Insufficient": "Not Specified",
}


def scheme(key: str) -> Scheme:
    return SCHEMES[key]


def notations(key: str) -> tuple[str, ...]:
    return SCHEMES[key].notations


def prompt_enum_list(key: str) -> str:
    """The term list as a prompt fragment, so a prompt cannot invent a value."""
    return " | ".join(f'"{n}"' for n in notations(key))


def as_confidence(evidence_confidence: str) -> str:
    """Map an evidence-confidence value onto the Handbook rating vocabulary."""
    return CONFIDENCE_CROSSWALK[evidence_confidence]


__all__ = ["CONFIDENCE_CROSSWALK", "Concept", "SCHEMES", "Scheme",
           "as_confidence", "notations", "prompt_enum_list", "scheme"]
