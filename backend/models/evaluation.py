"""Evaluation superset models — export-ready XSD superset."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from backend.sources.source_ref import PonderStatus, SourceRef

from .xsd_types import ConfidenceLevel, KERStructure, KeyEventStructure


class EvidenceConfidence(str, Enum):
    """Quality/quantity of underlying evidence — orthogonal axis to rating."""
    HIGH = "High"
    MODERATE = "Moderate"
    LOW = "Low"
    INSUFFICIENT = "Insufficient"  # fewer sources than independence threshold


class StatementStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"  # excluded from scoring but never deleted (audit trail)


class Stance(str, Enum):
    """How a finding relates to the hypothesis it is used for.

    One value per use, never two booleans: for one atomic claim the pair
    (supports, counter) = (true, true) has no meaning, and (false, false) is a real
    state, ``context``. The two booleans the API and the exports carry are derived
    from this value (``GroundedStatement.supports`` and ``.counter``).
    """
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    CONTEXT = "context"


#: Why a ``contradicts`` statement contradicts. Required when contradicting.
COUNTER_REASONS: tuple[str, ...] = (
    "no_effect",              # both ends measured in the same group, no change
    "opposite_direction",     # the downstream change went the other way
    "order_or_time",          # the downstream change came first or not in step
    "dose_or_incidence",      # the downstream change did not follow the upstream dose
    "alternative_or_scope",   # an alternative explanation, or a narrower population
    "other",
)

STANCE_BY = ("llm", "rule", "human")
STANCE_STATUS = ("auto", "check", "confirmed")


class PassageSpan(BaseModel):
    pmcid: str
    section_xpath: str        # e.g. "body/sec[2]/p[3]"
    paragraph_index: int
    char_start: int
    char_end: int
    verbatim_quote: str       # stored at write time, never regenerated
    #: The model's own trim, before the span was widened to sentence boundaries.
    #:
    #: Only 30% of recurring statements across the 20-run study had a byte-identical
    #: quote, yet 91% of the non-identical overlapping pairs cut the SAME sentences
    #: (median drift 8-9 characters, 97% nested). The disagreement was about where to
    #: stop trimming, not about which text supports the claim, so the stored span is
    #: canonicalised to sentence boundaries and span identity becomes a usable test
    #: for "the same evidence". This field keeps what the model actually pointed at,
    #: so the widening is auditable and nothing it chose is lost.
    #: None on rows written before canonicalisation, and when the quote already
    #: covered whole sentences.
    model_quote: str | None = None
    #: Sentence indices within the paragraph, when the span was addressed in the
    #: sentence vocabulary. Inclusive on both ends.
    sentence_start: int | None = None
    sentence_end: int | None = None
    #: "sentence" when the model named sentence indices and the server
    #: reconstructed the quote from its own offsets; "char" when the model supplied
    #: quote text that the server had to locate. The two are kept distinguishable
    #: because they have different failure modes and different reproducibility:
    #: a sentence index cannot be mis-transcribed by a character, which is what the
    #: 0.30 byte-identical-quote figure was measuring.
    span_vocabulary: str = "char"
    #: Name and version of the segmenter that cut the boundaries, e.g. "pysbd 0.3.4".
    #: Every offset in this span depends on it: changing the segmenter silently
    #: re-cuts every span in the database.
    segmenter: str | None = None


class GroundedStatement(BaseModel):
    """One claim grounded in a verbatim passage. No span → construction error."""
    id: str
    # Human-readable identity, assigned once on first persist and STABLE across
    # reuse: a statement reused in another KER keeps the code it was first given,
    # which is what makes "every KER this statement appears in" answerable.
    # Format: PS + six digits, no topic, direction or paper letters (they can all
    # change after the code is issued) — see ``backend.store.statement_ids``.
    public_id: str | None = None
    evaluation_id: str
    consideration_key: str    # e.g. "tbh_biological_plausibility", "bh_temporality"
    claim: str
    #: Which end of the relationship the claim is about: "upstream" or
    #: "downstream" (one key event on its own) or "link" (the relationship between
    #: them). None on rows written before attribution, and when the extractor
    #: did not say. It lets a per-key-event evidence view and reference list be
    #: built from statements already admitted; it changes no rating.
    ke_end: str | None = None
    span: PassageSpan         # mandatory — absent span is a failing test
    study_design_tier: int = Field(default=3, ge=1, le=6)  # legacy; metadata only, not used in score formula
    #: Display text of the source paper's design record, for example "Primary
    #: research, Animal in vivo, Controlled experiment". DERIVED from ``paper_design``;
    #: nothing reads it as data. Empty when the paper has no record.
    study_type: str = ""
    #: The source paper's design codes as they stood when the statement was grounded
    #: (``record_type``, ``system``, ``design``, ``design_status``): a copy of the
    #: shared ``paper`` row, so a stored rating can be read back without the table.
    paper_design: dict[str, str | None] | None = None
    #: Set only when the paper mixes systems and this passage belongs to another one
    #: than the paper's own: a ``paper_system`` code and the exact sentence that shows it.
    system_override: str | None = None
    system_override_quote: str | None = None
    #: Stance toward the hypothesis this statement is used for. ``supports`` and
    #: ``counter`` below are derived from it; both false means ``context``.
    stance: Stance = Stance.SUPPORTS
    #: Why it contradicts (one of ``COUNTER_REASONS``); None unless contradicting.
    counter_reason: str | None = None
    #: About ten words naming the observed fact the stance rests on.
    stance_basis: str = ""
    #: Who set the stance: the extraction model, a rule (structured producers), a person.
    stance_by: Literal["llm", "rule", "human"] = "llm"
    #: ``check`` when the blind second pass disagreed; ``confirmed`` once a person has.
    stance_status: Literal["auto", "check", "confirmed"] = "auto"
    #: The shortest exact phrase of the quote that carries the value, and where it
    #: sits in ``span.verbatim_quote`` (``key_start`` inclusive, ``key_end``
    #: exclusive, located server-side). Display metadata only: the card highlights
    #: it and it is no part of span identity.
    key_text: str | None = None
    key_start: int | None = None
    key_end: int | None = None
    #: For evidence from a table: ``row_label``, ``column_header``, ``cell_value``.
    table_ref: dict[str, str] | None = None
    #: The checks of ``assessment.statement_gate`` this statement failed (empty when
    #: it passed them all). Recorded even while the caps are log-only.
    gate: list[str] = Field(default_factory=list)
    #: The entailment verdict of the claim against its own quote:
    #: entails | partial | contradicts | unrelated. Log-only; None until checked.
    entailment: str | None = None
    status: StatementStatus = StatementStatus.PENDING
    #: Whether this statement was put in front of a rating call.
    #:
    #: ADMISSION and SELECTION are different questions, and conflating them cost
    #: 1,971 of 4,620 proposed statements (42.7%) across the 20-run study. A
    #: statement is ADMITTED when its quote verifies verbatim against the indexed
    #: paragraph — that is a property of the statement. It is SELECTED when it
    #: reaches a rating prompt, which is a budgeting decision about prompt size.
    #: The per-axis cap used to be applied at admission, inside an 8-thread pool,
    #: so the evidence a rating read was decided by HTTP completion order: on
    #: KER 302 the empirical-support call read a sample whose source papers agreed
    #: only 53% between replicates of the same query.
    #:
    #: Everything that grounds is now admitted and stored; selection happens once,
    #: afterwards, in a deterministic order (see assessment.statement_selection).
    #: An unselected statement is real evidence that did not fit the prompt budget
    #: — it is kept, shown, and counted, never silently discarded.
    selected_for_rating: bool = True
    #: Rank within its (consideration_key, supports) bucket under the selection
    #: order. 0 is the first selected. None on rows written before the split.
    selection_rank: int | None = None
    # Provenance / statement-bank reuse. Defaults keep legacy rows loading.
    #   origin="epmc"  → grounded fresh from this run's Europe PMC retrieval
    #   origin="bank"  → reused from the statement bank (a prior grounded statement
    #                    matched to THIS KER by mechanism similarity)
    origin: str = "epmc"
    reused_from_evaluation_id: str | None = None
    reused_from_ker_id: str | None = None
    #: The bank row this copy came from. Needed to answer "was this statement
    #: reused INTO project P", which is half of the bank's visibility rule:
    #: the source evaluation and KER are too coarse, because two statements
    #: from one evaluation can have different reuse histories and scoping on
    #: the evaluation would show a project a statement it never reused.
    #: Absent on copies written before the rule, which therefore stay inside
    #: their originating project.
    reused_from_statement_id: str | None = None
    bank_validation_status: str | None = None  # status the statement held in the bank at reuse time
    mechanism_similarity: float | None = None  # 0-1 mechanism-match score when reused
    #: How many independent extractions of this evidence were seen. 1 for a
    #: statement grounded once; incremented when a statement-bank seed matched a
    #: freshly-extracted statement after extraction (same axis, same stance, same
    #: paragraph, overlapping span) and was merged into it rather than appended.
    #:
    #: ADVISORY PROVENANCE ONLY. No verdict code reads it, nothing weights a
    #: rating by it, and it does not substitute for human validation: a claim that
    #: two runs agreed on is still one claim about one passage, and corroboration
    #: counted this way measures recurrence of an extraction, not independent
    #: replication in the literature.
    corroboration_count: int = Field(default=1, ge=1)
    #: Evaluation ids whose banked statements were merged into this one, in merge
    #: order. Empty on a statement nothing corroborated.
    corroborated_by_evaluation_ids: list[str] = Field(default_factory=list)
    #: Set by the scope reviewer, which may mark but never delete. A statement can
    #: be verbatim-perfect and still not be evidence about THIS relationship — the
    #: opposite perturbation, a different node, the right biology under the wrong
    #: axis. Grounding verification cannot catch any of those, because each is a
    #: true statement about the paper.
    scope_verdict: str | None = None
    scope_reason: str = ""
    #: Whether the flag is wired into selection. False until the classifier's
    #: precision is measured: excluding grounded evidence on an unmeasured
    #: classifier loses it invisibly.
    scope_excluded: bool = False
    #: The licence of the SOURCE paper, as the gate read it when the statement
    #: was grounded (full-text plan 7c). ``UNKNOWN`` on every row written before
    #: it existed, and an ``UNKNOWN`` quote is the most restrictive tier on every
    #: release surface (``export.source_licence.quote_for_release``).
    source_licence: str = "UNKNOWN"
    source_licence_url: str | None = None
    licence_checked_at: datetime | None = None
    #: The verification triple, so a reader holding the paper can re-check the
    #: quote without Ponder keeping the article: SHA-256 of the normalised quote,
    #: SHA-256 of the normalised paragraph around it, and the quote's offsets in
    #: that paragraph as "start:end".
    quote_sha256: str | None = None
    context_sha256: str | None = None
    quote_offsets: str | None = None
    #: The distinct papers behind the statement that the viewing assessment may see,
    #: filled by the loader from the evidence items (statement engine P7). Derived,
    #: so it is not stored in any payload; empty on a statement built in memory,
    #: where ``papers`` falls back to the statement's own span.
    paper_pmcids: list[str] = Field(default_factory=list, exclude=True)

    @property
    def papers(self) -> list[str]:
        """The paper count's source: the loaded papers, else the span's own paper."""
        if self.paper_pmcids:
            return self.paper_pmcids
        return [self.span.pmcid] if self.span and self.span.pmcid else []

    @model_validator(mode="before")
    @classmethod
    def _stance_from_supports(cls, data):
        """Constructor shorthand: ``supports=True/False`` names a stance.

        ``False`` means ``contradicts`` here because that is what a caller who
        passes the boolean means; ``context`` has to be named through ``stance``.
        A payload that carries ``stance`` ignores the derived booleans it dumped.
        """
        if isinstance(data, dict) and "stance" not in data and "supports" in data:
            data = {**data, "stance": "supports" if data["supports"] else "contradicts"}
        return data

    @model_validator(mode="after")
    def _reason_only_when_contradicting(self):
        if self.stance is Stance.CONTRADICTS:
            if self.counter_reason is None:
                self.counter_reason = "other"
        else:
            self.counter_reason = None
        if self.counter_reason is not None and self.counter_reason not in COUNTER_REASONS:
            raise ValueError(f"counter_reason {self.counter_reason!r} is not one of {COUNTER_REASONS}")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def supports(self) -> bool:
        return self.stance is Stance.SUPPORTS

    @computed_field  # type: ignore[prop-decorator]
    @property
    def counter(self) -> bool:
        return self.stance is Stance.CONTRADICTS


class StudyEvidenceRecord(BaseModel):
    """
    Per-species study record used ONLY by empirical_support (design §3). A
    GroundedStatement (one claim, one span) cannot express concordance, which is
    relational; this record captures the upstream/downstream measurements side by
    side so dose/temporal/incidence concordance can be judged.

    Each numeric field is grounded by its OWN verbatim span; a field whose span
    cannot be verified is dropped (the same no-quote-without-span invariant).
    """
    # Built from model output, where a number may arrive where text is
    # expected ("15" and 15 are the same group size). Coerced rather than
    # rejected: a live run died on exactly this, and losing a whole
    # assessment to the type of one optional descriptive field is the worse
    # outcome. Values that must be grounded are unaffected — those are
    # verified against the source text, which is a separate check.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    id: str
    evaluation_id: str
    species: str
    sex: str | None = None
    life_stage: str | None = None
    stressor: str | None = None
    # Experimental group/arm each measurement was taken in, as the paper names it
    # (e.g. "10 mg/kg, 28 d, males"), plus the reported group size. Concordance
    # requires BOTH key events to have changed in the SAME arm: a paper reporting an
    # upstream change in one experiment and a downstream change in another is not a
    # study showing dependent change in both events (audit finding A8). When either
    # arm is unreported the pair is UNDETERMINED, not concordant.
    up_arm: str | None = None
    dn_arm: str | None = None
    #: Written by the concordance re-read (Handbook A.3.2), which is the only pass
    #: that reads the two arms as a pair. ``same_experiment`` false is a finding
    #: about this paper's design, not a missing value: two arms measured in
    #: different cohorts do not establish a dose-response relationship between them.
    same_experiment: bool | None = None
    dose_concordance: str = ""
    temporal_concordance: str = ""
    incidence_concordance: str = ""
    #: Group size as the paper reports it, kept as text because papers report it as
    #: text ("8-10 per group", "n = 12 (6 per sex)"). A model that answers with the
    #: bare integer 15 is giving the same fact, so it is coerced rather than
    #: rejected: a whole assessment failing on the type of one optional field is a
    #: worse outcome than a stringified number.
    n_subjects: str | None = None
    # upstream KE measurement
    up_effect: bool = False
    up_dose: str | None = None
    up_dose_span: PassageSpan | None = None
    up_time: str | None = None
    up_time_span: PassageSpan | None = None
    up_incidence: str | None = None
    up_incidence_span: PassageSpan | None = None
    # downstream KE measurement
    dn_effect: bool = False
    dn_dose: str | None = None
    dn_dose_span: PassageSpan | None = None
    dn_time: str | None = None
    dn_time_span: PassageSpan | None = None
    dn_incidence: str | None = None
    dn_incidence_span: PassageSpan | None = None
    pmcid: str
    # Scope of this record relative to the KER's AUTHORED applicability domain
    # (AOP-Wiki taxonomic/sex/life-stage terms): "in-domain" | "out-of-domain" |
    # "undetermined". Out-of-domain records inform the mechanism-wide picture but
    # cannot establish or refute concordance within the authored domain.
    domain_scope: str | None = None
    domain_basis: str | None = None  # short deterministic reason for the tag


class UserValidation(BaseModel):
    """Per-user accept/reject decision. Private per (evaluation_version, user).

    ``PENDING`` is a third action, not an absence of one: it records that a
    reviewer WITHDREW an earlier accept or reject. Written as its own row rather
    than by deleting the old one, so the audit trail still shows the decision
    was made and then taken back \u2014 which is a different history from never
    having looked at the statement.
    """
    id: str
    evaluation_id: str
    user_session: str
    statement_id: str
    action: Literal[StatementStatus.ACCEPTED, StatementStatus.REJECTED,
                    StatementStatus.PENDING]
    rationale: str | None = None
    reason_code: str | None = None   # required for a rejection (vote_tally.REJECT_REASONS)
    timestamp: datetime


class EvidenceAppraisal(BaseModel):
    """
    A characterisation of ONE axis's evidence base, from its own model call.

    The Handbook's unit is a call plus its rationale — Annex 1 gives each
    consideration a defining question, three descriptors and a "Rationale:" line,
    and footnote 4 requires separate rationales per key event relationship. There
    is no second scale in it, so this object deliberately carries none: it does
    not grade the evidence, it describes it, in the vocabulary Annex 1 uses.

    What it does carry is the distinction Annex 1 footnote 3 draws, between DIRECT
    evidence — "specifically designed experiments to consider the relevant
    element" — and indirect evidence inferred from studies designed for something
    else. That is a statement about the kind of evidence, not its amount, and it
    is what a reviewer needs in order to read a rating.

    Produced by a call separate from the rating call, so it is a reading of the
    evidence rather than a defence of the rating. It never carries a rating and is
    never used to set one.
    """
    # direct | indirect | mixed | none — per Annex 1 footnote 3.
    evidence_character: str = ""
    # What the base consists of and what it can and cannot support: the material
    # the Handbook expects the rationale to be built from.
    reasoning: str = ""
    what_would_strengthen_it: str = ""
    counts_caveat: str = ""               # when the counts over- or understate the base
    counts: dict = Field(default_factory=dict)   # the facts the appraisal was given
    model: str | None = None              # the model that produced it


class ConsiderationResult(BaseModel):
    """
    Result for one tailored-BH consideration.
    rating is a QUALITATIVE judgment (High/Moderate/Low/Not Specified) — no number.
    evidence_confidence is an orthogonal qualitative axis (Collier 2003 separates
    strength of linkage from data quality): the same rating from one weak study vs.
    many concordant studies differs in confidence.
    Uncertainties are explicit; hiding them is a defect (Phillips & Goodman 2004).
    """
    rating: ConfidenceLevel
    evidence_confidence: EvidenceConfidence
    narrative: str
    uncertainties: str
    #: Why this axis is Not Specified, when it is. None means the axis was rated.
    #: Three different situations used to be indistinguishable in a stored record,
    #: all of them rendering as "Not Specified":
    #:   "no_evidence"      - no admissible statement reached the call. A finding.
    #:   "model_abstained"  - the call ran and the model explicitly answered Not
    #:                        Specified. A finding, and the honest outcome when
    #:                        the rubric's upper cells are unreachable from the
    #:                        evidence.
    #:   "call_failed"      - the call did not complete. NOT a finding: nothing was
    #:                        assessed, and a reader must not read it as one.
    #:   "unparseable"      - the call ran and its reply carried no rating this
    #:                        code could read. An INSTRUMENT FAILURE, not a finding,
    #:                        and never a level.
    #:
    #: NL-61: until this was corrected, "model_abstained" was defined here as
    #: "returned no parseable rating" — the same words as "unparseable". The two
    #: are opposites: one is the model answering, the other is the model's answer
    #: being unreadable. Conflating them in the enumeration that DEFINES the
    #: vocabulary is how an instrument failure came to be stored as a finding.
    abstention_kind: str | None = None
    #: The model's own rating when a human override has replaced ``rating``; None
    #: when no override applies. ``rating`` is what the roll-up consumes and so is
    #: the human's level under an override, while this is what the model said, kept
    #: so the override is genuinely "preserved alongside and never overwritten".
    #: Whether the override is shown to the model is a separate, undecided matter
    #: and is not changed by this field.
    model_rating: ConfidenceLevel | None = None
    #: The narrative as addressed claims, each naming the statements it rests on:
    #: ``{text, statement_ids, not_characterised}``. The same shape as
    #: ``narrative_slots``, extended with ids, so a marker in the interface can
    #: mean "this sentence rests on these statements" rather than "this paper is
    #: cited somewhere near here". A claim with nothing behind it is MARKED, not
    #: given an invented id: an unsupported claim is a finding, and the rubric
    #: reviewer's traceability question looks for exactly that.
    #: Empty on records written before the contract existed, which is what the
    #: citation-level fallback in the anchor resolver is for.
    narrative_claims: list[dict] = Field(default_factory=list)
    #: Citations in this narrative that name no paper with a grounding statement
    #: in the evidence the call was shown. Recorded, never silently removed: the
    #: assessment's source base is the set of full texts this run retrieved, and
    #: a citation outside it — a reference lifted from inside a quoted passage,
    #: a methodology paper, something recalled — is a traceability failure a
    #: reader has to be able to see. Empty is the normal case.
    ungrounded_citations: list[str] = Field(default_factory=list)
    supporting_statement_ids: list[str] = Field(default_factory=list)
    counter_statement_ids: list[str] = Field(default_factory=list)
    # Distinct Open Access sources behind the supporting statements. This is the
    # COUNT the evidence_confidence band is derived from; it tests neither
    # independence nor consistency nor risk of bias.
    n_distinct_sources: int | None = None
    # Effort, not just yield: how many retrieval queries this run issued against
    # this consideration looking for DISCONFIRMING evidence. None = the run did not
    # record it (no declared intent), which is not the same as zero.
    counter_queries_issued: int | None = None
    queries_issued: int | None = None        # all retrieval queries attributed to the axis
    n_admissible: int | None = None          # statements rated over (pending + accepted)
    n_accepted: int | None = None            # of those, human-validated
    # Why an axis carries no evidence, when it carries none. Absence of evidence
    # is not evidence of absence, and the two are distinguished here.
    empty_reason: str | None = None
    # Advisory appraisal of the evidence base from its own model call. Reported
    # beside the count and the rating; it sets neither.
    evidence_appraisal: EvidenceAppraisal | None = None


class TopicResult(BaseModel):
    """
    Output of one Handbook-aligned KER-page topic (design §4). Everything lands in
    the report. ``rating`` is present only for rated/synthesis topics; it is a
    QUALITATIVE judgment (High/Moderate/Low/Not Specified) — never a number.
    ``uncertainties`` is mandatory for every rated/prose/applicability topic.

    ``table_rows`` carries applicability + modulating-factor tables (with a
    references column). ``extra`` carries topic-specific structured payload
    (e.g. response_response/time_scale/feedback_loops for quantitative
    understanding, by_species for empirical support, most_restrictive for DOA).
    """
    topic_key: str
    kind: str                              # TopicKind value
    #: Local quality control on THIS field (NA-23): who drafted it, the hash of
    #: the draft that was signed off, and who signed it off in Ponder. ``None``
    #: on a record written before the field existed, which renders the same way
    #: an unsigned field does: "AI-drafted, not expert reviewed".
    ponder_status: PonderStatus | None = None
    rating: ConfidenceLevel | None = None  # rated/synthesis topics only
    narrative: str = ""                     # reasoned prose, inline (cite, year)
    table_rows: list[dict] = Field(default_factory=list)  # applicability/modulating tables
    #: The narrative as addressed slots rather than one block of prose. Each slot
    #: is {slot, text, citations, not_characterised}: a strand with no evidence is
    #: FLAGGED rather than written around, which is what lets a reader see that a
    #: section is short because the literature is silent and not because the
    #: section was thin. ``narrative`` remains the rendered join, so every existing
    #: reader and every stored record keeps working.
    narrative_slots: list[dict] = Field(default_factory=list)
    #: The narrative as addressed claims, each naming the statements it rests on:
    #: ``{text, statement_ids, not_characterised}``. The same shape as
    #: ``narrative_slots``, extended with ids, so a marker in the interface can
    #: mean "this sentence rests on these statements" rather than "this paper is
    #: cited somewhere near here". A claim with nothing behind it is MARKED, not
    #: given an invented id: an unsupported claim is a finding, and the rubric
    #: reviewer's traceability question looks for exactly that.
    #: Empty on records written before the contract existed, which is what the
    #: citation-level fallback in the anchor resolver is for.
    narrative_claims: list[dict] = Field(default_factory=list)
    #: Citations in this narrative that name no paper with a grounding statement
    #: in the evidence the call was shown. Recorded, never silently removed: the
    #: assessment's source base is the set of full texts this run retrieved, and
    #: a citation outside it — a reference lifted from inside a quoted passage,
    #: a methodology paper, something recalled — is a traceability failure a
    #: reader has to be able to see. Empty is the normal case.
    ungrounded_citations: list[str] = Field(default_factory=list)
    methods: str = ""                       # query used, window, sources screened
    uncertainties: str = ""                 # per-topic, optional: empty when none was identified
    #: Three states, so "not drafted" is never read as "no uncertainty":
    #: ``not_drafted`` (no model call completed), ``none_identified`` (the topic
    #: was drafted and found none; ``uncertainty_counts`` says what was read) and
    #: ``text``. ``not_applicable`` marks a topic the plan gives no statement.
    #: "" is a record written before the field existed; readers derive from the text.
    uncertainty_state: str = ""
    uncertainty_counts: dict[str, int] = Field(default_factory=dict)
    # MEASURABILITY constraints, kept separate from biological uncertainty: assay,
    # antibody, reagent or method availability that limits what CAN be observed for
    # this KER (e.g. no antibody discriminating LH from FSH outside salmonids). A
    # biological uncertainty says the science is unsettled; a measurability
    # constraint says the observation cannot currently be made.
    measurability_constraints: str = ""
    supporting_statement_ids: list[str] = Field(default_factory=list)
    counter_statement_ids: list[str] = Field(default_factory=list)
    no_evidence: bool = False               # drives the "no evidence found" note
    extra: dict = Field(default_factory=dict)  # topic-specific structured payload


class KeEndContent(BaseModel):
    """What the KER run read about ONE key event, read-through (PC-3, PC-5).

    Not a rating and never overridable: ``measurability_call`` is the Handbook
    §2I evidence call on whether the event can be MEASURED in the groups listed,
    drafted by a model and labelled as such wherever it is shown.
    """
    side: str                                   # "upstream" | "downstream"
    #: High | Moderate | Low, or None when nothing was retrieved or the call failed.
    measurability_call: str | None = None
    narrative: str = ""
    uncertainties: str = ""
    no_evidence: bool = True
    #: Per-group rows: {dimension: taxon|life_stage|sex, term, evidence, references, note}.
    groups: list[dict] = Field(default_factory=list)
    #: Verbatim-checked measurement items: {assay, endpoint, test_system, pmcid, quote}.
    measurements: list[dict] = Field(default_factory=list)
    #: Items the model proposed whose quote was not found in the retrieved text.
    measurements_dropped: int = 0
    methods: str = ""


class RollupAxis(BaseModel):
    """One line of the roll-up's rating strip."""
    label: str
    rating: str
    qualifier: str | None = None


class RollupParts(BaseModel):
    """
    The roll-up block as separate fields rather than one text blob, so the UI and
    the report can lay it out (rating strip, integration note, advisory
    cross-check) instead of printing preformatted text. ``rollup_rationale``
    keeps the flat rendering for plain-text exports and for rows written before
    this field existed.
    """
    method_note: str = ""
    axes: list[RollupAxis] = Field(default_factory=list)
    indicator: RollupAxis | None = None
    integration_note: str = ""
    cross_check: list[str] = Field(default_factory=list)
    override_notes: list[str] = Field(default_factory=list)


class TailoredBHAssessment(BaseModel):
    """
    The three rated KER axes (Handbook §3G-i, §3G-ii, §3I), rated qualitatively.
    overall_ker_woe is a BP-anchored qualitative judgment with a narrative
    rationale — there is NO weighting formula. NOT MCDA, NOT min().

    Essentiality has been removed from KER scope (Handbook §4B places it at the
    AOP level). ``essentiality`` is retained as an optional, deprecated field only
    so evaluations stored before the redesign still load. Quantitative
    understanding is the third KER axis (design §5.10), explicitly a non-Handbook
    convenience roll-up.
    """
    biological_plausibility: ConsiderationResult
    empirical_support: ConsiderationResult
    quantitative_understanding: ConsiderationResult | None = None
    essentiality: ConsiderationResult | None = None  # deprecated; legacy rows only
    overall_ker_woe: ConfidenceLevel
    rollup_rationale: str
    rollup_parts: RollupParts | None = None


class RatingOverride(BaseModel):
    """
    A sticky human override of an LLM-derived rating.
    Survives re-assessment until explicitly released (released=True).
    """
    consideration_key: str  # tbh_biological_plausibility | tbh_essentiality |
                            # tbh_empirical_support | overall
    rating: ConfidenceLevel
    rationale: str
    overridden_by: str      # user_session
    timestamp: datetime
    released: bool = False
    # Optional supporting references for the expert decision. An override is an
    # expert judgement against the evidence the run assembled, and the reason it
    # outranks that evidence is usually a literature the run did not retrieve —
    # which is rarely one paper. Each entry is {kind, value, apa7}, where kind is
    # doi | pmid | pmcid and apa7 is filled where Europe PMC could resolve it.
    references: list[dict] = Field(default_factory=list)
    # Kept so stored overrides and older clients keep working; the first entry
    # of `references` is mirrored here on write.
    doi: str | None = None
    pmid: str | None = None
    apa7: str | None = None  # APA-7 citation (built from doi/pmid when possible)


class RetrievalSpec(BaseModel):
    """ONE issued search arm, recorded as it was issued.

    A run searches more than once — the mechanism query, the same query
    date-relaxed for biological plausibility (Handbook §3G-i), and one pass per
    applicability axis — so the record carries one spec per arm rather than one
    per run. Each names the query string Europe PMC actually received, the
    filters inside it and the ceilings that bounded what came back; the stored
    ``date_window_years`` alone could not identify a search, because the clause
    it produced depended on the day it ran.

    ``spec_sha256`` hashes the IDENTITY fields only. ``retrieved_at`` and
    ``epmc_total_hit_count`` are excluded deliberately: the first is when the
    arm ran and the second is what the source held at that moment, so including
    either would make two runs of an identical search hash differently and the
    hash would stop answering the question it exists for.
    """
    #: Which arm this is. Doubles as the manifest's ``source`` tag, so a paper
    #: can be traced back to the search that produced it:
    #: ``epmc-search`` | ``epmc-bp-relaxed`` | ``epmc-axis:<topic_key>``.
    source: str = "epmc-search"
    issued_query: str = ""               # verbatim, as sent
    oa_filter: str = ""                  # the open-access clause inside it
    date_filter_absolute: str | None = None   # e.g. FIRST_PDATE:[2011 TO 2026]
    article_types: list[str] | None = None
    mesh_expand: bool = False
    mesh_terms_resolved: list[str] = Field(default_factory=list)
    page_size: int | None = None
    max_results: int | None = None
    retrieved_at: datetime | None = None      # NOT hashed
    epmc_total_hit_count: int | None = None   # NOT hashed
    spec_sha256: str | None = None

    #: The fields ``spec_sha256`` is computed over, in hash order.
    IDENTITY_FIELDS: ClassVar[tuple[str, ...]] = (
        "source", "issued_query", "oa_filter", "date_filter_absolute",
        "article_types", "mesh_expand", "mesh_terms_resolved",
        "page_size", "max_results",
    )

    def identity(self) -> dict:
        """The identity fields, canonicalised for hashing."""
        out: dict = {}
        for name in self.IDENTITY_FIELDS:
            value = getattr(self, name)
            # Article types are a SET of filters, not an ordered choice: two runs
            # that asked for the same types in a different UI order issued the
            # same search and must hash alike.
            if name in ("article_types", "mesh_terms_resolved") and value:
                value = sorted(str(v) for v in value)
            out[name] = value
        return out

    def compute_sha256(self) -> str:
        """sha256 over the identity fields, stable across runs and processes."""
        import hashlib
        import json as _json
        blob = _json.dumps(self.identity(), sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def stamp_sha256(self) -> RetrievalSpec:
        """Fill ``spec_sha256`` and return self (so it can be built inline)."""
        self.spec_sha256 = self.compute_sha256()
        return self


class RunFingerprint(BaseModel):
    """
    What produced this evaluation. Captured once at run start so a result can be
    read — and re-run — knowing the provider, the per-stage models, the effective
    caps and the code version behind it. Nothing here is inferred after the fact.
    """
    llm_provider: str = ""
    models: dict[str, str] = Field(default_factory=dict)        # stage role → model id
    caps: dict[str, int] = Field(default_factory=dict)          # effective cap values
    feature_flags: dict[str, bool] = Field(default_factory=dict)
    preset: str | None = None            # named cap bundle when the caps match one exactly
    code_version: str | None = None      # installed package version
    git_commit: str | None = None        # short commit of the working tree, when available
    git_dirty: bool | None = None        # uncommitted changes present at run time
    aopwiki_snapshot: str | None = None  # snapshot release the KER was read from
    recorded_at: datetime | None = None
    # ── what was actually in effect, pinned rather than described ──────────
    #
    # The three fields below exist because the fields above proved insufficient to
    # identify a run. Across the 20-run reproducibility study every record carried
    # the same caps, models and commit, yet the runs differed in their prompts
    # (edited in the working tree), in their corpus (retrieval is ranked, not
    # fixed) and in their flags (feature_flags came back empty on all 20 because
    # the capture read flags with get_setting instead of get_flag). A fingerprint
    # that cannot distinguish two runs cannot support a before/after comparison.
    prompt_hashes: dict[str, str] = Field(default_factory=dict)   # prompt_id → "v<n>:sha256[:12]"
    prompt_bundle_sha: str | None = None  # one hash over every rendered prompt
    #: The quote window every statement renderer applies. Three different windows
    #: were in use, so the same statement reached three calls truncated three ways;
    #: recording the one value is what makes a stored run's prompts reconstructible.
    quote_window_chars: int | None = None
    #: The agent profile each stage ran under: model, reasoning effort, token
    #: budget, tool access. Before this, a stored run recorded a model id per role
    #: and nothing else, so it could not say what the extraction calls had been
    #: configured to do — and reasoning effort was one process-wide variable for
    #: three stages whose work could not be more different.
    agent_profiles: dict[str, dict] = Field(default_factory=dict)
    corpus_hash: str | None = None        # sha256[:12] over the ordered PMCIDs actually indexed
    # Decoding parameters as they were actually sent. temperature_applied is
    # recorded as an explicit False rather than omitted: the pipeline documented
    # temperature-0 determinism for months while sending no temperature at all,
    # and a reader of a stored run deserves to see which it was.
    decoding: dict[str, object] = Field(default_factory=dict)
    retrieval_embedding_model: str | None = None   # passage-store embedding model
    #: Sentence segmenter that cut every span this run stored, e.g. "pysbd 0.3.4".
    #: Pinned here because a segmenter change re-cuts every span offset in the
    #: database, which no other recorded field would reveal.
    span_segmenter: str | None = None
    extraction_workers: int | None = None          # width of the per-paper extraction pool
    resolved_query: str | None = None              # the Europe PMC query string as executed
    resolved_date_range: str | None = None         # the date clause as executed, not the window size
    git_diff_sha256: str | None = None   # hash of the uncommitted diff, when the tree is dirty
    git_dirty_paths: list[str] = Field(default_factory=list)   # which files were uncommitted


class PubMedCoverage(BaseModel):
    """
    Counts-only coverage audit: how many records the same question reaches in
    PubMed, against how many have Open Access full text Ponder can ground in.

    PubMed is NOT an evidence source here. No PubMed record text is retrieved or
    stored, nothing enters the passage store, and no PubMed record can become a
    grounded statement — a record without full text has no passage to cut a
    verbatim span from. The audit exists so the assessed set can be reported as a
    fraction of the literature rather than as if it were all of it.
    """
    query: str = ""
    identified: int | None = None              # PubMed hits for the translated query
    oa_full_text_available: int | None = None  # Europe PMC OA hits for the same question
    assessed: int | None = None                # full texts actually read in this run
    checked_at: datetime | None = None
    error: str | None = None                   # why the audit is absent, when it is


class PaperSystem(BaseModel):
    """One biological system a paper used: species, sex, life stage, test system.

    These are facts stated once in Methods and never repeated, so a prompt aimed at
    rating axes never collected them. Measured across the 20-run study, sex was
    null on up to 38 of 57 study records and life stage on up to 42 — not because
    the papers were silent, but because nothing had asked.
    """
    # Built from model output, where a number may arrive where text is
    # expected ("15" and 15 are the same group size). Coerced rather than
    # rejected: a live run died on exactly this, and losing a whole
    # assessment to the type of one optional descriptive field is the worse
    # outcome. Values that must be grounded are unaffected — those are
    # verified against the source text, which is a separate check.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    pmcid: str
    species: str = ""
    sex: str | None = None
    life_stage: str | None = None
    test_system: str = ""
    span: PassageSpan | None = None


class QuantitativeFinding(BaseModel):
    """What a paper establishes about predicting the downstream state.

    ``kind`` is one of response_response / threshold / time_scale — the
    characteristics the Annex 2 descriptors are stated in terms of.
    """
    # Built from model output, where a number may arrive where text is
    # expected ("15" and 15 are the same group size). Coerced rather than
    # rejected: a live run died on exactly this, and losing a whole
    # assessment to the type of one optional descriptive field is the worse
    # outcome. Values that must be grounded are unaffected — those are
    # verified against the source text, which is a separate check.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    pmcid: str
    kind: str = ""
    statement: str = ""
    value: str | None = None
    span: PassageSpan | None = None


class ModulatorFinding(BaseModel):
    """A condition that changes the magnitude or timing of the downstream response,
    or a feedback loop acting on the relationship. ``kind`` is modulator|feedback."""
    # Built from model output, where a number may arrive where text is
    # expected ("15" and 15 are the same group size). Coerced rather than
    # rejected: a live run died on exactly this, and losing a whole
    # assessment to the type of one optional descriptive field is the worse
    # outcome. Values that must be grounded are unaffected — those are
    # verified against the source text, which is a separate check.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    pmcid: str
    kind: str = ""
    factor: str = ""
    direction: str = ""
    effect: str = ""
    span: PassageSpan | None = None


class PaperLimitation(BaseModel):
    """What the AUTHORS say limits their study for inferring this relationship —
    their words, not the assessment's judgement of them."""
    # Built from model output, where a number may arrive where text is
    # expected ("15" and 15 are the same group size). Coerced rather than
    # rejected: a live run died on exactly this, and losing a whole
    # assessment to the type of one optional descriptive field is the worse
    # outcome. Values that must be grounded are unaffected — those are
    # verified against the source text, which is a separate check.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    pmcid: str
    limitation: str = ""
    span: PassageSpan | None = None


class SectionCoverage(BaseModel):
    """Which parts of a paper were read, and which could not be used.

    This is what separates "the paper says nothing about incidence" from "the
    incidence table was never indexed" — two statements the record could not
    previously tell apart, while the empirical rating depended on the difference.
    """
    # Built from model output, where a number may arrive where text is
    # expected ("15" and 15 are the same group size). Coerced rather than
    # rejected: a live run died on exactly this, and losing a whole
    # assessment to the type of one optional descriptive field is the worse
    # outcome. Values that must be grounded are unaffected — those are
    # verified against the source text, which is a separate check.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    pmcid: str
    sections_read: list[str] = Field(default_factory=list)
    sections_unusable: list[dict] = Field(default_factory=list)
    carries_no_evidence: bool = False
    #: Set only by the second read (Handbook C.3), which is asked to choose between
    #: "this paper carries nothing" and "the first read missed something". A paper
    #: that merely yielded nothing is NOT confirmed empty; the distinction is the
    #: whole point of that pass, and conflating them is what made silent papers
    #: indistinguishable from unread ones.
    nothing_found_confirmed: bool = False
    nothing_found_reason: str = ""


class ReviewFinding(BaseModel):
    """One thing a reviewer found. Names what it examined and what it concerns."""
    # Built from model output, where a number may arrive where text is
    # expected ("15" and 15 are the same group size). Coerced rather than
    # rejected: a live run died on exactly this, and losing a whole
    # assessment to the type of one optional descriptive field is the worse
    # outcome. Values that must be grounded are unaffected — those are
    # verified against the source text, which is a separate check.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    question: str = ""          # traceability | rating_fit | descriptor_fidelity | scope
    subject: str = ""           # the axis, topic or statement id examined
    finding: str = ""
    quote: str = ""             # the text the finding concerns
    severity: str = "advisory"  # blocking | advisory


class ReviewResult(BaseModel):
    """One review run, stored beside the assessment and never merged into it.

    Kept as its own object deliberately. A review folded into the assessment prose
    would give the record a second verdict with no provenance — a reader could not
    tell which sentences were assessed and which were reviewed, nor under which
    model. Each run is stored separately, so two reviews of one evaluation are two
    objects rather than one overwritten.
    """
    id: str
    evaluation_id: str
    scope: str = "all"               # axis | topic | all
    findings: list[ReviewFinding] = Field(default_factory=list)
    no_findings: bool = False
    model: str = ""
    profile: str = "reviewer"
    prompt_hashes: dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    #: What the review did NOT do, asserted rather than implied: a review never
    #: changes a rating, a narrative or a statement, and the API test checks the
    #: record is byte-identical afterwards.
    mutated_assessment: bool = False


class GroundingFunnel(BaseModel):
    """Every exit between a proposed statement and one a rating actually read.

    The old single ``grounding_acceptance_rate`` could not express this, and the
    way it was counted made it actively misleading: ``log_final_decision`` was
    reached only on a span check, so a statement dropped because its axis bucket
    was full, or because an identical span already existed, left no trace at all.
    The rate therefore read 100% on runs where 1,971 of 4,620 proposed statements
    (42.7%) never reached any prompt.

    Each field below is a count of a DIFFERENT thing, and the distinctions are the
    point: a span that failed to verify is a quality signal about the model, a
    duplicate is a redundancy signal about the corpus, and a statement that did not
    fit the prompt budget is a configuration signal about the cap. Summing them
    into one "rejected" number is how the instrument came to misreport itself.
    """
    #: add_grounded_statement calls: everything the model proposed.
    proposed: int = 0
    #: Span could not be verified — the paragraph was not in the index.
    rejected_paragraph_not_found: int = 0
    #: Span could not be verified — the quote was not a verbatim substring.
    rejected_quote_not_found: int = 0
    #: Near-miss quotes rescued by the fuzzy re-anchoring tier. These are ACCEPTED,
    #: counted separately because a run that re-anchors heavily is grounding on the
    #: model's approximations rather than on its reading.
    reanchored: int = 0
    #: An identical canonical span was already in the pool. Not a failure: the same
    #: evidence found twice. Invisible before canonicalisation, because two trims of
    #: one sentence produced two different spans.
    duplicate_skipped: int = 0
    #: Verified, stored, and real evidence — the admitted set.
    admitted: int = 0
    #: Of the admitted, how many were put in front of a rating call.
    selected_for_rating: int = 0
    #: Admitted but over the per-axis prompt budget. Kept and shown, not rated.
    admitted_not_selected: int = 0
    #: Numeric fields on a dossier study record that named a span the indexed text
    #: did not support, and were therefore left null rather than recorded. A dose or
    #: incidence dropped here is the difference between "the paper reports no dose"
    #: and "the dose did not verify" — the empirical rating reads the first as
    #: absence of evidence, so the count has to be visible.
    study_fields_dropped: int = 0
    #: Statements the scope reviewer flagged as not about this relationship, and
    #: how many of those were actually withheld from the rating. The two differ
    #: while the flag ships inert, and the difference is the point: a reader can
    #: see what WOULD be excluded before it is.
    scope_flagged: int = 0
    scope_excluded: int = 0

    @property
    def span_verification_rate(self) -> float | None:
        """Of the spans actually checked, the share that verified. This is what
        ``grounding_acceptance_rate`` now means."""
        checked = (self.admitted + self.rejected_paragraph_not_found
                   + self.rejected_quote_not_found)
        return (self.admitted / checked) if checked else None

    def sentence(self) -> str:
        """The funnel as one line, with every exit named."""
        parts = [f"{self.proposed} proposed"]
        if self.rejected_quote_not_found:
            parts.append(f"{self.rejected_quote_not_found} span not verbatim")
        if self.rejected_paragraph_not_found:
            parts.append(f"{self.rejected_paragraph_not_found} paragraph not indexed")
        if self.duplicate_skipped:
            parts.append(f"{self.duplicate_skipped} duplicate span(s)")
        parts.append(f"{self.admitted} admitted")
        if self.reanchored:
            parts.append(f"of which {self.reanchored} re-anchored from a near-miss quote")
        parts.append(f"{self.selected_for_rating} read by a rating call")
        if self.admitted_not_selected:
            parts.append(
                f"{self.admitted_not_selected} admitted but over the per-axis prompt "
                f"budget (kept and shown, not rated)")
        return "Grounding funnel: " + "; ".join(parts) + "."


class CallFailure(BaseModel):
    """One LLM or retrieval call that did not produce what it was asked for.

    The 20-run study lost 0-19 papers per run to HTTP 429s that a bare
    ``except Exception`` turned into "this paper proposed nothing" — a statement
    about the literature, recorded in place of a statement about the run. Every
    such event is now an entry here, so a reader can tell an absent finding from
    an unasked question.
    """
    stage: str                       # "extraction" | "study_records" | "rating" | "topic" | "fulltext"
    target: str = ""                 # pmcid, axis or topic key the call was about
    kind: str = "error"              # see FAILURE_KINDS
    exception_class: str = ""
    message: str = ""
    attempts: int = 0                # how many times it was tried before giving up
    at: datetime | None = None


#: The vocabulary of ``CallFailure.kind``. Kept small and closed: a kind that means
#: "something went wrong" would be no better than the bare exception it replaced.
FAILURE_KINDS: tuple[str, ...] = (
    "rate_limited",        # upstream 429 — the run asked too fast, not a property of the paper
    "upstream_error",      # 5xx / overloaded / transport
    "unparseable",         # a reply arrived but could not be read as the contract requires
    "truncated",           # the reply hit max_tokens before the contract was satisfied
    "no_fulltext",         # Europe PMC holds no open-access body (HTTP 404)
    "unrenderable",        # Europe PMC holds the record but will not serve a body (HTTP 500)
    "not_requested",       # the walk stopped before reaching it; never attempted
    "not_open_licence",    # licence not on the full-text allow list; never downloaded
    "licence_unknown",     # licence could not be read, so treated as not open; never downloaded
    "store_error",         # Ponder's own DuckDB store refused or failed (CS-03)
    "error",               # anything else, with exception_class recorded
)


class UnreadPaper(BaseModel):
    """A paper this run indexed or queued but produced no statements from.

    Carried with enough bibliographic detail to be judged by hand, because a count
    of unread papers cannot be judged at all. Shown in the UI and in every exported
    report, per the product decision that a partial run may export a report.
    """
    pmcid: str
    title: str = ""
    journal: str = ""
    year: str = ""
    kind: str = "error"              # one of FAILURE_KINDS
    detail: str = ""                 # the exception or status behind it
    attempts: int = 0
    url: str = ""                    # Europe PMC article link, for a hand check


class RunCompleteness(BaseModel):
    """How much of what this run queued it actually read.

    ``partial`` is a product state, not a diagnostic: a partial run renders in the
    UI and may export a report, but never a submission proposal. The threshold is
    configurable and defended in the methods section, not hard-coded in a helper.
    """
    queued: int = 0                  # papers put on the fetch queue
    indexed: int = 0                 # papers whose body was retrieved and chunked
    contributed: int = 0             # papers that produced at least one accepted statement
    unread: int = 0                  # inside the cap, but never read
    #: The full-text cap this run was configured with. The number of papers a run
    #: was ASKED to read; `queued` is how many candidates the search produced.
    #: Without it the two are conflated and a run that read exactly its cap looks
    #: like a run that abandoned two thirds of its corpus.
    full_text_cap: int | None = None
    #: Queued, never requested, because the cap was already met. Not a failure
    #: and not a gap: it is where the operator drew the line.
    beyond_cap: int = 0
    #: Requested and could not be retrieved — upstream error, rate limit, no
    #: Open Access body. These ARE gaps: the run wanted them and did not get them.
    retrieval_failed: int = 0
    threshold_fraction: float = 0.05
    partial: bool = False
    #: Set when an operator declares the run complete without reading the
    #: outstanding papers. Recorded rather than applied silently so a run that read
    #: 57 of 60 and was declared complete stays distinguishable from one that read 60.
    accepted_as_complete_by: str | None = None
    accepted_as_complete_at: datetime | None = None
    accepted_as_complete_note: str = ""

    @property
    def target(self) -> int:
        """How many papers this run was configured to read."""
        if self.full_text_cap is None:
            return self.queued
        return min(self.queued, self.full_text_cap)

    @property
    def fraction_unread(self) -> float:
        """Unread as a share of what the run was ASKED to read, not of what the
        search happened to return. A cap of 60 over 151 candidates is a complete
        run at 60, not a 60% failure."""
        return (self.unread / self.target) if self.target else 0.0


class EvaluationRecord(BaseModel):
    """
    Top-level evaluation artifact.
    Generated evaluations are shared; user validations layer on top separately.
    tailored_bh is the last LLM-derived verdict over the admissible statements.
    Ratings are re-derived on demand (see verdict_engine.derive_ratings); when the
    admissible evidence set changes, ratings_stale flags the verdict as out of date.
    """
    id: str
    ker_id: str
    version: int
    aop_wiki_snapshot_version: str
    #: Where the structure under this evaluation came from, with the release,
    #: checksum, retrieval time and the platform version that read it (NA-20).
    #: ``None`` on a record stored before provenance was captured.
    source_ref: SourceRef | None = None
    #: The Ponder-preferred version of this assessment: the one Ponder shows and
    #: exports by default when several versions exist. It is a local preference
    #: inside this installation. It is not an authoritative, endorsed or
    #: canonical version of anything, and it says nothing about AOP-Wiki.
    is_canonical: bool = False
    ker_structure: KERStructure
    upstream_ke: KeyEventStructure
    downstream_ke: KeyEventStructure
    statements: list[GroundedStatement] = Field(default_factory=list)
    tailored_bh: TailoredBHAssessment | None = None
    # Handbook-aligned topic modules (design §1). Empty/absent ⇒ evaluate all
    # topics (tolerant default for rows that predate this field).
    topics_selected: list[str] = Field(default_factory=list)
    # Per-topic results (design §4), keyed by topic_key. Absent on legacy rows.
    topic_results: dict[str, TopicResult] = Field(default_factory=dict)
    #: Per-key-event content read by the KER run, keyed "upstream" / "downstream".
    #: Kept apart from ``topic_results`` so nothing that walks topics sees it.
    ke_content: dict[str, KeEndContent] = Field(default_factory=dict)
    #: What limits the assessment as an instrument rather than the biology: search
    #: coverage, unavailable full text, verification, abstentions, failed calls,
    #: vote agreement, and the limits of the sources. Collected by the engine, never
    #: by a model. Keys: search, retrieval, verification, abstentions, failed_calls,
    #: vote, limits; each a list of plain sentences.
    process_block: dict[str, list[str]] = Field(default_factory=dict)
    # Per-species study records for empirical concordance (design §3). Absent on legacy rows.
    study_records: list[StudyEvidenceRecord] = Field(default_factory=list)
    # Per-topic Europe PMC queries actually issued (design §2). Absent on legacy rows.
    topic_queries: dict[str, str] = Field(default_factory=dict)
    rating_overrides: list[RatingOverride] = Field(default_factory=list)
    #: Reviewer-added evidence collection, kept as plain rows so the strategy
    #: narrative can be derived on every read. ``added_references`` are
    #: {type, value, added_by, added_at}; ``complementary_searches`` are the
    #: searches a reviewer ran in addition to Ponder's; ``reviewer_references``
    #: are the outcome of reading both at the last reassessment (citation, PMCID
    #: and whether open full text or only metadata was available).
    added_references: list[dict] = Field(default_factory=list)
    complementary_searches: list[dict] = Field(default_factory=list)
    reviewer_references: list[dict] = Field(default_factory=list)
    ratings_stale: bool = False
    #: What the last reassessment read from the team's annotations: counts and
    #: ids of notes, term annotations and overrides, never their text. ``None``
    #: when the evaluation has not been reassessed since annotations existed.
    annotations_considered: dict | None = None
    #: The rendered annotation block for the prompt of the CURRENT run only
    #: (user text); excluded from storage and from every payload.
    annotation_context: str = Field(default="", exclude=True)
    # Provenance of the run (models, caps, preset, code version). Absent on legacy rows.
    run_fingerprint: RunFingerprint | None = None
    # Every retrieval query issued during the assessment, with the declared intent
    # and the consideration it served. Absent on legacy rows.
    retrieval_log: list[dict] = Field(default_factory=list)
    #: One RetrievalSpec per issued search arm (main, BP-relaxed, each axis
    #: pass) — the resolved query, filters and ceilings that produced this
    #: corpus. Absent on legacy rows.
    retrieval_specs: list[RetrievalSpec] = Field(default_factory=list)
    # Everything the run had to do differently from its configuration: a cap that
    # bound, a stage that fell back, a source that failed. Reported, never hidden.
    degradations: list[str] = Field(default_factory=list)
    # Counts-only PubMed coverage audit (see PubMedCoverage). Absent on legacy rows.
    pubmed_coverage: PubMedCoverage | None = None
    search_terms_used: list[str] = Field(default_factory=list)
    pmcids_retrieved: list[str] = Field(default_factory=list)
    #: pmcid -> sha256 of the JATS body read for it. The JATS cache never expires
    #: (deliberately — it is what made the 20 replicates comparable), so this is
    #: what distinguishes "the same paper" from "the same text of that paper".
    corpus_digest: dict[str, str] = Field(default_factory=dict)
    articles_metadata: list[dict] = Field(default_factory=list)  # APA citation data
    #: Every call that failed, by stage and cause. See CallFailure.
    failures: list[CallFailure] = Field(default_factory=list)
    #: Papers queued or indexed that yielded nothing, with enough detail to check
    #: by hand. Always rendered — a count alone cannot be judged.
    unread_papers: list[UnreadPaper] = Field(default_factory=list)
    #: Papers dropped before they could yield a statement, keyed by PMCID, each
    #: ``{reason, detail}`` with ``reason`` from ``reference_use.REASON_LABELS``.
    #: Feeds the 'References not used' list. Empty on records stored earlier.
    paper_exclusions: dict[str, dict[str, str]] = Field(default_factory=dict)
    completeness: RunCompleteness | None = None
    # PRISMA-style review accounting (populated during the evaluation job).
    prisma_counts: dict[str, int] = Field(default_factory=dict)
    prisma_excluded: dict[str, int] = Field(default_factory=dict)
    prisma_exclusion_reasons: dict[str, str] = Field(default_factory=dict)
    # Proportion of statements that passed span-grounding validation (0-100).
    #: DEPRECATED NAME, kept so stored records still load. It was read as "the
    #: share of proposed statements that became evidence" and printed 100% while
    #: 56% of proposals had been discarded — because the two largest exits from the
    #: funnel, a full per-axis cap and a duplicate span, returned before the
    #: counter was ever incremented. It is now defined narrowly as the SPAN
    #: VERIFICATION rate: of the statements whose span was checked, how many
    #: verified. Everything else the funnel loses is in ``grounding_funnel``.
    grounding_acceptance_rate: float | None = None
    #: Which PRISMA key vocabulary this record's counts are in. Absent on records
    #: written before the canonical set existed; see store.prisma_compat.
    prisma_schema_version: int | None = None
    #: Reviews run against this record. Append-only: re-running a review stores a
    #: second result rather than replacing the first, because "what did the
    #: reviewer say last time" is a question a reader is entitled to ask.
    reviews: list[ReviewResult] = Field(default_factory=list)
    #: Dossier registers, one directed read per paper (plan step 4.1). Each row is
    #: span-verified on the same path as a statement; an unverified row is dropped,
    #: never guessed. Empty registers are a finding — see SectionCoverage.
    paper_systems: list[PaperSystem] = Field(default_factory=list)
    quantitative_findings: list[QuantitativeFinding] = Field(default_factory=list)
    modulator_findings: list[ModulatorFinding] = Field(default_factory=list)
    paper_limitations: list[PaperLimitation] = Field(default_factory=list)
    section_coverage: list[SectionCoverage] = Field(default_factory=list)
    #: The whole funnel, counted rather than inferred. See GroundingFunnel.
    grounding_funnel: "GroundingFunnel | None" = None
    # Mechanism reasoning extracted during search-query construction (not the query itself).
    query_mechanism_rationale: str | None = None
    # Per-request evaluation settings stored for display / audit.
    filter_experimental_only: bool = False
    date_window_years: int | None = 15
    article_types: list[str] | None = None  # e.g., ["Journal Article", "Review"] or None for all types
    # Progress log: every progress_cb message appended during the evaluation run.
    progress_log: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_recomputed_at: datetime = Field(default_factory=datetime.utcnow)
    #: Seconds from the start of the run to the moment it was stored. Set only
    #: by a run that completed, so averages never include cancelled or failed ones.
    duration_seconds: float | None = None
