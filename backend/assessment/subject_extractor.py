"""
NA-10: ``SubjectExtractor``, the generalisation of ``LiveEssentialityCollector``.

The collector in :mod:`backend.assessment.essentiality` does one job over one
subject: for each key event of an AOP, search Europe PMC, chunk the full texts,
ask the model for rows, and ADMIT a row only when its quote verifies verbatim
against the indexed paragraph. Everything in that sentence except "key event"
and "manipulation studies" is subject-independent.

``SubjectExtractor`` keeps the verification and the admission rule, and takes
the subject-specific parts as four callables:

``query``      build the Europe PMC query for one subject;
``prompt``     render the extraction prompt from the retrieved passages;
``row``        turn one verified raw row plus its statement into a result row;
``claim``      the sentence that goes into the grounded statement's claim.

Nothing about grounding changes. A claim with no verbatim span is discarded
here exactly as it is on the KER path, and that is the whole point of
generalising the class rather than writing a second extractor: a second
implementation is a second chance to get the admission rule wrong.

The model call goes through ``backend.assessment.topic_engine._llm_json``, as
the collector's does, so a caller with no provider key gets the same failure
the rest of the pipeline gets.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field as _field
from typing import Any

log = logging.getLogger(__name__)


@dataclass
class ExtractionSubject:
    """One thing to extract about: an id, a title, and the text that describes it."""

    id: str
    title: str
    description: str = ""
    extra: dict[str, Any] = _field(default_factory=dict)


class SubjectExtractor:
    """Grounded extraction over a list of subjects.

    Callable, like the collector it generalises. The grounded statements are
    exposed on ``.statements`` and the queries actually issued on ``.queries``,
    so a record can carry both.
    """

    def __init__(self, *, topic_key: str,
                 query: Callable[[ExtractionSubject], str],
                 prompt: Callable[[ExtractionSubject, str], str],
                 row: Callable[[ExtractionSubject, dict, Any], Any] | None = None,
                 claim: Callable[[dict], str] | None = None,
                 store=None, client=None, model: str | None = None,
                 max_articles: int = 12, max_full_text: int = 6,
                 top_k: int = 12,
                 progress_cb: Callable[[str], None] | None = None,
                 cancel_check: Callable[[], bool] | None = None,
                 cache=None) -> None:
        self.cache = cache      # the session's full-text workspace, or None
        self.topic_key = topic_key
        self.query = query
        self.prompt = prompt
        self.row = row
        self.claim = claim or (lambda raw: str(raw.get("claim") or "").strip())
        self.store = store
        self.client = client
        self.model = model
        self.max_articles = max_articles
        self.max_full_text = max_full_text
        self.top_k = top_k
        self.progress_cb = progress_cb
        self.cancel_check = cancel_check
        self.statements: list = []
        #: pmcid -> (licence, licence url) of the papers this run fetched.
        self._licences: dict = {}
        self.queries: dict[str, str] = {}
        self.rejected: list[dict] = []
        #: Bibliographic rows of every paper met, and why a paper was not read.
        self.articles: dict[str, dict] = {}
        self.read: set[str] = set()
        self.dropped: dict[str, tuple[str, str]] = {}

    # ── logging ───────────────────────────────────────────────────────────────

    def _log(self, msg: str) -> None:
        log.info(msg)
        if self.progress_cb:
            self.progress_cb(msg)

    # ── the pass ──────────────────────────────────────────────────────────────

    def __call__(self, subjects: list[ExtractionSubject], *,
                 evaluation_id: str = "") -> list[Any]:
        from backend.assessment.topic_engine import _llm_json
        from backend.retrieval import EpmcClient, JatsChunker, search_articles
        from backend.retrieval.passage_store import PassageStore

        out: list[Any] = []
        for subject in subjects:
            if self.cancel_check is not None and self.cancel_check():
                from backend.agent.cancellation import JobCancelled
                self._log("⛔ Extraction stopped at the user's request.")
                raise JobCancelled()
            query = self.query(subject)
            self.queries[subject.id] = query
            self._log(f"  {self.topic_key}: searching for {subject.title!r}…")
            try:
                # Primary research only, as in the main search (see essentiality.py).
                articles, _terms, _hits = search_articles(
                    query, store=self.store, max_results=self.max_articles,
                    article_types=["Journal Article"])
            except Exception as exc:  # noqa: BLE001 — one subject must not end the pass
                log.warning("%s search failed for %s: %s",
                            self.topic_key, subject.id, exc)
                continue

            paragraphs = self._paragraphs(articles, EpmcClient, JatsChunker)
            if not paragraphs:
                self._log(f"  {self.topic_key}: no open-access full text for "
                          f"{subject.title!r}.")
                continue

            passages = PassageStore(paragraphs).retrieve(query, top_k=self.top_k)
            raw_rows = (_llm_json(self.client,
                                  self.prompt(subject, _render_passages(passages)))
                        or {}).get("rows") or []
            admitted = 0
            for raw in raw_rows:
                stmt = self.verify(raw, paragraphs, evaluation_id=evaluation_id)
                if stmt is None:
                    continue
                self.statements.append(stmt)
                admitted += 1
                if self.row is not None:
                    out.append(self.row(subject, raw, stmt))
            self._log(f"  {self.topic_key}: {admitted} verified row(s) for "
                      f"{subject.title!r}; {len(raw_rows) - admitted} rejected.")
        return out

    def _paragraphs(self, articles, EpmcClient, JatsChunker) -> list:
        epmc, chunker, paragraphs = EpmcClient(cache=self.cache), JatsChunker(), []
        epmc.register_licences(articles)   # the client refuses any paper not on the allow list
        self._licences.update({a.pmcid: (a.licence, a.licence_url) for a in articles})
        from backend.retrieval.epmc import article_row

        for art in articles:
            if art.pmcid:
                self.articles.setdefault(art.pmcid, article_row(art))
        for art in articles[self.max_full_text:]:
            if art.pmcid:
                self.dropped.setdefault(art.pmcid, ("not_requested", ""))
        for art in articles[: self.max_full_text]:
            if not art.pmcid:
                continue
            try:
                xml_text = epmc.fetch_fulltext_xml(art.pmcid)
            except Exception as exc:  # noqa: BLE001
                log.debug("%s: %s unavailable (%s)", self.topic_key, art.pmcid,
                          exc.__class__.__name__)
                self.dropped.setdefault(art.pmcid, (_drop_reason(exc), str(exc)[:200]))
                continue
            if xml_text:
                paragraphs.extend(chunker.chunk(art.pmcid, xml_text))
                self.read.add(art.pmcid)
            else:
                self.dropped.setdefault(art.pmcid, ("no_fulltext", ""))
        from backend.retrieval.licence import restrict_pairs
        restrict_pairs(self._licences, epmc.text_licences)   # QL-4
        return paragraphs

    # ── the admission rule ────────────────────────────────────────────────────

    def verify(self, raw: dict, paragraphs: list, *, evaluation_id: str = ""):
        """Admit one row only if its quote is verbatim in the indexed paragraph.

        Returns the :class:`GroundedStatement`, or ``None`` and a recorded
        rejection. The rejected rows are kept, not dropped: how many claims a
        model produced that the index could not confirm is a measurement of the
        run, and discarding it hides the extraction's error rate.
        """
        from backend.assessment.source_stamp import stamp_statement
        from backend.assessment.span_canonical import canonicalise_quote
        from backend.models.evaluation import GroundedStatement, PassageSpan, Stance

        if not isinstance(raw, dict):
            self.rejected.append({"reason": "not a row", "raw": raw})
            return None
        pmcid = str(raw.get("pmcid") or "")
        try:
            para_idx = int(raw.get("paragraph_index"))
        except (TypeError, ValueError):
            self.rejected.append({"reason": "no paragraph index", "raw": raw})
            return None
        quote = str(raw.get("verbatim_quote") or "")
        para = next((p for p in paragraphs
                     if p.pmcid == pmcid and p.paragraph_index == para_idx), None)
        if para is None:
            self.rejected.append({"reason": "paragraph not in the index", "raw": raw})
            return None
        if not quote:
            self.rejected.append({"reason": "no quote", "raw": raw})
            return None
        start = para.text.find(quote)
        if start < 0:
            # The rule the whole class exists for: no verbatim span, no claim.
            self.rejected.append({"reason": "quote is not in the paper", "raw": raw})
            return None
        c0, c1, canonical = canonicalise_quote(para.text, start, start + len(quote))
        stmt = GroundedStatement(
            id=str(uuid.uuid4()),
            evaluation_id=evaluation_id,
            consideration_key=self.topic_key,
            claim=self.claim(raw),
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
            stance_basis=" ".join(self.claim(raw).split()[:12]),
        )
        licence, licence_url = self._licences.get(pmcid, (None, None))
        stamp_statement(stmt, licence=licence, licence_url=licence_url,
                        paragraph_text=para.text)
        return stmt


def _drop_reason(exc: Exception) -> str:
    """The closed-vocabulary reason (``reference_use.REASON_LABELS``) for a failed fetch."""
    name = exc.__class__.__name__
    if name == "LicenceRefused":
        return "not_open_licence"
    if name == "FullTextUnrenderable":
        return "unrenderable"
    return "upstream_error"


def _render_passages(passages: list) -> str:
    """The retrieved passages, addressed by paragraph.

    Reuses the collector's renderer so the two extraction prompts address
    paragraphs identically; a model that names a paragraph the server can find
    is a model whose quote the server can check.
    """
    from backend.assessment.essentiality import _render_passages as _r
    return _r(passages)


__all__ = ["ExtractionSubject", "SubjectExtractor"]
