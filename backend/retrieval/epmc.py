"""
Europe PMC client.
OA filter: OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y AND NOT SRC:PPR
Full text via fullTextXML endpoint.
Respects rate limits; caches aggressively.
"""

from __future__ import annotations

import logging
import os
import random
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote, urlparse

import httpx
from tenacity import (
    RetryError,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential,
)

from backend.retrieval.licence import (
    ALLOWED_FOR_FULLTEXT, MAX_FULLTEXT_BYTES, Licence, LicenceRefused,
    classify, jats_licence, licence_url as _licence_url, valid_pmcid,
)
from backend.store.digest import jats_digest

log = logging.getLogger(__name__)


class DigestChanged(RuntimeError):
    """A replay refetched a paper and the body no longer has the digest the
    original run recorded. The named state is ``digest_changed``."""

    status = "digest_changed"

    def __init__(self, pmcid: str, expected: str, got: str) -> None:
        self.pmcid, self.expected, self.got = pmcid, expected, got
        super().__init__(
            f"{pmcid}: the body now has digest {got[:12]}, the original run read "
            f"{expected[:12]}.")


def replay_mode() -> bool:
    """Whether this process is replaying a stored run (``PONDER_REPLAY=1``).

    Ponder keeps no copy of an article, so a replay cannot read one. In replay
    mode (and whenever a digest is pinned) the body is refetched through the
    licence gate, never read from the session cache, and compared with the digest
    the original run recorded. A paper that fails the gate or whose digest changed
    gives a named state (``not_open_licence``, ``digest_changed``).
    """
    import os as _os
    return (_os.environ.get("PONDER_REPLAY") or "").strip().lower() in ("1", "true", "yes", "on")


class EpmcUnavailable(RuntimeError):
    """Europe PMC is persistently unreachable (503/timeout) — a user-facing job state,
    raised after the retry ceiling is exhausted so the orchestrator can surface a
    'source temporarily unavailable' message instead of an uncaught RetryError."""


class FullTextUnrenderable(RuntimeError):
    """Europe PMC cannot serve the full text of ONE record.

    The endpoint answers 500 — not 404 — for an article it holds no servable
    full text for, so a missing record arrives looking like a server fault.
    Checked against the live service on 2026-10-23: it returned XML for every
    one of fifteen ranked open-access candidates while the same two PMCIDs
    stayed 500 across repeated requests, which makes this a property of the
    record, not an outage. It is therefore raised per paper and handled like a
    404 — skip it, pull the next ranked paper — and never retried, since the
    retry ceiling would only be spent re-asking for an article that does not
    exist in servable form.
    """

_DEFAULT_EPMC_BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"
_ALLOWED_EPMC_HOSTS = frozenset({"www.ebi.ac.uk"})


def checked_epmc_base(raw: str | None) -> str:
    """The Europe PMC base URL, which must be https on an allowlisted host.

    ``PONDER_DEV_EPMC_BASE=1`` lifts the rule for local development, with a
    warning. Without the rule a spoofed base would point full-text requests at an
    arbitrary server, and the licence gate would then be reading its answers.
    """
    base = (raw or _DEFAULT_EPMC_BASE).rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme == "https" and parsed.hostname in _ALLOWED_EPMC_HOSTS:
        return base
    if os.getenv("PONDER_DEV_EPMC_BASE") == "1":
        log.warning("EPMC_API_BASE %r is outside the allowlist (PONDER_DEV_EPMC_BASE=1).", base)
        return base
    raise RuntimeError(
        f"EPMC_API_BASE {base!r} must be https on one of {sorted(_ALLOWED_EPMC_HOSTS)}.")


_EPMC_BASE = checked_epmc_base(os.getenv("EPMC_API_BASE"))
_SEARCH_URL = f"{_EPMC_BASE}/search"
_FT_URL = f"{_EPMC_BASE}/{{pmcid}}/fullTextXML"
import re as _re

_OA_FILTER = "OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y AND NOT SRC:PPR"
# Open-access/full-text base WITHOUT the preprint exclusion (added back conditionally;
# preprints are SRC:PPR, so a hardcoded "NOT SRC:PPR" would make the Preprint filter
# return nothing). Verified against the live Europe PMC API.
_OA_BASE = "OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y"
_NO_PREPRINT = "NOT SRC:PPR"

# Map the four UI publication-type options (lower-cased) to correct Europe PMC
# query clauses. "research-article" is a positive primary-research tag (reviews are
# "Review"/"review-article"), which excludes reviews by construction — far more
# reliable than including "Journal Article" (which ALSO tags reviews) and subtracting.
_TYPE_CLAUSES: dict[str, str] = {
    "journal article": 'PUB_TYPE:"research-article"',
    "research article": 'PUB_TYPE:"research-article"',
    "review": 'PUB_TYPE:"Review" OR PUB_TYPE:"review-article" OR PUB_TYPE:"Systematic Review" OR PUB_TYPE:"Meta-Analysis"',
    "preprint": "SRC:PPR",
    "book chapter": 'SRC:CBA OR PUB_TYPE:"Book"',
    "book": 'SRC:CBA OR PUB_TYPE:"Book"',
    "books & documents": 'SRC:CBA OR PUB_TYPE:"Book"',
}
_PREPRINT_OPTIONS = {"preprint"}
_RESEARCH_OPTIONS = {"journal article", "research article"}
_DATE_WINDOW_YEARS = 15  # cover established biology; most key mechanistic papers are 5-15 years old

# Europe PMC PUB_TYPE values that denote a review (not primary/experimental research).
# Used to EXCLUDE reviews when the user asks only for research articles — a review is
# also tagged PUB_TYPE:"Journal Article", so inclusion alone cannot separate them.
_REVIEW_PUB_TYPES = ("Review", "review-article", "Systematic Review", "Meta-Analysis")

# Europe PMC / MEDLINE publication types → canonical Ponder study_type. EPMC's
# pubTypeList is AUTHORITATIVE for the source paper's design; the LLM vocabulary
# lacks RCT / clinical-trial / guideline / meta-analysis and would otherwise
# mislabel them "Observational". Ordered most-specific-first.
_PUBTYPE_TO_STUDY_TYPE: list[tuple[frozenset[str], str]] = [
    (frozenset({"randomized controlled trial", "randomised controlled trial"}),
     "Experimental \u2014 randomized controlled trial"),
    (frozenset({"clinical trial", "controlled clinical trial", "pragmatic clinical trial",
                "clinical trial, phase i", "clinical trial, phase ii",
                "clinical trial, phase iii", "clinical trial, phase iv",
                "clinical trial protocol", "clinical trial, veterinary"}),
     "Experimental \u2014 clinical trial"),
    (frozenset({"practice guideline", "guideline", "consensus development conference",
                "consensus development conference, nih"}), "Practice guideline"),
    (frozenset({"meta-analysis"}), "Meta-analysis"),
    (frozenset({"systematic review"}), "Systematic review"),
    (frozenset({"case reports", "case report"}), "Case report"),
    (frozenset({"observational study", "observational study, veterinary"}), "Observational"),
    (frozenset({"review", "review-article", "scoping review"}), "Narrative review"),
    (frozenset({"editorial", "letter", "comment", "news", "published erratum",
                "retraction of publication"}), "Other"),
]


def study_type_from_pubtypes(pub_types) -> str | None:
    """Map a Europe PMC pubType list to a canonical study_type, or None when EPMC
    gives only generic tags (e.g. "Journal Article") — then the LLM's full-text
    classification (in vitro / in vivo / in silico) is kept instead."""
    norm = {str(t).strip().lower() for t in (pub_types or [])}
    for keys, label in _PUBTYPE_TO_STUDY_TYPE:
        if norm & keys:
            return label
    return None


def _is_review_type(t: str) -> bool:
    """True if the requested article type is a review/meta-analysis kind."""
    tl = t.strip().lower()
    return "review" in tl or "meta-analysis" in tl


# Study-type labels that count as a review/guideline for exclusion purposes.
REVIEW_STUDY_TYPES: frozenset[str] = frozenset({
    "Practice guideline", "Meta-analysis", "Systematic review", "Narrative review",
})


def reviews_selected(selected_types) -> bool:
    """True if the user's pub-type selection explicitly includes a review kind."""
    return bool(selected_types) and any(_is_review_type(t) for t in selected_types)


def is_review_source(pub_types) -> bool:
    """True if a paper's authoritative pubtype resolves to a review/guideline kind."""
    return study_type_from_pubtypes(pub_types) in REVIEW_STUDY_TYPES
_PAGE_SIZE = 25
_MIN_DELAY = 1.2        # minimum seconds between any two requests
_JITTER     = 0.4       # random extra delay (uniform 0–_JITTER) to avoid burst
_RATE_LIMIT_BACKOFF = 10  # seconds to back off on 429


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.ReadTimeout, httpx.ConnectTimeout, httpx.PoolTimeout)):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (429, 503, 502, 504)


class ArticleMetadata:
    __slots__ = ("pmcid", "pmid", "title", "authors", "journal", "year", "doi", "abstract",
                 "pub_types", "licence", "licence_url", "licence_source")

    def __init__(self, pmcid: str, pmid: str, title: str, authors: list[str],
                 journal: str, year: str | None, doi: str | None,
                 abstract: str | None = None, pub_types: list[str] | None = None,
                 licence: Licence = Licence.UNKNOWN, licence_url: str | None = None,
                 licence_source: str | None = None) -> None:
        self.licence = licence
        self.licence_url = licence_url
        #: "search_result" or "batch_lookup"; None while the licence is UNKNOWN.
        self.licence_source = licence_source
        self.pmcid = pmcid
        self.pmid = pmid
        self.title = title
        self.authors = authors
        self.pub_types = pub_types or []
        self.journal = journal
        self.year = year
        self.doi = doi
        self.abstract = abstract or ""

    def apa7_citation(self) -> str:
        """Generate APA 7th edition citation string deterministically."""
        author_str = _format_authors_apa(self.authors)
        year_str = f"({self.year})" if self.year else "(n.d.)"
        doi_str = f" https://doi.org/{self.doi}" if self.doi else ""
        return f"{author_str} {year_str}. {self.title}. {self.journal}.{doi_str}"


def _format_authors_apa(authors: list[str]) -> str:
    if not authors:
        return "Unknown"
    if len(authors) > 20:
        first_19 = "; ".join(_invert_name(a) for a in authors[:19])
        return f"{first_19}; ... {_invert_name(authors[-1])}"
    return "; ".join(_invert_name(a) for a in authors)


def _invert_name(name: str) -> str:
    """Convert 'First Last' or 'Last, F.' to APA 'Last, F.' format."""
    name = name.strip()
    if not name:
        return name
    # Already inverted: "Last, F. M." — keep as-is
    if "," in name:
        return name
    parts = name.split()
    if len(parts) == 1:
        return name
    # "First [Middle] Last" → "Last, F. [M.]"
    last = parts[-1]
    initials = " ".join(p[0].upper() + "." for p in parts[:-1] if p)
    return f"{last}, {initials}"


def resolve_date_range(
    date_window_years: int | None = _DATE_WINDOW_YEARS, *, now: datetime | None = None,
) -> tuple[int, int] | None:
    """Freeze a relative publication-date window into absolute years.

    THE ONLY place a clock is read for the date filter, and it is read ONCE per
    job. Query construction used to call ``datetime.now()`` twice on every
    search, so the same stored spec searched different literature depending on
    when it ran, and two arms of one job could straddle midnight on New Year's
    Eve. The job resolves the window here, stores the result in its
    ``RetrievalSpec``, and passes the absolute pair down; below that boundary the
    engine never reads the clock.

    Returns ``(year_from, year_to)``, or ``None`` when the window is relaxed
    entirely (``date_window_years=None`` — the biological-plausibility pass,
    Handbook \u00a73G-i).
    """
    if date_window_years is None:
        return None
    today = now or datetime.now(timezone.utc)
    return today.year - int(date_window_years), today.year


#: Sentinel for "the caller said nothing about the date window", so that an
#: explicit ``date_range=None`` can mean what it says — relax the window
#: entirely — instead of being indistinguishable from an omitted argument and
#: silently inheriting the default 15-year window.
_WINDOW_UNSET: Any = object()


def date_clause(date_range: tuple[int, int] | None) -> str:
    """The Europe PMC date clause for an already-resolved absolute window."""
    if not date_range:
        return ""
    year_from, year_to = date_range
    return f"FIRST_PDATE:[{int(year_from)} TO {int(year_to)}]"


class EpmcClient:
    def __init__(self, cache=None) -> None:
        #: A session ``Workspace`` (``backend.retrieval.fulltext_cache``) or None
        #: for no caching. Full text is read and written nowhere else.
        self._cache = cache
        self._last_request = 0.0
        #: pmcid -> licence the metadata gave it. Anything not registered is UNKNOWN
        #: and refused by ``fetch_fulltext_xml``.
        self._licences: dict[str, Licence] = {}
        # Raw EPMC totalHitCount from the most recent search() call (PRISMA "identified").
        self.last_total_hit_count: int = 0
        #: The query string as actually sent, and the date clause inside it. Only
        #: ``date_window_years`` was ever stored on a record, but the clause is
        #: computed from *today's* date at run time, so a stored window does not
        #: identify the search — two runs a year apart with the same window search
        #: different literature. These let a stored run be re-executed verbatim.
        self.last_full_query: str | None = None
        self.last_date_filter: str | None = None
        #: Every identity field of the search this client last issued, in the
        #: key vocabulary of ``models.RetrievalSpec``. The resolved query alone
        #: does not identify a search: the OA clause, the page size and the
        #: result ceiling all bound what came back, and a spec that omits them
        #: cannot be compared between two runs.
        self.last_spec: dict[str, object] = {}

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request
        delay = _MIN_DELAY + random.uniform(0, _JITTER)
        if elapsed < delay:
            time.sleep(delay - elapsed)
        self._last_request = time.monotonic()

    def search(
        self, query: str, max_results: int = 50,
        date_window_years: int | None = _DATE_WINDOW_YEARS,
        article_types: list[str] | None = None,
        *, date_range: tuple[int, int] | None | Any = _WINDOW_UNSET,
    ) -> list[ArticleMetadata]:
        """Search Europe PMC with the OA filter applied. Raises ``EpmcUnavailable``
        when the source is persistently down (after the retry ceiling).

        ``article_types`` accepts Europe PMC ARTICLE_TYPE values, e.g.
        ``["research-article"]`` or ``["research-article", "review-article"]``.
        Pass ``None`` (default) to apply no article-type filter (all types).

        Pass ``date_range=(year_from, year_to)`` — resolved once per job by
        ``resolve_date_range`` — to search a frozen absolute window, or
        ``date_range=None`` to relax it entirely. The legacy
        ``date_window_years`` is still accepted and is resolved here, at the
        job-facing boundary; it applies only when ``date_range`` is omitted.
        """
        if date_range is _WINDOW_UNSET:
            date_range = resolve_date_range(date_window_years)
        try:
            return self._search(query, max_results, date_range, article_types)
        except RetryError as exc:
            raise EpmcUnavailable(
                "Europe PMC search is temporarily unavailable (repeated 503/timeout). "
                "Please retry in a few minutes."
            ) from exc

    @retry(stop=stop_after_attempt(8), wait=wait_random_exponential(min=3, max=90),
           retry=retry_if_exception(_is_retryable))
    def _search(
        self, query: str, max_results: int = 50,
        date_range: tuple[int, int] | None = None,
        article_types: list[str] | None = None,
    ) -> list[ArticleMetadata]:
        """Search Europe PMC with the OA filter applied.

        ``date_range`` is an ALREADY-RESOLVED absolute ``(year_from, year_to)``
        pair bounding publication date; pass ``None`` to relax it entirely —
        biological plausibility endorses canonical reviews/textbooks that are
        often older (Handbook §3G-i, design §2). Nothing below this point reads
        the clock: the window is frozen by ``resolve_date_range`` at job start
        (R-06), so one stored spec always builds one query string.
        """
        _clause = date_clause(date_range)
        date_filter = f" AND {_clause}" if _clause else ""
        if article_types:
            # Map each UI option to its correct Europe PMC clause (verified live).
            norm = [t.strip().lower() for t in article_types]
            wants_preprints = any(t in _PREPRINT_OPTIONS for t in norm)
            wants_reviews = any(_is_review_type(t) for t in norm)
            # Preprints are SRC:PPR — only keep the "NOT SRC:PPR" guard when preprints
            # were NOT requested (otherwise the filter would exclude the very records asked for).
            oa = _OA_BASE if wants_preprints else f"{_OA_BASE} AND {_NO_PREPRINT}"
            clauses = [f"({_TYPE_CLAUSES[t]})" for t in norm if t in _TYPE_CLAUSES]
            if not clauses:
                # Unknown option value(s) → apply no type filter (all OA full-text types).
                full_query = f"({query}) AND {oa}{date_filter}"
            else:
                type_clause = " OR ".join(clauses)
                full_query = f"({query}) AND {oa}{date_filter} AND ({type_clause})"
                # Belt-and-suspenders: when ONLY research articles are requested, drop the
                # minority of records dual-tagged research-article AND review.
                research_only = (
                    any(t in _RESEARCH_OPTIONS for t in norm)
                    and not wants_reviews and not wants_preprints
                    and not any(t in ("book", "book chapter", "books & documents") for t in norm)
                )
                if research_only:
                    excl = " OR ".join(f'PUB_TYPE:"{t}"' for t in _REVIEW_PUB_TYPES)
                    full_query = f"{full_query} NOT ({excl})"
            oa_filter_used = oa
        else:
            full_query = f"({query}) AND {_OA_FILTER}{date_filter}"
            oa_filter_used = _OA_FILTER
        self.last_full_query = full_query
        self.last_date_filter = date_filter or None
        # The whole identity of this search, recorded as it is issued (R-05).
        self.last_spec = {
            "issued_query": full_query,
            "oa_filter": oa_filter_used,
            "date_filter_absolute": _clause or None,
            "article_types": list(article_types) if article_types else None,
            # MeSH expansion was removed from this client (its lookup ran after
            # the HTTP client had closed and silently returned nothing), so a
            # spec reports no expansion rather than leaving the field to be read
            # as "unknown".
            "mesh_expand": False,
            "mesh_terms_resolved": [],
            "page_size": _PAGE_SIZE,
            "max_results": max_results,
        }
        results: list[ArticleMetadata] = []
        cursor = "*"
        log.debug("EPMC full_query: %r", full_query)
        log.info("EPMC search: %s", full_query)
        while len(results) < max_results:
            self._throttle()
            with httpx.Client(timeout=60) as client:
                r = client.get(_SEARCH_URL, params={
                    "query": full_query,
                    "format": "json",
                    "pageSize": min(_PAGE_SIZE, max_results - len(results)),
                    "cursorMark": cursor,
                    "resultType": "core",
                })
                r.raise_for_status()
                data = r.json()
            # Surface the raw total hit count (PRISMA "identified") from the
            # first page; EPMC reports it on every page.
            try:
                self.last_total_hit_count = int(data.get("hitCount", 0)) or self.last_total_hit_count
            except (TypeError, ValueError):
                pass
            hits = data.get("resultList", {}).get("result", [])
            for h in hits:
                meta = _parse_metadata(h)
                if meta:
                    results.append(meta)
            next_cursor = data.get("nextCursorMark")
            if not next_cursor or next_cursor == cursor or not hits:
                break
            cursor = next_cursor
        log.info("EPMC search returned %d articles", len(results))
        return results[:max_results]

    def register_licences(self, articles) -> None:
        """Record the licence of each article (anything with ``pmcid`` and
        ``licence``) so the defensive check in ``fetch_fulltext_xml`` can see it."""
        for a in articles:
            pmcid = valid_pmcid(getattr(a, "pmcid", None))
            if pmcid:
                self._licences[pmcid] = getattr(a, "licence", Licence.UNKNOWN)

    def fetch_fulltext_xml(self, pmcid: str, *, pinned_sha: str | None = None) -> str | None:
        """Fetch full-text JATS XML. Returns raw XML string or None (404). Raises
        ``EpmcUnavailable`` when the source is persistently down, and
        ``LicenceRefused`` when the paper's registered licence is not on the
        full-text allow list (checked before the cache, replay and the network, and
        outside the retry, so a pinned digest never authorises a download).

        ``pinned_sha`` is the digest a replay of a stored run recorded
        (``EvaluationRecord.corpus_digest``). The body is refetched, never read
        from the cache, and ``DigestChanged`` is raised when it differs.
        """
        clean = valid_pmcid(pmcid)
        if clean is None:
            raise ValueError(f"not a valid PMCID: {pmcid!r}")
        pmcid = clean
        lic = self._licences.get(pmcid, Licence.UNKNOWN)
        if lic not in ALLOWED_FOR_FULLTEXT:
            raise LicenceRefused(pmcid, lic)
        try:
            return self._fetch_fulltext_xml(pmcid, pinned_sha=pinned_sha)
        except RetryError as exc:
            raise EpmcUnavailable(
                f"Europe PMC full-text fetch for {pmcid} is temporarily unavailable "
                "(repeated 503/timeout)."
            ) from exc

    @retry(stop=stop_after_attempt(8), wait=wait_random_exponential(min=_RATE_LIMIT_BACKOFF, max=90),
           retry=retry_if_exception(_is_retryable))
    def _fetch_fulltext_xml(self, pmcid: str, *, pinned_sha: str | None = None) -> str | None:
        """Fetch full-text JATS XML. Returns raw XML string or None."""
        replaying = bool(pinned_sha) or replay_mode()
        if self._cache is not None and not replaying:
            cached = self._cache.get(pmcid)
            if cached:
                log.debug("session cache hit: %s", pmcid)
                return cached
        url = _FT_URL.format(pmcid=quote(pmcid, safe=""))
        self._throttle()
        log.info("Fetching full text: %s", url)
        with httpx.Client(timeout=90) as client, client.stream("GET", url) as r:
            if r.status_code == 429:
                log.warning("EPMC rate limit hit for %s — backing off", pmcid)
                r.raise_for_status()   # triggers tenacity retry
            if r.status_code == 404:
                log.warning("Full text not found for %s", pmcid)
                return None
            if r.status_code == 500:
                # A record-level miss wearing a server error's clothes — see
                # FullTextUnrenderable. Raised, not returned as None, so the caller
                # can report it as what it is rather than folding it into the 404s.
                log.warning("Full text not servable for %s (Europe PMC 500)", pmcid)
                raise FullTextUnrenderable(
                    f"Europe PMC has no servable full text for {pmcid} (HTTP 500)."
                )
            r.raise_for_status()
            body = bytearray()
            for chunk in r.iter_bytes():
                body += chunk
                if len(body) > MAX_FULLTEXT_BYTES:
                    raise FullTextUnrenderable(
                        f"Full text for {pmcid} exceeds the {MAX_FULLTEXT_BYTES} byte cap.")
            xml_text = body.decode(r.encoding or "utf-8", errors="replace")
        # Defence in depth: the body must state an allowed licence itself. A
        # refused body is neither cached nor returned.
        jats_lic = jats_licence(xml_text)
        if jats_lic not in ALLOWED_FOR_FULLTEXT:
            raise LicenceRefused(pmcid, jats_lic, "licence stated in the JATS body")
        if pinned_sha and jats_digest(xml_text) != pinned_sha:
            raise DigestChanged(pmcid, pinned_sha, jats_digest(xml_text))
        meta_lic = self._licences.get(pmcid, Licence.UNKNOWN)
        if jats_lic is not meta_lic:
            log.warning("licence metadata defect for %s: metadata %s, JATS %s",
                        pmcid, meta_lic.value, jats_lic.value)
        if self._cache is not None:
            self._cache.put(pmcid, xml_text, jats_lic, source="fulltext")
        return xml_text


def search_articles(
    query: str,
    store=None,
    max_results: int = 50,
    date_window_years: int | None = _DATE_WINDOW_YEARS,
    article_types: list[str] | None = None,
    resolved: dict[str, str | None] | None = None,
    *,
    date_range: tuple[int, int] | None | Any = _WINDOW_UNSET,
) -> tuple[list[ArticleMetadata], list[str], int]:
    """High-level search.

    There is no synonym expansion: the query is sent as built. A MeSH expansion
    step existed here and never functioned — its lookup ran after the HTTP client
    had closed, so every call raised and was swallowed, returning no synonyms
    while the strategy topic reported expansion as applied. It was removed rather
    than repaired, so what is searched is exactly what the query says.

    ``date_window_years=None`` relaxes the publication-date window (used by the
    biological-plausibility query — Handbook §3G-i).

    ``article_types`` filters by Europe PMC ARTICLE_TYPE, e.g.
    ``["research-article"]``. Pass ``None`` to apply no filter (all types).

    Returns (articles, expanded_terms, total_hit_count); expanded_terms holds the
    single query as issued, and total_hit_count is
    the raw EPMC hitCount (PRISMA "identified").

    ``date_range=(year_from, year_to)`` searches a window already frozen by
    ``resolve_date_range`` at job start (R-06), and ``date_range=None`` relaxes
    it entirely. Either takes precedence over ``date_window_years``, which
    applies only when ``date_range`` is omitted altogether.

    Pass a dict as ``resolved`` to receive the search as actually issued: the
    keys ``query`` and ``date_filter`` (the full query string and its date
    clause), plus every identity field of ``models.RetrievalSpec`` — so one
    ``RetrievalSpec`` can be built per search arm without the caller
    reconstructing what was sent. It is an out-parameter rather than an extra
    return value because the secondary passes run concurrently in threads and
    each needs its own destination — module state would record whichever pass
    finished last.
    """
    client = EpmcClient()
    expanded_terms = [query]
    articles = client.search(query, max_results=max_results, date_window_years=date_window_years,
                             article_types=article_types, date_range=date_range)
    if resolved is not None:
        resolved.update(client.last_spec)
        resolved["query"] = client.last_full_query
        resolved["date_filter"] = client.last_date_filter
    return articles, expanded_terms, client.last_total_hit_count


def _parse_metadata(h: dict[str, Any], source: str = "search_result") -> ArticleMetadata | None:
    # Only a real PMCID counts: ``id`` can be a PMID or a preprint id.
    pmcid = valid_pmcid(h.get("pmcid"))
    if not pmcid:
        return None
    licence_text = h.get("license")
    licence = classify(licence_text)
    authors = []
    for a in h.get("authorList", {}).get("author", []):
        first = a.get("firstName", "").strip()
        last = a.get("lastName", "").strip()
        if first and last:
            name = f"{first} {last}"
        else:
            name = a.get("fullName", "").strip() or f"{last} {a.get('initials', '')}".strip()
        if name:
            authors.append(name)
    journal_info = h.get("journalInfo", {})
    journal = journal_info.get("journal", {}).get("title", "") or h.get("source", "")
    year = journal_info.get("yearOfPublication") or h.get("pubYear")
    abstract = h.get("abstractText") or h.get("abstract") or ""
    pub_types = [str(p) for p in (h.get("pubTypeList", {}) or {}).get("pubType", []) if p]
    # Strip HTML-like tags from abstract
    abstract = _re.sub(r"<[^>]+>", " ", abstract).strip()
    return ArticleMetadata(
        pmcid=pmcid,
        pmid=str(h.get("pmid", "")),
        title=h.get("title", ""),
        authors=authors,
        journal=journal,
        year=str(year) if year else None,
        doi=h.get("doi"),
        abstract=abstract,
        pub_types=pub_types,
        licence=licence,
        licence_url=_licence_url(licence_text),
        licence_source=source if licence is not Licence.UNKNOWN else None,
    )


def fetch_metadata_for_pmcids(pmcids: list[str], timeout: int = 60) -> list[ArticleMetadata]:
    """Bibliographic records for PMCIDs the run never searched for.

    A statement reused from the evidence bank carries a PMCID whose paper was
    retrieved by an EARLIER run, so this run holds no metadata for it and can
    only cite it as "PMC8944900". Europe PMC answers a ``PMCID:`` query for any
    record, so the author and year are one lookup away rather than unknowable.

    Batched into OR-joined queries; a batch that fails is skipped rather than
    raised, because a missing citation label must never end an assessment.
    """
    wanted = [p for p in dict.fromkeys(valid_pmcid(p) for p in pmcids) if p]
    out: list[ArticleMetadata] = []
    for i in range(0, len(wanted), 25):
        batch = wanted[i:i + 25]
        query = " OR ".join(f"PMCID:{p}" for p in batch)
        try:
            with httpx.Client(timeout=timeout) as client:
                r = client.get(_SEARCH_URL, params={
                    "query": query, "format": "json",
                    "resultType": "core", "pageSize": len(batch),
                })
            r.raise_for_status()
            hits = r.json().get("resultList", {}).get("result", [])
        except Exception as exc:  # noqa: BLE001 — citation metadata is never load-bearing
            log.warning("PMCID metadata lookup failed for %d record(s): %s", len(batch), exc)
            continue
        for h in hits:
            meta = _parse_metadata(h, source="batch_lookup")
            if meta and meta.pmcid in batch:   # an answer for an id nobody asked about is dropped
                out.append(meta)
    log.info("PMCID metadata lookup: %d of %d record(s) resolved", len(out), len(wanted))
    return out


def screen_articles_for_relevance(
    articles: list[ArticleMetadata],
    upstream_ke: str,
    downstream_ke: str,
    ker_description: str,
    model_client,
    max_selected: int = 25,
    progress_cb=None,
) -> list[ArticleMetadata]:
    """PRISMA-style abstract screening: LLM selects most relevant articles for this KER.

    NOT WIRED INTO THE LIVE ASSESSMENT PATH. The screen was removed from
    ``/evaluate`` because the size of the evidence base is not a thing a model
    should decide run to run: the same KER screened to a different number of
    papers each time, which makes the corpus — and therefore every count and
    rating derived from it — non-reproducible, and it bound the corpus below
    the configured ``MAX_FULL_TEXT`` so the cap could never be reached. The
    pool is now bounded by Europe PMC relevance rank and that cap.

    Kept because the function is referenced by the test suite and the docs
    page, and because a future screening design may reuse the prompt. Anything
    re-enabling it should read the caveats above first.

    Sends all titles + abstracts to the configured model in one call; returns up
    to max_selected articles, in relevance rank, that directly support evidence
    for the upstream → downstream KER. Falls back to the top ``max_selected`` by
    rank if the call fails.
    """
    import json as _json

    if not articles:
        return []
    if len(articles) <= max_selected:
        return articles

    if progress_cb:
        progress_cb(f"PRISMA screening: reviewing {len(articles)} abstracts for relevance…")

    candidates = []
    for i, a in enumerate(articles):
        snippet = a.abstract[:400] if a.abstract else "(no abstract)"
        candidates.append(
            f"[{i}] PMCID={a.pmcid}\nTitle: {a.title}\nAbstract: {snippet}"
        )

    prompt = (
        f"You are screening abstracts for a systematic evidence review.\n"
        f"Key Event Relationship (KER): {upstream_ke} → {downstream_ke}\n"
        f"KER context: {ker_description}\n\n"
        f"Select the {max_selected} articles MOST LIKELY to contain direct evidence "
        f"(mechanistic, experimental, or computational) about this specific causal link.\n"
        f"Exclude articles that only tangentially mention either KE without addressing the link.\n\n"
        f"Articles:\n{'---'.join(candidates)}\n\n"
        f"Respond with a JSON array of selected indices (integers 0-{len(articles)-1}), "
        f"e.g. [0, 3, 7, ...]. Output ONLY the JSON array, nothing else."
    )

    try:
        from backend import llm_types as _types
        from backend.llm_concurrency import gated_generate
        from backend.llm_provider import default_model
        _screen_model = default_model("extraction")
        response = gated_generate(
            model_client,
            model=_screen_model,
            contents=prompt,
            config=_types.GenerateContentConfig(
                max_output_tokens=4096,
            ),
        )
        text = response.text.strip()
        log.debug("PRISMA screening raw response: %s", text[:300])
        # Strip markdown fences if present
        text = _re.sub(r"```[a-z]*\n?", "", text).strip()
        # Find the first JSON array (may contain multi-digit numbers)
        m = _re.search(r"\[[\d,\s]+\]", text)
        if not m:
            # Try to extract all numbers mentioned and build an array
            nums = _re.findall(r"\b(\d+)\b", text)
            if nums:
                indices = [int(n) for n in nums]
                log.info("PRISMA screening: extracted %d indices from free text", len(indices))
            else:
                log.warning("PRISMA screening: could not parse LLM response, using top %d", max_selected)
                return articles[:max_selected]
        else:
            indices = _json.loads(m.group())
        # Selection, not ordering: return the chosen papers in RELEVANCE RANK.
        # Taking them in the order the model emitted its indices silently
        # reordered the pool, and everything downstream — the ranked walk, the
        # reserved-slot interleave, the stop-at-target rule — assumes rank order.
        # The set also de-duplicates: a repeated index used to queue the same
        # paper twice, where the JATS cache made the second fetch invisible
        # while it still consumed one of the full-text slots.
        chosen = sorted({int(i) for i in indices if 0 <= int(i) < len(articles)})
        valid = [articles[i] for i in chosen]
        log.info(
            "PRISMA screening: selected %d / %d articles (%d duplicate or "
            "out-of-range index/indices discarded)",
            len(valid), len(articles), len(list(indices)) - len(chosen),
        )
        if progress_cb:
            progress_cb(f"PRISMA screening: {len(valid)} articles selected for full-text retrieval.")
        return valid[:max_selected]
    except Exception as exc:
        log.warning("PRISMA screening failed (non-fatal): %s — using top %d", exc, max_selected)
        return articles[:max_selected]


