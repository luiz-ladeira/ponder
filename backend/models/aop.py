"""
AOP-level records — the layer that puts assessed KERs together into one pathway.

Nothing here re-rates a relationship. A KER inside an AOP is assessed by the
unmodified KER engine and stored as an ordinary ``EvaluationRecord``; this module
holds the pathway's own structure (its key events, their biological levels, the
ordered relationships and their adjacency) and the AOP-level assessment derived
from those child records.

Two Handbook facts are encoded as model structure rather than as convention,
because convention is what the earlier expansion plan got wrong:

* **Essentiality carries exactly one confidence call for the whole AOP.**
  Handbook §4B: "confidence in the supporting data on essentiality is considered
  for the entire AOP, including KERs and KEs"; Annex 1 footnote 5 adds that
  "while the extent of the supporting data on the essentiality of each of the KEs
  is addressed separately …, delineation of the degree of confidence is based on
  consideration of evidence for all of the KEs within the AOP and therefore, only
  one rationale is required". So :class:`KeEssentialityEvidence` — the per-KE
  record of what was manipulated and what happened — carries **no rating field of
  any kind**, and :class:`AopEssentiality` carries exactly one
  :class:`ConfidenceLevel`, one rationale and one uncertainties narrative.
  ``tests/unit/test_aop_layer.py`` asserts that structurally, over the model.

* **There is no rolled-up AOP-level High/Moderate/Low.** §4's stated purpose is
  "not to reproduce or reiterate" the component assessments, and the Handbook
  integrates them through a holistic narrative instead. The AOP topic registry
  (:mod:`backend.assessment.aop_topics`) therefore has exactly one rated topic,
  essentiality, and ``aop_weight_of_evidence`` is an unrated synthesis.

``TopicResult``, ``ConsiderationResult``, ``KeyEventStructure`` and
``RatingOverride`` are reused verbatim from :mod:`backend.models.evaluation` and
:mod:`backend.models.xsd_types`, so an AOP result renders through the same
helpers as a KER result.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, Field, computed_field

from backend.sources.source_ref import SourceRef

from .evaluation import GroundedStatement, RatingOverride, TopicResult
from .xsd_types import BiologicalOrganizationLevel, ConfidenceLevel, KeyEventStructure


class KeyEventRole(str, Enum):
    """Where a key event sits in the pathway, as AOP-Wiki declares it."""
    MIE = "MIE"
    KE = "KE"
    AO = "AO"


class LevelOrigin(str, Enum):
    """Where a key event's biological-organisation level came from.

    The distinction is load-bearing and is carried into every report and export:
    a level READ from AOP-Wiki is a lookup, a level INFERRED by a model is this
    tool's guess, and a level a user PLACED is their judgement. Rendering any of
    the three as if it were another would misattribute the claim.
    """
    AOPWIKI = "aopwiki"
    INFERRED = "inferred"
    USER = "user"


class LinkStatus(str, Enum):
    """How far this relationship's assessment got, inside this AOP.

    ``CANCELLED`` is its own member and not a flavour of ``FAILED`` or a return
    to ``PENDING``: a user who stopped a run needs to see that the run stopped
    because they stopped it. ``PENDING`` would make a cancelled relationship look
    as if it had never been started, and ``FAILED`` would attribute the stop to
    the tool. Neither is assessed, so neither counts toward ``n_done``.
    """
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AuthoredOrigin(str, Enum):
    """Who put this element in the AOP.

    ``AOPWIKI`` means the element was read from the AOP-Wiki record and carries
    its identifier; ``USER`` means a user authored it here. The distinction
    decides what the element can do downstream — a user-authored relationship is
    assessed through the custom-KER pipeline, is not an AOP-Wiki entity, and is ineligible for the benchmark,
    because no AOP-Wiki reference rating can exist for something AOP-Wiki does
    not hold.
    """
    AOPWIKI = "aopwiki"
    USER = "user"


class Adjacency(str, Enum):
    """XSD ``aop/key-event-relationships/relationship/adjacency`` — mandatory,
    with no default. There is deliberately no third member: a relationship whose
    adjacency the source does not state raises
    :class:`backend.sources.aopwiki.snapshot.AdjacencyMissing` rather than being
    defaulted to ``adjacent``, which would assert a topology the data does not
    support."""
    ADJACENT = "adjacent"
    NON_ADJACENT = "non-adjacent"


class AopStressor(BaseModel):
    """A prototypical stressor the AOP declares. Structure only."""
    id: str = ""
    name: str = ""
    description: str = ""


class KeMatchCandidate(BaseModel):
    """One AOP-Wiki key event offered as a match for a manually entered event."""
    ke_id: str
    title: str = ""
    score: float = 0.0
    reason: str = ""


class KeMatchOffer(BaseModel):
    """A reconciliation that was offered and refused (roadmap P-03 part 2).

    The rule P-03 states is that replacement is never silent and never
    automatic: the backend offers ranked AOP-Wiki candidates, accepting swaps in
    the AOP-Wiki ``KeyEventStructure``, and DECLINING keeps the user's event —
    but declining has to be recorded, or a reader of the finished AOP cannot
    tell a key event the wiki has no equivalent for from one whose equivalent
    was offered and waved away. The candidates, who declined them and when are
    therefore kept on the event itself and travel into the report and the
    export.
    """
    candidates: list[KeMatchCandidate] = Field(default_factory=list)
    declined_by: str = ""
    declined_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    note: str = ""

    def summary(self) -> str:
        if not self.candidates:
            return (f"No AOP-Wiki candidate was offered for this key event "
                    f"({self.declined_at.strftime('%Y-%m-%d')}).")
        names = "; ".join(f"KE {c.ke_id} ({c.title})" for c in self.candidates[:5])
        return (f"{len(self.candidates)} AOP-Wiki candidate(s) were offered and "
                f"declined by a reviewer on "
                f"{self.declined_at.strftime('%Y-%m-%d')}: {names}.")


class AopKeyEvent(BaseModel):
    """One key event as it appears IN THIS AOP.

    ``structure`` is the AOP-Wiki :class:`KeyEventStructure`, reused verbatim and
    kept as the single source of the event's title, description and level; the
    fields beside it are the ones that are properties of the event's membership
    of this pathway rather than of the event itself.
    """
    structure: KeyEventStructure
    role: KeyEventRole = KeyEventRole.KE
    order_index: int = 0
    #: Whether this event was read from AOP-Wiki or authored by a user here.
    #: Kept beside ``structure.origin`` (which uses the KER engine's own
    #: ``"aop-wiki"``/``"custom"`` vocabulary) because the AOP contract speaks
    #: ``aopwiki``/``user``; the two are set together and never independently.
    origin: AuthoredOrigin = AuthoredOrigin.AOPWIKI
    #: Why an AOP-Wiki event was not used, for a user-authored event. Required
    #: by the authoring route, which refuses a custom event without one.
    custom_justification: str = ""
    #: Reconciliations offered and declined for this event (P-03 part 2).
    match_offered: list[KeMatchOffer] = Field(default_factory=list)
    #: The authored entity this event IS, when a user wrote it here (NA-06).
    #: ``authored_version`` is the version the AOP was built against, not the
    #: current one: an AOP rests on a version, and the difference between the
    #: two is what the stale flag reports. Both default to empty, so an AOP
    #: payload written before authored entities existed still loads.
    authored_id: str = ""
    authored_version: int = 0
    #: The placeholder id the client used for this event when it was entered
    #: (``user:ke-1-x``). The server mints the real id; a client that keeps
    #: resending its own placeholder is matched back to the same event through
    #: this field, so a re-save neither duplicates the event nor orphans the
    #: assessments of its relationships. Empty for a stored event that predates it.
    client_ref: str = ""
    level_origin: LevelOrigin = LevelOrigin.AOPWIKI
    #: Who placed the level, when ``level_origin`` is ``user``. Carried into the
    #: report and the exports: a placement is attributable or it is not a placement.
    level_placed_by: str | None = None
    level_placed_at: datetime | None = None
    #: Why the model chose this level, when ``level_origin`` is ``inferred``.
    level_inference_basis: str = ""
    #: Free placement inside a lane of the pathway grid (``None`` until the user
    #: moves the card). Layout only: moving a card inside its lane says nothing
    #: about its biological level, so these fields never touch ``level_origin``.
    grid_col: int | None = None
    grid_row: int | None = None

    # ── the flat contract fields, derived from ``structure`` so they cannot drift ──

    @computed_field
    @property
    def id(self) -> str:
        return self.structure.aop_wiki_id or self.structure.id

    @computed_field
    @property
    def title(self) -> str:
        return self.structure.title

    @computed_field
    @property
    def short_name(self) -> str:
        return self.structure.short_name

    @computed_field
    @property
    def level(self) -> str | None:
        lvl = self.structure.biological_organization_level
        return lvl.value if lvl else None

    @computed_field
    @property
    def aopwiki_ke_id(self) -> str | None:
        """The AOP-Wiki numeric id, or ``None`` for a user-authored event.

        ``None`` is the fact everything downstream keys off: no AOP-Wiki id means
        the event cannot be exported as an AOP-Wiki entity, ``aops_referencing``
        has nothing to resolve, and the relationships it ends are outside the
        benchmark.
        """
        return self.structure.aop_wiki_id or None

    @computed_field
    @property
    def organ_term(self) -> str | None:
        return self.structure.organ_term.name if self.structure.organ_term else None

    @computed_field
    @property
    def cell_term(self) -> str | None:
        return self.structure.cell_term.name if self.structure.cell_term else None

    def level_annotation(self) -> str:
        """One sentence naming where this level came from, for reports and exports."""
        lvl = self.level or "not stated"
        if self.level_origin is LevelOrigin.AOPWIKI:
            return f"{lvl} (read from AOP-Wiki)"
        if self.level_origin is LevelOrigin.INFERRED:
            basis = f": {self.level_inference_basis}" if self.level_inference_basis else ""
            return (f"{lvl} (inferred by Ponder from the key event's title and "
                    f"description — not an AOP-Wiki value{basis})")
        when = self.level_placed_at.strftime("%Y-%m-%d") if self.level_placed_at else "date not recorded"
        return f"{lvl} (placed by a reviewer on {when} — not an AOP-Wiki value)"

    def set_level(self, level: BiologicalOrganizationLevel | str | None, *,
                  origin: LevelOrigin, by: str | None = None,
                  basis: str = "") -> None:
        """Set the level and record where it came from. Never silently."""
        if level is not None and not isinstance(level, BiologicalOrganizationLevel):
            level = BiologicalOrganizationLevel(level)
        self.structure.biological_organization_level = level
        self.level_origin = origin
        self.level_inference_basis = basis
        if origin is LevelOrigin.USER:
            self.level_placed_by = by
            self.level_placed_at = datetime.now(UTC)


class AopKerLink(BaseModel):
    """One relationship's membership of this AOP.

    Adjacency lives here, per (aop_id, ker_id), because that is where AOP-Wiki
    puts it: the same relationship is adjacent in one AOP and non-adjacent in
    another, so it is not a property of the KER. ``evaluation_id`` points at an
    ordinary ``evaluations`` row — a KER inside an AOP is a normal standalone
    assessment, present in PonderDB, the statement bank and the KER network graph
    exactly as any other.
    """
    ker_id: str
    #: Whether AOP-Wiki holds this relationship or a user authored it here. An
    #: AOP-Wiki relationship is assessed by ``run_ker_assessment(ker_id)``, which
    #: resolves it from the snapshot; a user-authored one cannot be resolved
    #: there and is assessed through the custom-KER pipeline instead. One AOP may
    #: mix both, so the record says which each relationship is.
    origin: AuthoredOrigin = AuthoredOrigin.AOPWIKI
    #: Why this relationship was authored rather than taken from AOP-Wiki.
    #: Required for a user-authored relationship by the authoring route.
    custom_justification: str = ""
    #: The AOP-Wiki GUID of the relationship, when the source gave one. The XSD
    #: requires a GUID on every exported ``relationship`` element; where it is
    #: unknown the export derives a stable one and says so.
    ker_guid: str = ""
    #: The authored relationship this link IS, when a user wrote it here, and
    #: the version this AOP was built against (NA-06, NA-07). Empty on a
    #: relationship read from AOP-Wiki and on any payload stored before
    #: authored entities existed.
    authored_id: str = ""
    authored_version: int = 0
    #: Where this came from, with release, checksum, retrieval time and the
    #: platform version that read it (NA-20). ``None`` on a legacy record.
    source_ref: SourceRef | None = None
    evaluation_id: str | None = None
    order_index: int = 0
    adjacency: Adjacency
    status: LinkStatus = LinkStatus.PENDING
    upstream_ke_id: str = ""
    downstream_ke_id: str = ""
    title: str = ""
    #: Computed on load from the two endpoints' levels. A KER that skips two or
    #: more lanes of the ladder is a different inferential proposition from one
    #: that steps to the next lane; see :mod:`backend.assessment.bio_levels`.
    crosses_levels: bool = False
    level_span: int = 0
    #: The three KER-page ratings, copied from the child evaluation when it is
    #: done, so the AOP panel renders without loading every child record.
    ratings: dict[str, str] = Field(default_factory=dict)
    #: Why the link failed, when it did. A failed KER is reported, never hidden.
    error: str = ""
    #: Set on a non-adjacent link. Non-adjacency is a topology fact about this
    #: pathway, not a weaker-evidence fact, so the note travels with the link
    #: into every surface that renders it and the ratings are unaffected.
    caveat: str = ""

    def is_assessed(self) -> bool:
        return self.status is LinkStatus.DONE and bool(self.evaluation_id)

    def status_note(self) -> str:
        """One sentence naming this relationship's state, for a reader.

        Written out rather than left to the status token, because the two states
        a user most needs to tell apart — stopped by them, and failed on them —
        are one word apart everywhere else.
        """
        if self.status is LinkStatus.DONE and self.evaluation_id:
            return f"assessed (evaluation {self.evaluation_id})"
        if self.status is LinkStatus.CANCELLED:
            return ("stopped at the user's request before the assessment "
                    "completed; nothing was stored for it")
        if self.status is LinkStatus.FAILED:
            return f"failed: {self.error or 'no reason recorded'}"
        if self.status is LinkStatus.RUNNING:
            return "an assessment is running"
        return "not assessed yet"


class KeEssentialityEvidence(BaseModel):
    """What a manipulation experiment showed about ONE key event.

    Deliberately carries NO rating, no confidence, no level and no score. Handbook
    §4B assesses essentiality for the entire AOP and Annex 1 footnote 5 requires
    exactly one rationale, so a per-KE rating would be a second verdict the
    Handbook does not define. The per-KE record is EVIDENCE; the single call over
    all of it lives on :class:`AopEssentiality`.

    A test asserts this structurally — if you add a rating field here, it fails.
    """
    ke_id: str
    ke_title: str = ""
    study_type: str = ""              # e.g. "knock-out", "stop-exposure/reversibility"
    what_was_manipulated: str = ""
    observed_impact: str = ""         # on downstream KEs and/or the AO
    #: Ids of the grounded statements this row rests on. Empty is only legitimate
    #: together with ``has_no_data``.
    statement_ids: list[str] = Field(default_factory=list)
    #: True when the literature pass found no essentiality evidence for this KE.
    #: A finding in its own right, and §4B asks for it explicitly.
    has_no_data: bool = False
    #: True when blockage or modification did NOT affect the downstream events.
    #: §4B treats such studies as part of the uncertainties, not as missing data.
    discordant: bool = False


class AopEssentiality(BaseModel):
    """The AOP-wide essentiality block (Handbook §4B, cross-referencing Annex 1).

    Exactly one confidence call, exactly one rationale, one required uncertainties
    narrative, and the per-KE evidence beneath them.
    """
    confidence: ConfidenceLevel = ConfidenceLevel.NOT_SPECIFIED
    rationale: str = ""
    #: §4B makes this its own sub-element: studies where blockage did NOT impact
    #: later KEs, discordance judged on study-design adequacy and detection
    #: sensitivity, and KEs with no essentiality data at all.
    uncertainties: str = ""
    evidence: list[KeEssentialityEvidence] = Field(default_factory=list)
    #: The grounded statements behind the evidence rows, each with its verbatim
    #: span. They live in this record's payload rather than in the
    #: statement tables because they belong to the AOP and not to
    #: any one relationship's evaluation; the span invariant is identical.
    statements: list[GroundedStatement] = Field(default_factory=list)
    #: Why the call is Not Specified, when it is: "no_evidence" | "model_abstained"
    #: | "call_failed" — the same vocabulary ``ConsiderationResult`` uses.
    abstention_kind: str | None = None
    #: The Europe PMC queries this pass issued, by key event id.
    queries_issued: dict[str, str] = Field(default_factory=dict)

    def kes_without_data(self) -> list[str]:
        return [e.ke_id for e in self.evidence if e.has_no_data]


class AopEvaluationRecord(BaseModel):
    """An AOP assembled from independently assessed relationships."""
    id: str
    aop_id: str
    #: Whether this assembly was read from AOP-Wiki or built here from scratch.
    #: A from-scratch AOP has ``aop_id`` of the form ``user:<short-uuid>``: it is
    #: not an AOP-Wiki number and must never be printed as one.
    origin: AuthoredOrigin = AuthoredOrigin.AOPWIKI
    #: Who authored a from-scratch AOP, when one did.
    authored_by: str = ""
    #: The AOP's own AOP-Wiki GUID, when the source gave one.
    aop_guid: str = ""
    #: Where this came from, with release, checksum, retrieval time and the
    #: platform version that read it (NA-20). ``None`` on a legacy record.
    source_ref: SourceRef | None = None
    version: int = 1
    snapshot_version: str = ""
    title: str = ""
    short_name: str = ""
    abstract: str = ""
    background: str = ""
    #: The development strategy, free text with a Context and a Strategy part.
    #: Written by the user, or drafted by a model on the user's request (and
    #: then labelled so in ``progress_log``). Never copied from the AOP-Wiki
    #: snapshot.
    development_strategy: str = ""
    #: Who wrote the text above: "" (nothing yet), "user" or "model_draft". A
    #: model draft stays labelled as one until the user saves their own text.
    development_strategy_origin: str = ""
    #: ``{oecd_status, saaop_status, wiki_development_status}`` — AOP-Wiki's own
    #: development-status tags. Displayed as provenance; never read as evidence.
    status: dict[str, str] = Field(default_factory=dict)
    oecd_project: str = ""
    key_events: list[AopKeyEvent] = Field(default_factory=list)
    ker_links: list[AopKerLink] = Field(default_factory=list)
    stressors: list[AopStressor] = Field(default_factory=list)
    #: AOP-level topic results, keyed by topic key. ``TopicResult`` reused verbatim
    #: so the AOP page renders through the same helpers as a KER page.
    aop_topic_results: dict[str, TopicResult] = Field(default_factory=dict)
    essentiality: AopEssentiality = Field(default_factory=AopEssentiality)
    #: Sticky human overrides, same object as the KER layer's.
    rating_overrides: list[RatingOverride] = Field(default_factory=list)
    progress_log: list[str] = Field(default_factory=list)
    #: What the derivation had to do differently from its configuration.
    degradations: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_recomputed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    # ── lookups ───────────────────────────────────────────────────────────────

    def ke(self, ke_id: str) -> AopKeyEvent | None:
        for k in self.key_events:
            if k.id == ke_id or k.structure.id == ke_id:
                return k
        # The placeholder the client entered the event under: the server has
        # since minted its real id, and the client may still be quoting this.
        if ke_id:
            for k in self.key_events:
                if k.client_ref == ke_id:
                    return k
        return None

    def link(self, ker_id: str) -> AopKerLink | None:
        for link in self.ker_links:
            if link.ker_id == str(ker_id):
                return link
        return None

    def assessed_links(self) -> list[AopKerLink]:
        return [link for link in self.ker_links if link.is_assessed()]

    def n_done(self) -> int:
        return len(self.assessed_links())

    def non_adjacent_links(self) -> list[AopKerLink]:
        return [link for link in self.ker_links
                if link.adjacency is Adjacency.NON_ADJACENT]

    def authored_key_events(self) -> list[AopKeyEvent]:
        return [ke for ke in self.key_events if ke.origin is AuthoredOrigin.USER]

    def authored_links(self) -> list[AopKerLink]:
        return [link for link in self.ker_links
                if link.origin is AuthoredOrigin.USER]

    def link_endpoints(self, link: AopKerLink) -> tuple[AopKeyEvent | None,
                                                        AopKeyEvent | None]:
        return self.ke(link.upstream_ke_id), self.ke(link.downstream_ke_id)

    def links_using_ke(self, ke_id: str) -> list[AopKerLink]:
        """Relationships that use this key event at either end.

        The authoring route refuses to delete a key event a relationship still
        uses: silently dropping the event would leave a relationship pointing at
        nothing, and silently dropping the relationships with it would delete
        work the user did not ask to delete.
        """
        return [link for link in self.ker_links
                if ke_id in (link.upstream_ke_id, link.downstream_ke_id)]

    def authored_refs(self) -> list[dict]:
        """Every authored entity this AOP uses, and the version it uses.

        One list for both element kinds, because the questions asked of it —
        "is any of this stale", "which AOPs use this entity" — are asked of
        the AOP and not of one kind of element.
        """
        out: list[dict] = []
        for ke in self.key_events:
            if ke.authored_id:
                out.append({"entity_id": ke.authored_id, "kind": "ke",
                            "element_id": ke.id,
                            "version": int(ke.authored_version or 0),
                            "title": ke.title})
        for link in self.ker_links:
            if link.authored_id:
                out.append({"entity_id": link.authored_id, "kind": "ker",
                            "element_id": link.ker_id,
                            "version": int(link.authored_version or 0),
                            "title": link.title})
        return out

    def stale_authored(self, current_versions: dict[str, int]) -> list[dict]:
        """The authored elements whose entity has moved on since (NA-07).

        ``current_versions`` is ``{entity_id: current version}``, read in one
        query by the caller. Reported rather than auto-upgraded: adopting a
        newer version of a key event silently changes what an assessment was
        made about.
        """
        stale: list[dict] = []
        for ref in self.authored_refs():
            current = int(current_versions.get(ref["entity_id"], 0) or 0)
            if current and current > ref["version"]:
                stale.append({**ref, "current_version": current,
                              "behind_by": current - ref["version"]})
        return stale

    # ── the API contract payload ──────────────────────────────────────────────

    def api_payload(self) -> dict:
        """The record in the shape the AOP API contract specifies.

        The topic results are widened with the registry's label, Handbook section
        and non-Handbook flag so the panel never has to join against the registry
        itself; everything else is the model's own serialisation.
        """
        from backend.assessment.aop_topics import AOP_TOPIC_REGISTRY

        data = self.model_dump(mode="json")
        topics: dict[str, dict] = {}
        for key, tr in self.aop_topic_results.items():
            spec = AOP_TOPIC_REGISTRY.get(key)
            extra = tr.extra or {}
            topics[key] = {
                "key": key,
                "label": spec.label if spec else key,
                "kind": (spec.kind.value.upper() if spec else str(tr.kind).upper()),
                "rated": bool(spec.rated) if spec else tr.rating is not None,
                "handbook_section": spec.handbook_section if spec else "",
                "non_handbook": bool(spec.non_handbook) if spec else False,
                "rating": tr.rating.value if tr.rating else None,
                "narrative": tr.narrative,
                "uncertainties": tr.uncertainties,
                "provenance": extra.get("provenance", ""),
                "statement_ids": list(tr.supporting_statement_ids),
                "source_evaluation_ids": list(extra.get("source_evaluation_ids", [])),
            }
        data["aop_topic_results"] = topics
        data["n_kers"] = len(self.ker_links)
        data["n_done"] = self.n_done()
        # What the front end needs in order to show the consequences of
        # authoring instead of discovering them later: which relationships can
        # be compared against AOP-Wiki, and what this export cannot carry.
        from backend.benchmark.eligibility import benchmark_eligibility_report
        data["benchmark_eligibility"] = benchmark_eligibility_report(self)
        # The same source and status labels every other surface shows, so the
        # interface renders provenance without rebuilding the sentence (NA-21).
        from backend.synthesis.source_labels import label_attrs, label_text

        data["source_label"] = {
            "text": label_text(self, field="This AOP record"),
            "fields": label_attrs(self.source_ref),
        }
        data["key_event_source_labels"] = {
            ke.id: {"text": label_text(ke.structure, field=f"key event {ke.id}"),
                    "fields": label_attrs(getattr(ke.structure, "source_ref", None))}
            for ke in self.key_events
        }
        return data


class AopStructure(BaseModel):
    """What AOP-Wiki holds about one AOP — structure only, never its ratings.

    ``overall_assessment`` carries the authored §4 prose. It is CONTEXT: it is
    shown to the synthesis agent as background in the same way a KER's authored
    description is, and it is never read as evidence and never copied into a
    rating. AOP-Wiki's own confidence values (``weight-of-evidence``,
    ``quantitative-understanding-value``, ``evidence``) are not parsed at all.
    """
    aop_id: str
    guid: str = ""
    title: str = ""
    short_name: str = ""
    abstract: str = ""
    background: str = ""
    status: dict[str, str] = Field(default_factory=dict)
    oecd_project: str = ""
    #: ``(ke_id, role)`` in AOP-Wiki order: MIEs, then KEs, then AOs.
    key_event_ids: list[tuple[str, KeyEventRole]] = Field(default_factory=list)
    #: ``(ker_id, adjacency)`` in the order the AOP lists them.
    relationships: list[tuple[str, Adjacency]] = Field(default_factory=list)
    stressors: list[AopStressor] = Field(default_factory=list)
    #: The authored §4 prose, by XSD child name. Context only.
    overall_assessment: dict[str, str] = Field(default_factory=dict)
    potential_applications: str = ""
    #: Where this came from, with release, checksum, retrieval time and the
    #: platform version that read it (NA-20). ``None`` on a legacy record.
    source_ref: SourceRef | None = None
    snapshot_version: str = ""
    source: str = "snapshot"          # "snapshot" | "native-json"
