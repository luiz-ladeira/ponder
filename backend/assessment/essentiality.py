"""
Essentiality of the key events — the one AOP-level evidence pass (Handbook §4B).

Handbook §4B assesses essentiality for the ENTIRE AOP, and Annex 1 footnote 5
says why: "while the extent of the supporting data on the essentiality of each of
the KEs is addressed separately …, delineation of the degree of confidence is
based on consideration of evidence for all of the KEs within the AOP and
therefore, only one rationale is required". So this module collects evidence per
key event — what was manipulated, what happened downstream, with a verbatim span
behind each claim — and then makes ONE confidence call over all of it.

The per-KE record (:class:`backend.models.aop.KeEssentialityEvidence`) carries no
rating of any kind. The single call, its single rationale and its required
uncertainties narrative live on :class:`backend.models.aop.AopEssentiality`.

Rubric provenance
-----------------
``ESSENTIALITY_DESCRIPTORS`` and ``ESSENTIALITY_ANNEX1_ROW`` below are reproduced
VERBATIM, in the same discipline the KER prompt library states in
``backend.assessment.prompts``: character-for-character within each cell, with
only the Handbook's own bullet markers normalised. See
``ESSENTIALITY_RUBRIC_PROVENANCE`` for the sources each cell was checked against
and for the one elision that was made.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from backend.models.aop import AopEssentiality, AopEvaluationRecord, KeEssentialityEvidence
from backend.models.xsd_types import ConfidenceLevel

log = logging.getLogger(__name__)


# ── the Handbook text, verbatim ───────────────────────────────────────────────

#: §4B's framing sentence, verbatim.
ESSENTIALITY_SECTION_INTRO = (
    "An important aspect of assessing an AOP is evaluating the essentiality of its "
    "KEs. This normally entails assessment of the impact of manipulating a given KE "
    "(e.g., experimentally blocking or exacerbating the event) on the downstream "
    "sequence of KEs defined for the AOP."
)

#: §4B's statement that the confidence call is made once, for the whole AOP.
ESSENTIALITY_SCOPE_STATEMENT = (
    "Based on the assembled evidence on essentiality for the KEs, confidence in the "
    "supporting data on essentiality is considered for the entire AOP, including "
    "KERs and KEs."
)

#: The lead-in to the three descriptors, verbatim.
ESSENTIALITY_DESCRIPTOR_LEAD = (
    "Confidence in the supporting data for essentiality of KEs within the AOP is "
    "considered:"
)

#: §4B's three descriptor bullets, VERBATIM. Only the Handbook's own bullet
#: markers and bold markup are normalised; no wording is changed.
ESSENTIALITY_DESCRIPTORS: dict[str, str] = {
    "High": (
        "High if there is direct evidence from specifically designed experimental "
        "studies illustrating prevention or corresponding impact on downstream KEs "
        "and/or the AO if upstream KEs are blocked or modified [e.g., via stop "
        "exposure/reversibility studies, antagonism, knock out models, etc.];"
    ),
    "Moderate": (
        "Moderate if there is indirect evidence that modification of one or more "
        "upstream KEs is associated with a corresponding (increase or decrease) in "
        "the magnitude or frequency of downstream KEs […];"
    ),
    "Low": (
        "Low if there is no or contradictory experimental evidence that blocking or "
        "modulating/attenuating any of the KEs influences the KEs downstream or AO "
        "(Annex 1)."
    ),
}

#: Annex 1, item 2 — "Support for Essentiality of KEs". The table cells, verbatim.
#: Note the SINGLE AOP-level rationale cell: that is the structural fact behind
#: this whole module.
ESSENTIALITY_ANNEX1_ROW: dict[str, str] = {
    "defining_question": (
        "What is the impact on downstream KEs and/or the AO if an upstream KE is "
        "modified or prevented?"
    ),
    "High": (
        "Direct evidence from specifically designed experimental studies "
        "illustrating prevention or impact on downstream KEs and/or the AO if "
        "upstream KEs are blocked or modified"
    ),
    "Moderate": (
        "Indirect evidence that modification of one or more upstream KEs is "
        "associated with a corresponding (increase or decrease) in the magnitude or "
        "frequency of downstream KEs"
    ),
    "Low": (
        "No or contradictory experimental evidence of the essentiality of any of "
        "the KEs."
    ),
    "aop_row": "Rationale for Essentiality of KEs in the AOP is xxx:",
}

#: Annex 1 footnote 5 — the sentence that makes the single rationale a rule and
#: not a style choice.
ESSENTIALITY_ANNEX1_FOOTNOTE_5 = (
    "while the extent of the supporting data on the essentiality of each of the KEs "
    "is addressed separately …, delineation of the degree of confidence is based on "
    "consideration of evidence for all of the KEs within the AOP and therefore, only "
    "one rationale is required"
)

#: The attribution that must appear wherever the rubric is shown. Not "Annex 1"
#: alone: the three quoted bullets are §4B's own text, and Annex 1 is the table
#: they cross-reference.
ESSENTIALITY_RUBRIC_ATTRIBUTION = "§4B, cross-referencing Annex 1"

#: How each cell above was verified, and what was elided. Printed in the methods
#: section of the AOP report so a reader never has to take "verbatim" on trust.
ESSENTIALITY_RUBRIC_PROVENANCE = (
    "OECD AOP Developers' Handbook, Section 4 (Overall Assessment of the AOP), "
    "sub-section 4B 'Assess the Essentiality of All KEs', cross-referencing the "
    "Annex 1 item-2 table 'Support for Essentiality of KEs'. The descriptor "
    "bullets and the Annex 1 cells were checked on 2026-12-01 against the "
    "published Handbook text as served by AOP-Wiki (Developers' Handbook 2.5 and "
    "2.7, aopwiki.org/handbooks/3 and /5) and against OECD ENV/JM/MONO(2016)12, "
    "which carry the same wording. ONE ELISION: Handbook 2.7 appends a worked "
    "example in square brackets to the Moderate bullet; the example text could "
    "not be read in full from the sources checked and is marked '[…]' rather than "
    "reconstructed. Everything else is character-for-character."
)


def essentiality_rubric_block() -> str:
    """The rubric as it is embedded in a prompt and printed in a report."""
    bullets = "\n".join(f"  - {ESSENTIALITY_DESCRIPTORS[k]}"
                        for k in ("High", "Moderate", "Low"))
    return (
        f"OECD AOP Developers' Handbook {ESSENTIALITY_RUBRIC_ATTRIBUTION} — "
        "reproduced verbatim:\n\n"
        f"{ESSENTIALITY_SECTION_INTRO}\n\n"
        f"{ESSENTIALITY_SCOPE_STATEMENT}\n\n"
        f"{ESSENTIALITY_DESCRIPTOR_LEAD}\n{bullets}\n\n"
        "Annex 1, item 2 — Support for Essentiality of KEs:\n"
        f"  Defining question: {ESSENTIALITY_ANNEX1_ROW['defining_question']}\n"
        f"  High: {ESSENTIALITY_ANNEX1_ROW['High']}\n"
        f"  Moderate: {ESSENTIALITY_ANNEX1_ROW['Moderate']}\n"
        f"  Low: {ESSENTIALITY_ANNEX1_ROW['Low']}\n"
        f"  AOP row (ONE cell for the whole pathway): "
        f"{ESSENTIALITY_ANNEX1_ROW['aop_row']}\n"
        f"  Footnote 5: {ESSENTIALITY_ANNEX1_FOOTNOTE_5}\n"
    )


# ── the evidence pass ─────────────────────────────────────────────────────────

#: The manipulation vocabulary the Handbook names, as a Europe PMC clause. This
#: is the KE-manipulation focus the essentiality pass adds to the mechanism query.
ESSENTIALITY_QUERY_CLAUSE = (
    '("knock-out" OR "knockout" OR "knock-down" OR "knockdown" OR "stop exposure" '
    'OR "stop-exposure" OR reversibility OR recovery OR antagonism OR antagonist '
    'OR agonism OR agonist OR inhibitor OR "loss of function" OR "gain of function" '
    'OR silencing OR "RNA interference" OR siRNA OR CRISPR OR "null mutant" OR '
    'rescue OR blockade OR prevention)'
)

#: Study types the pass recognises, in the Handbook's own vocabulary.
MANIPULATION_STUDY_TYPES: tuple[str, ...] = (
    "stop-exposure / reversibility",
    "antagonism",
    "agonism",
    "knock-out model",
    "knock-down / silencing",
    "pharmacological inhibition",
    "rescue experiment",
    "other manipulation",
)


def build_essentiality_query(ke_title: str, ao_title: str = "") -> str:
    """The Europe PMC query for one key event's essentiality evidence."""
    stem = f'"{ke_title.strip()}"' if ke_title.strip() else ""
    tail = f' AND "{ao_title.strip()}"' if ao_title.strip() else ""
    parts = [p for p in (stem, ESSENTIALITY_QUERY_CLAUSE) if p]
    return " AND ".join(parts) + tail


@dataclass(frozen=True)
class EssentialityCall:
    """The single AOP-wide call: one level, one rationale, one uncertainties text."""
    confidence: ConfidenceLevel
    rationale: str
    uncertainties: str
    abstention_kind: str | None = None


#: A collector takes the AOP record and returns the per-KE evidence rows. It is
#: injected so the pass can run against the live retrieval-and-grounding engine
#: in the application and against a scripted stub in the tests, with no branch
#: inside the pass itself.
EvidenceCollector = Callable[[AopEvaluationRecord], list[KeEssentialityEvidence]]

#: A rater takes the rubric block and the collected evidence and returns the one
#: call. Injected for the same reason.
Rater = Callable[[str, list[KeEssentialityEvidence]], EssentialityCall]


def assess_essentiality(
    record: AopEvaluationRecord,
    *,
    collector: EvidenceCollector,
    rater: Rater,
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> AopEssentiality:
    """Collect per-KE manipulation evidence, then make ONE call over all of it.

    Never produces a per-KE rating, and never rates a key event that was not
    looked for: a KE the pass found nothing for is recorded with
    ``has_no_data=True``, which §4B asks for explicitly.
    """
    def _log(msg: str) -> None:
        log.info(msg)
        if progress_cb:
            progress_cb(msg)

    _log("Essentiality: collecting key-event manipulation evidence "
         f"for {len(record.key_events)} key event(s)…")
    # The collector is the retrieving stage. Handed the check where it accepts
    # one, so a cancelled derivation stops between key events rather than
    # retrieving for all of them and then noticing (AOP lane, round 2).
    if cancel_check is not None and hasattr(collector, "cancel_check"):
        collector.cancel_check = cancel_check
    rows = list(collector(record))
    statements = list(getattr(collector, "statements", []) or [])

    # Every key event is represented, including the ones with nothing behind
    # them: a KE missing from the table is indistinguishable from a KE that was
    # never looked for, and §4B asks for the ones with no data by name.
    seen = {r.ke_id for r in rows}
    for ke in record.key_events:
        if ke.id not in seen:
            rows.append(KeEssentialityEvidence(
                ke_id=ke.id, ke_title=ke.title, has_no_data=True))
    order = {ke.id: i for i, ke in enumerate(record.key_events)}
    rows.sort(key=lambda r: order.get(r.ke_id, len(order)))

    with_data = [r for r in rows if not r.has_no_data]
    if not with_data:
        _log("Essentiality: no manipulation evidence was found for any key event.")
        return AopEssentiality(
            confidence=ConfidenceLevel.NOT_SPECIFIED,
            rationale=(
                "No essentiality evidence was retrieved for any key event in this "
                "AOP, so no confidence in the supporting data can be stated. This "
                "is the absence of retrieved evidence, not evidence that the key "
                "events are not essential."),
            uncertainties=_uncertainties_floor(rows),
            evidence=rows,
            statements=statements,
            abstention_kind="no_evidence",
        )

    _log(f"Essentiality: one confidence call over {len(with_data)} key event(s) "
         f"with evidence, under the Handbook {ESSENTIALITY_RUBRIC_ATTRIBUTION} rubric…")
    call = rater(essentiality_rubric_block(), rows)
    uncertainties = (call.uncertainties or "").strip() or _uncertainties_floor(rows)
    return AopEssentiality(
        confidence=call.confidence,
        rationale=call.rationale,
        uncertainties=uncertainties,
        evidence=rows,
        statements=statements,
        abstention_kind=call.abstention_kind,
    )


def _uncertainties_floor(rows: list[KeEssentialityEvidence]) -> str:
    """The essentiality-uncertainties narrative §4B requires, stated from the data.

    Used when the rater returns none. It names the three things §4B asks about:
    studies where blockage did not impact later KEs, discordance to be judged on
    study-design adequacy and detection sensitivity, and KEs with no data at all.
    """
    no_data = [r.ke_title or r.ke_id for r in rows if r.has_no_data]
    discordant = [r.ke_title or r.ke_id for r in rows if r.discordant]
    n_with = len(rows) - len(no_data)
    parts: list[str] = []
    if discordant:
        parts.append(
            "Manipulation of the following key events did not produce the expected "
            f"impact on downstream events in at least one study: {', '.join(discordant)}. "
            "Whether that is a finding about the pathway or about the study depends on "
            "the adequacy of the experimental design and on the sensitivity of the "
            "methods used to detect the downstream change, which this assessment has "
            "not independently appraised.")
    elif n_with:
        parts.append(
            "None found: no retrieved study reported that blocking or modulating a "
            f"key event failed to affect the downstream events ({n_with} of "
            f"{len(rows)} key events have a manipulation study).")
    if no_data:
        parts.append(
            f"No essentiality evidence was retrieved for {len(no_data)} of "
            f"{len(rows)} key events: {', '.join(no_data)}. These key events are "
            "unassessed for essentiality, which is different from being assessed "
            "and found non-essential.")
    return " ".join(parts)


# ── the live pass: retrieval, grounding, and the one call ─────────────────────
#
# Reuses the KER engine's own machinery — the same Europe PMC search, the same
# JATS chunker, the same passage store and the same verbatim-span verification —
# with the KE-manipulation query focus above. Nothing here is a second grounding
# implementation: a claim whose quote is not a verbatim substring of the indexed
# paragraph is discarded exactly as it is on the KER path.


class LiveEssentialityCollector:
    """Collects per-key-event manipulation evidence from the open literature.

    Callable, so it satisfies :data:`EvidenceCollector`. The grounded statements
    it builds are exposed on ``.statements`` and are carried into the record.
    """

    def __init__(self, *, store=None, client=None, model: str | None = None,
                 max_articles: int = 12, max_full_text: int = 6,
                 article_types: list[str] | None = None,
                 progress_cb: Callable[[str], None] | None = None,
                 cancel_check: Callable[[], bool] | None = None,
                 cache=None) -> None:
        #: The same Europe PMC publication-type options as the KER search; None = all types.
        self.article_types = article_types
        self.cancel_check = cancel_check
        self.cache = cache      # the session's full-text workspace, or None
        self.store = store
        self.client = client
        self.model = model
        self.max_articles = max_articles
        self.max_full_text = max_full_text
        self.progress_cb = progress_cb
        self.statements: list = []
        #: pmcid -> (licence, licence url) of the papers this run fetched.
        self._licences: dict = {}
        self.queries: dict[str, str] = {}

    def _log(self, msg: str) -> None:
        log.info(msg)
        if self.progress_cb:
            self.progress_cb(msg)

    def __call__(self, record) -> list[KeEssentialityEvidence]:
        from backend.assessment import aop_prompts as P
        from backend.assessment.topic_engine import _llm_json
        from backend.retrieval import EpmcClient, JatsChunker, search_articles
        from backend.retrieval.passage_store import PassageStore

        ao_title = next((ke.title for ke in record.key_events
                         if ke.role.value == "AO"), "")
        rows: list[KeEssentialityEvidence] = []
        for ke in record.key_events:
            # Cooperative, between key events: the search in flight finishes and
            # no further one is started.
            if self.cancel_check is not None and self.cancel_check():
                from backend.agent.cancellation import JobCancelled
                self._log("⛔ Essentiality retrieval stopped at the user's request.")
                raise JobCancelled()
            query = build_essentiality_query(ke.title, ao_title)
            self.queries[ke.id] = query
            self._log(f"  essentiality: searching for manipulation studies of "
                      f"{ke.title!r}…")
            try:
                articles, _terms, _hits = search_articles(
                    query, store=self.store, max_results=self.max_articles,
                    article_types=self.article_types)
            except Exception as exc:   # noqa: BLE001 — one KE must not end the pass
                log.warning("essentiality search failed for KE %s: %s", ke.id, exc)
                rows.append(KeEssentialityEvidence(
                    ke_id=ke.id, ke_title=ke.title, has_no_data=True))
                continue

            epmc, chunker, paragraphs = EpmcClient(cache=self.cache), JatsChunker(), []
            epmc.register_licences(articles)   # the client refuses any paper not on the allow list
            self._licences.update({a.pmcid: (a.licence, a.licence_url) for a in articles})
            for art in articles[: self.max_full_text]:
                if not art.pmcid:
                    continue
                try:
                    xml_text = epmc.fetch_fulltext_xml(art.pmcid)
                except Exception as exc:   # noqa: BLE001
                    log.debug("essentiality: %s unavailable (%s)", art.pmcid, exc.__class__.__name__)
                    continue
                if xml_text:
                    paragraphs.extend(chunker.chunk(art.pmcid, xml_text))
            from backend.retrieval.licence import restrict_pairs
            restrict_pairs(self._licences, epmc.text_licences)   # QL-4
            if not paragraphs:
                rows.append(KeEssentialityEvidence(
                    ke_id=ke.id, ke_title=ke.title, has_no_data=True))
                continue

            ps = PassageStore(paragraphs)
            passages = ps.retrieve(query, top_k=12)
            prompt = P.build_aop_essentiality_extraction_prompt(
                ke_title=ke.title,
                passages=_render_passages(passages))
            out = _llm_json(self.client, prompt) or {}
            found = 0
            for raw in (out.get("rows") or []):
                row = self._verify(record, ke, raw, paragraphs)
                if row is not None:
                    rows.append(row)
                    found += 1
            if not found:
                rows.append(KeEssentialityEvidence(
                    ke_id=ke.id, ke_title=ke.title, has_no_data=True))
            self._log(f"  essentiality: {found} verified manipulation study row(s) "
                      f"for {ke.title!r}.")
        return rows

    def _verify(self, record, ke, raw: dict, paragraphs: list):
        """Admit one row only if its quote verifies verbatim against the index."""
        import uuid as _uuid

        from backend.assessment.source_stamp import stamp_statement
        from backend.assessment.span_canonical import canonicalise_quote
        from backend.models.evaluation import GroundedStatement, PassageSpan, Stance

        if not isinstance(raw, dict):
            return None
        pmcid = str(raw.get("pmcid") or "")
        try:
            para_idx = int(raw.get("paragraph_index"))
        except (TypeError, ValueError):
            return None
        quote = str(raw.get("verbatim_quote") or "")
        para = next((p for p in paragraphs
                     if p.pmcid == pmcid and p.paragraph_index == para_idx), None)
        if para is None or not quote:
            return None
        start = para.text.find(quote)
        if start < 0:
            # The same rule as the KER path: no verbatim span, no claim.
            return None
        c0, c1, canonical = canonicalise_quote(para.text, start, start + len(quote))
        stmt = GroundedStatement(
            id=str(_uuid.uuid4()),
            evaluation_id=record.id,
            consideration_key="key_event_essentiality",
            claim=(f"{raw.get('what_was_manipulated', '')} → "
                   f"{raw.get('observed_impact', '')}").strip(" →"),
            span=PassageSpan(
                pmcid=pmcid, section_xpath=getattr(para, "section_xpath", ""),
                paragraph_index=para_idx, char_start=c0, char_end=c1,
                verbatim_quote=canonical, model_quote=quote),
            study_type=str(raw.get("study_type") or ""),
            # A structured stance, written by rule (no model judgement): a
            # discordant record does not follow the dose or incidence the
            # relationship predicts.
            stance=Stance.CONTRADICTS if raw.get("discordant") else Stance.SUPPORTS,
            counter_reason="dose_or_incidence" if raw.get("discordant") else None,
            stance_by="rule",
            stance_basis=" ".join(str(raw.get("observed_impact") or "").split()[:12]),
        )
        licence, licence_url = self._licences.get(pmcid, (None, None))
        stamp_statement(stmt, licence=licence, licence_url=licence_url,
                        paragraph_text=para.text)
        self.statements.append(stmt)
        return KeEssentialityEvidence(
            ke_id=ke.id,
            ke_title=ke.title,
            study_type=str(raw.get("study_type") or ""),
            what_was_manipulated=str(raw.get("what_was_manipulated") or ""),
            observed_impact=str(raw.get("observed_impact") or ""),
            statement_ids=[stmt.id],
            discordant=bool(raw.get("discordant")),
        )


class StoredEssentialityCollector:
    """What derive uses: the evidence already stored on the record, no retrieval.

    Derive reads the KER results only. The per-key-event evidence is written by
    the separate, user-triggered extraction (:class:`KerEvidenceExtractor`); this
    collector hands back whatever that left on the record, so the one confidence
    call is made over it and a record with none says so (``no_evidence``).
    """

    def __init__(self, essentiality: AopEssentiality) -> None:
        self.rows = [r.model_copy(deep=True) for r in essentiality.evidence]
        self.statements = list(essentiality.statements)

    def __call__(self, record) -> list[KeEssentialityEvidence]:
        return list(self.rows)


class KerEvidenceExtractor(LiveEssentialityCollector):
    """User-triggered: essentiality statements from the papers the KER
    assessments read.

    No Europe PMC search. The papers are the ones the child evaluations' own
    statements cite; each is read from the session cache and fetched again by
    PMCID only when it is not cached (``EpmcClient`` does that itself, and still
    refuses any paper whose licence is not on the full-text allow list). The one
    model call per key event is the existing extraction prompt, and a row is
    kept only when its quote verifies verbatim, exactly as on the live path.
    """

    def __init__(self, *, children: dict, max_papers: int = 20, **kwargs) -> None:
        super().__init__(**kwargs)
        self.children = children
        self.max_papers = max_papers

    def _papers(self) -> dict[str, tuple]:
        """pmcid -> (licence, licence url), most-cited papers first."""
        from collections import Counter

        from backend.export.source_licence import as_licence

        counts: Counter = Counter()
        licences: dict[str, tuple] = {}
        for child in self.children.values():
            for s in child.statements:
                pmcid = getattr(getattr(s, "span", None), "pmcid", "") or ""
                if pmcid:
                    counts[pmcid] += 1
                    licences.setdefault(
                        pmcid, (as_licence(s.source_licence), s.source_licence_url))
        return {p: licences[p] for p, _n in counts.most_common(self.max_papers)}

    def __call__(self, record) -> list[KeEssentialityEvidence]:
        from types import SimpleNamespace

        from backend.assessment import aop_prompts as P
        from backend.assessment.topic_engine import _llm_json
        from backend.retrieval import EpmcClient, JatsChunker
        from backend.retrieval.licence import restrict_pairs
        from backend.retrieval.passage_store import PassageStore

        papers = self._papers()
        self._licences.update(papers)
        epmc, chunker, paragraphs = EpmcClient(cache=self.cache), JatsChunker(), []
        epmc.register_licences([SimpleNamespace(pmcid=p, licence=lic)
                                for p, (lic, _url) in papers.items()])
        for pmcid in papers:
            if self.cancel_check is not None and self.cancel_check():
                from backend.agent.cancellation import JobCancelled
                raise JobCancelled()
            try:
                xml_text = epmc.fetch_fulltext_xml(pmcid)
            except Exception as exc:   # noqa: BLE001 — one paper must not end the pass
                self._log(f"  essentiality: {pmcid} could not be read "
                          f"({exc.__class__.__name__}); skipped.")
                continue
            if xml_text:
                paragraphs.extend(chunker.chunk(pmcid, xml_text))
        restrict_pairs(self._licences, epmc.text_licences)   # QL-4
        self._log(f"Essentiality: reading {len(paragraphs)} paragraph(s) from "
                  f"{len(papers)} paper(s) the KER assessments cite.")

        rows: list[KeEssentialityEvidence] = []
        store = PassageStore(paragraphs) if paragraphs else None
        for ke in record.key_events:
            if self.cancel_check is not None and self.cancel_check():
                from backend.agent.cancellation import JobCancelled
                raise JobCancelled()
            found = 0
            if store is not None:
                query = ke.title
                self.queries[ke.id] = query
                prompt = P.build_aop_essentiality_extraction_prompt(
                    ke_title=ke.title,
                    passages=_render_passages(store.retrieve(query, top_k=12)))
                out = _llm_json(self.client, prompt) or {}
                for raw in (out.get("rows") or []):
                    row = self._verify(record, ke, raw, paragraphs)
                    if row is not None:
                        rows.append(row)
                        found += 1
            if not found:
                rows.append(KeEssentialityEvidence(
                    ke_id=ke.id, ke_title=ke.title, has_no_data=True))
            self._log(f"  essentiality: {found} verified row(s) for {ke.title!r}.")
        return rows


def _render_passages(passages: list) -> str:
    """Retrieved passages, addressed by paragraph so a quote can be verified.

    The paragraph index is part of the address the extraction contract answers
    in, so it is printed: a model that names a paragraph the server can find is
    a model whose quote the server can check.
    """
    if not passages:
        return "(no full-text passages were retrieved for this key event)"
    lines = []
    for p in passages:
        para = getattr(p, "paragraph", None)
        text = (getattr(para, "text", None) or getattr(p, "quote", "") or "").strip()
        if not text:
            continue
        pmcid = getattr(para, "pmcid", "") or getattr(p, "pmcid", "")
        idx = getattr(para, "paragraph_index", "")
        section = getattr(para, "section_title", "") or getattr(para, "section_xpath", "")
        head = f"- [{pmcid} \u00a7{idx}" + (f" | {section}" if section else "") + "]"
        lines.append(f'{head} "{text}"')
    return "\n".join(lines)


def make_llm_rater(client=None) -> Rater:
    """The single §4B call, against the live model client."""
    def _rate(rubric_block: str, rows: list[KeEssentialityEvidence]) -> EssentialityCall:
        from backend.assessment.aop_prompts import build_aop_essentiality_rating_prompt
        from backend.assessment.topic_engine import _llm_json

        table = "\n".join(
            (f"- {r.ke_title or r.ke_id}: NO ESSENTIALITY EVIDENCE RETRIEVED."
             if r.has_no_data else
             f"- {r.ke_title or r.ke_id}: {r.study_type}; manipulated: "
             f"{r.what_was_manipulated}; observed: {r.observed_impact}"
             + (" [the manipulation did NOT affect the downstream events]"
                if r.discordant else "")
             + (f" (statement ids: {', '.join(r.statement_ids)})"
                if r.statement_ids else ""))
            for r in rows)
        out = _llm_json(client, build_aop_essentiality_rating_prompt(table)) or {}
        raw = str(out.get("confidence") or "").strip()
        try:
            confidence = ConfidenceLevel(raw)
        except ValueError:
            confidence = ConfidenceLevel.NOT_SPECIFIED
        return EssentialityCall(
            confidence=confidence,
            rationale=str(out.get("rationale") or "").strip(),
            uncertainties=str(out.get("uncertainties") or "").strip(),
            abstention_kind=(None if confidence is not ConfidenceLevel.NOT_SPECIFIED
                             else ("model_abstained" if out else "call_failed")),
        )
    return _rate
