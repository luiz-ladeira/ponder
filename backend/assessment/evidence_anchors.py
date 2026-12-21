"""Bind spans of assessment prose to the evidence behind them.

An assessment narrative cites its sources the way a paper does — ``(Andersen et
al., 2026, narrative review)`` — which tells a reader WHICH paper supports a
sentence but not which grounded statement, and gives the interface nothing to
attach a card to. This module turns those inline citations into addressed anchors:
a character range in one narrative, the paper it names, and the admitted
statements from that paper which the rating actually read.

Three properties are deliberate.

**It is pure and runs on read.** No LLM call, no network, no mutation of the
record. A statement rejected during validation changes what the panel shows the
next time it is opened, because the anchors are recomputed rather than stored.

**It attaches only what the rating read.** A topic's ``supporting_statement_ids``
and ``counter_statement_ids`` are the slice the rating was given; an axis can have
hundreds of admitted statements and a rating that read thirty. Attaching the rest
would make the panel claim the narrative rests on evidence no rating call saw.

**An unresolved citation is counted, not dropped.** A token the resolver cannot
match to an admitted statement is a real discrepancy — the prose cites a paper the
rating's own slice does not contain — and silently omitting it would hide exactly
the kind of gap the rubric reviewer's traceability question exists to find.

The citation level is the retrofit: it works on every stored evaluation. It is not
the same claim as claim-level binding, where the narrative itself names the
statements each sentence rests on; ``level`` on every anchor says which one
produced it, so the interface can tell the reader what a marker means.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field, field

log = logging.getLogger(__name__)

#: The inline citation form the prompts ask for, as it actually appears:
#: ``(Surname et al., 2026)`` optionally followed by the study design clause the
#: rating prompts request — ``(Andersen et al., 2026, narrative review)`` — and
#: optionally several papers in one parenthesis separated by semicolons.
#: The year is the anchor: a parenthesis with no year is prose, not a citation.
_CITATION = re.compile(
    r"\((?P<body>[^()]{3,200}?\b(?:1[89]|20)\d{2}[a-z]?[^()]{0,80})\)"
)
#: One paper inside a possibly multi-paper parenthesis.
_ONE_PAPER = re.compile(
    r"(?P<author>[^;,]+?)\s*,?\s*(?P<year>(?:1[89]|20)\d{2}[a-z]?)\b"
)
#: Surname tokens that are not surnames. A parenthesis like "(E2 synthesis by
#: granulosa cells, 2026)" would otherwise resolve to a paper named "E2".
_NOT_A_SURNAME = re.compile(r"^(?:see|e\.?g\.?|cf\.?|and|or|the|in|from|per)$", re.I)
#: An accession is not an author. ``PMC13072056`` contains "2056", which the
#: author-year pattern happily reads as a year, leaving an author of "Pmc1307"
#: and a citation to a paper from the year 2056. Five such phantom citations sit
#: in the archived runs. The accession pass handles these spans correctly, so the
#: author-year pass has to decline them rather than claim them first.
_ACCESSION_FRAGMENT = re.compile(r"^pmc\d*$", re.I)
#: A surname has letters in it. Tokens like "N D -" come from prose such as
#: "(n.d. - 2025)" and produced a citation to an author named "-".
_HAS_A_NAME = re.compile(r"[A-Za-z]{2,}")
#: A bare accession used as a citation — ``(PMC12619470)``, ``PMID: 42344416``.
#: An accession is not a citation: it names a database record, not an author and a
#: year, and a reader cannot tell from it whose work is being cited. 201 of these
#: appear across the stored narratives, so the renderer has to be able to turn one
#: back into a citation rather than only the prompts being told to stop writing them.
_ACCESSION = re.compile(
    r"\b(?:(?P<pmcid>PMC\d{5,})|PMID\s*:?\s*(?P<pmid>\d{6,}))\b",
    re.I,
)


@dataclass
class EvidenceAnchor:
    """One bound span of narrative, and the evidence behind it."""
    topic_key: str
    char_start: int
    char_end: int
    #: The citation exactly as the prose renders it, for the marker's label.
    label: str
    #: Where the citation points: PubMed where a PMID is held, the Europe PMC
    #: article page otherwise. Never a PubMed URL built from a PMCID, which would
    #: resolve to the wrong record.
    url: str = ""
    pmcid: str | None = None
    statement_ids: list[str] = field(default_factory=list)
    #: 'claim' when the narrative named the statements itself, 'citation' when
    #: they were resolved from an inline citation token. The two are different
    #: claims about what the marker means and the interface must say which.
    #: Statements from this citation's paper that an operator REJECTED. Not
    #: evidence, so absent from ``statement_ids`` and from every count — kept so
    #: the panel can show them struck through with a way to restore them.
    rejected_statement_ids: list[str] = field(default_factory=list)
    #: Whether the rendered text REPLACES the span. A citation anchor replaces
    #: its token with "Surname et al. YEAR"; a claim anchor spans a whole
    #: sentence that must stay exactly as written and only gains a marker.
    replace_span: bool = True
    #: Whether this anchor carries a marker. False on a citation inside a
    #: narrative that also has claim-level anchors: the claim already carries
    #: the marker, and a second one on the citation inside it would mark the
    #: same evidence twice.
    marker: bool = True
    #: True when the span should be DELETED from the rendered prose rather than
    #: marked: an accession printed alongside the same paper's author-year
    #: citation in one parenthesis. Rendering both would give a reader two
    #: markers for one source and leave the accession on the page, which is the
    #: form a citation should never take.
    redundant: bool = False
    level: str = "citation"
    #: Why no statement is attached, when none is. Never left silent.
    unresolved_reason: str = ""

    @property
    def resolved(self) -> bool:
        return bool(self.statement_ids)


def _citation_label(meta: dict | None, pmcid: str | None,
                    author: str, year: str) -> str:
    """How the marker names the paper: ``Surname et al. 2026``.

    Taken from the retrieved metadata where the citation resolved, so the label is
    the record's own author rather than whatever the narrative typed. Where it did
    not resolve, the narrative's own token is shown back \u2014 a reader needs to see
    the citation that could not be matched, and substituting an accession for it
    would replace a name with an identifier, which is not a citation.
    """
    from .citations import display_citation

    resolved = display_citation(meta, pmcid or "")
    if resolved:
        return resolved
    token = " ".join(w.capitalize() if w.islower() else w for w in author.split())
    return f"{token} et al., {year}".strip()


def _clean_author(raw: str) -> str:
    """The surname out of a citation token: 'Andersen et al.' -> 'andersen'.

    Both halves of the match are normalised through this, so a multi-word surname
    stays comparable: 'van der Berg et al.' and the metadata's 'van der Berg' both
    reduce to 'van der berg'. Comparing only the final token would have matched
    'Berg' against 'van der Berg' and missed every compound name.
    """
    s = re.sub(r"\b(?:et\s+al|and\s+colleagues)\b\.?", " ", raw, flags=re.I)
    s = re.sub(r"[.,;&]+|\band\b", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def _author_year_variants(meta: dict, pmcid: str) -> set[str]:
    """Every way this paper's citation could legitimately be written.

    Built from the same metadata ``short_citation`` uses, so a token the resolver
    cannot match is a genuine mismatch rather than a difference of formatting. Both
    the whole surname and its final word are registered, because a narrative may
    shorten 'van der Berg' to 'Berg' and that is still the same paper.
    """
    from .apa import parse_authors

    out: set[str] = set()
    authors = parse_authors(meta)
    year = str(meta.get("year") or "").strip()
    if not (authors and year):
        return out
    years = {year + str(meta.get("_suffix") or "")}
    if not meta.get("_suffix"):
        # Prose written while a letter applied (before the list shrank) still resolves.
        years.update({year} | {year + c for c in "abcdefghijklmnopqrstuvwxyz"})
    names = {_clean_author(authors[0].family)}
    if len(authors) == 2:                      # "Smith & Jones" reads as "smith jones"
        names.add(_clean_author(f"{authors[0].family} {authors[1].family}"))
        names.add(_clean_author(authors[1].family).split()[-1])
    for name in names:
        for y in years:
            out.add(f"{name}|{y}")
            out.add(f"{name.split()[-1]}|{y}")
    return out


def _statements_for(record, topic_key: str, *, rejected: bool = False,
                    ) -> dict[str, list]:
    """``pmcid -> statements`` restricted to what THIS topic's rating read.

    Falls back to every admitted statement on the axis only when the topic
    recorded no ids at all — a prose topic that never published a slice. The
    fallback is reported on the anchor, because 'the rating read this' and 'the
    axis holds this' are different statements about the evidence.
    """
    from backend.models import StatementStatus
    from backend.store.statement_ids import normalise_topic_key

    from .topics import TOPIC_REGISTRY

    tr = (record.topic_results or {}).get(topic_key)
    wanted = set((getattr(tr, "supporting_statement_ids", None) or [])
                 + (getattr(tr, "counter_statement_ids", None) or []))
    # A topic that is not itself a rated axis — a synthesis, an applicability
    # table, the KER description — cites ACROSS axes by design, so restricting it
    # to statements filed under its own key finds nothing: no statement carries
    # consideration_key='ker_description'. Those topics see the whole admitted
    # pool, which is the same rule evidence_for_topic applies for the same reason.
    topic = TOPIC_REGISTRY.get(topic_key)
    is_axis = bool(getattr(topic, "rated", False)) if topic else False

    by_pmcid: dict[str, list] = {}
    for s in (record.statements or []):
        if not s.span:
            continue
        # With ``rejected=True`` this returns the REJECTED statements instead,
        # under the same slice rule. They are not evidence any more, so they
        # never enter an anchor's statement_ids and never change a count — but
        # they stay visible in the panel, because a reader must be able to see
        # what was rejected and put it back.
        if (s.status == StatementStatus.REJECTED) != rejected:
            continue
        if wanted:
            if s.id not in wanted:
                continue
        elif is_axis and (normalise_topic_key(s.consideration_key)
                          != normalise_topic_key(topic_key)):
            continue
        by_pmcid.setdefault(s.span.pmcid, []).append(s)
    return by_pmcid


def resolve_anchors(record, topic_keys: tuple[str, ...] | None = None,
                    ) -> tuple[list[EvidenceAnchor], dict]:
    """Anchors for one evaluation, plus a resolution report.

    ``topic_keys`` defaults to every topic that has a narrative. The report counts
    resolved and unresolved citations per topic — the number the interface shows
    instead of silently rendering fewer markers than the prose has citations.
    """
    from .citations import citation_index, display_citation, source_url

    from backend.models import StatementStatus

    meta_by_pmcid = citation_index(record)
    # Papers whose statements were all rejected during validation. "The rating
    # never read this paper" and "the operator rejected everything this paper
    # said" are different facts about an assessment, and a reader deciding
    # whether to trust a citation needs to be told which one applies.
    rejected_only: set[str] = set()
    _seen: dict[str, set[bool]] = {}
    for s in (record.statements or []):
        if s.span:
            _seen.setdefault(s.span.pmcid, set()).add(
                s.status == StatementStatus.REJECTED)
    rejected_only = {p for p, v in _seen.items() if v == {True}}
    variants = {pmcid: _author_year_variants(m, pmcid)
                for pmcid, m in meta_by_pmcid.items()}

    keys = topic_keys or tuple(
        k for k, tr in (record.topic_results or {}).items()
        if (getattr(tr, "narrative", "") or "").strip()
    )
    anchors: list[EvidenceAnchor] = []
    report: dict[str, dict] = {}

    for topic_key in keys:
        tr = (record.topic_results or {}).get(topic_key)
        narrative = (getattr(tr, "narrative", "") or "")
        if not narrative.strip():
            continue
        by_pmcid = _statements_for(record, topic_key)
        rejected_by_pmcid = _statements_for(record, topic_key, rejected=True)
        used_slice = bool((getattr(tr, "supporting_statement_ids", None) or [])
                          + (getattr(tr, "counter_statement_ids", None) or []))
        n_resolved = n_unresolved = 0

        for match in _CITATION.finditer(narrative):
            body = match.group("body")
            papers = [m for m in _ONE_PAPER.finditer(body)]
            if not papers:
                continue
            for paper in papers:
                author = _clean_author(paper.group("author"))
                year = paper.group("year")
                if not author or _NOT_A_SURNAME.match(author.split()[-1]):
                    continue
                if any(_ACCESSION_FRAGMENT.match(w) for w in author.split()):
                    continue
                if not _HAS_A_NAME.search(author.split()[-1]):
                    continue
                probes = {f"{author}|{year}", f"{author.split()[-1]}|{year}"}
                pmcid = next((p for p, vs in variants.items() if probes & vs), None)
                statements = by_pmcid.get(pmcid or "", [])
                dropped = rejected_by_pmcid.get(pmcid or "", [])
                reason = ""
                if pmcid is None:
                    reason = (
                        f"The prose cites '{author}, {year}' but no retrieved article "
                        f"matches that author and year, so the citation cannot be tied "
                        f"to a source in this run."
                    )
                elif pmcid in rejected_only:
                    reason = (
                        f"Every statement extracted from {pmcid} was rejected "
                        f"during validation, so the prose cites a source whose "
                        f"evidence is no longer admitted."
                    )
                elif not statements:
                    reason = (
                        f"{pmcid} was retrieved, but none of its admitted statements "
                        + ("are in the slice this rating read."
                           if used_slice else "are filed under this topic.")
                    )
                anchors.append(EvidenceAnchor(
                    rejected_statement_ids=[s.id for s in dropped],
                    topic_key=topic_key,
                    char_start=paper.start() + match.start("body"),
                    char_end=paper.end() + match.start("body"),
                    label=_citation_label(meta_by_pmcid.get(pmcid or ""), pmcid,
                                          author, year),
                    pmcid=pmcid,
                    url=source_url(meta_by_pmcid.get(pmcid or ""), pmcid),
                    statement_ids=[s.id for s in statements],
                    level="citation",
                    unresolved_reason=reason,
                ))
                if statements:
                    n_resolved += 1
                else:
                    n_unresolved += 1

        # Accession tokens, after the author-year pass. Ranges already covered by
        # an author-year anchor are skipped: "(Andersen et al. 2026, PMC13286851)"
        # is one citation, and marking it twice would give the reader two markers
        # for one source.
        taken = [(a.char_start, a.char_end) for a in anchors
                 if a.topic_key == topic_key]
        # Which parenthesis each already-placed author-year anchor sits in, so an
        # accession for the same paper in the same parenthesis can be recognised
        # as the same citation written twice.
        parens = [(m.start(), m.end()) for m in _CITATION.finditer(narrative)]

        def _paren_of(pos: int) -> tuple[int, int] | None:
            return next(((b, e) for b, e in parens if b <= pos < e), None)

        cited_in_paren = {
            (_paren_of(a.char_start), a.pmcid) for a in anchors
            if a.topic_key == topic_key and a.pmcid
        }
        for m in _ACCESSION.finditer(narrative):
            s0, s1 = m.start(), m.end()
            if any(s0 < e and b < s1 for b, e in taken):
                continue
            pmcid = (m.group("pmcid") or "").upper() or None
            pmid = m.group("pmid")
            if pmid and not pmcid:
                pmcid = next((p for p, mm in meta_by_pmcid.items()
                              if str(mm.get("pmid") or "") == pmid), None)
            meta = meta_by_pmcid.get(pmcid or "")
            statements = by_pmcid.get(pmcid or "", [])
            dropped = rejected_by_pmcid.get(pmcid or "", [])
            label = display_citation(meta, pmcid or "") if meta else ""
            reason = ""
            if not label:
                # No metadata means no author and no year, so there is nothing to
                # render in place of the accession. Showing it unchanged is the
                # honest outcome: the citation is unresolvable, not merely ugly.
                label = m.group(0).strip("()")
                reason = (f"The prose cites the accession {label} but no retrieved "
                          f"article carries it, so no author or year is available "
                          f"to render in its place.")
            elif pmcid in rejected_only:
                reason = (f"Every statement extracted from {pmcid} was rejected "
                          f"during validation, so the prose cites a source whose "
                          f"evidence is no longer admitted.")
            elif not statements:
                reason = (f"{pmcid} was retrieved, but none of its admitted "
                          f"statements " + ("are in the slice this rating read."
                                            if used_slice else
                                            "are filed under this topic."))
            redundant = bool(pmcid) and (_paren_of(s0), pmcid) in cited_in_paren
            if redundant:
                # Absorb the separator the accession was joined with, so deleting
                # "(PMC13647156; Niu et al., 2026)" leaves "(Niu et al., 2026)"
                # and not "(; Niu et al., 2026)". Trailing separator first, since
                # the accession is usually written ahead of the citation.
                after = re.match(r"\s*[;,]\s*", narrative[s1:])
                if after:
                    s1 += after.end()
                else:
                    before = re.search(r"\s*[;,]\s*$", narrative[:s0])
                    if before:
                        s0 = before.start()
            anchors.append(EvidenceAnchor(
                rejected_statement_ids=[s.id for s in dropped],
                topic_key=topic_key, char_start=s0, char_end=s1,
                label="" if redundant else label, pmcid=pmcid,
                redundant=redundant,
                url=source_url(meta, pmcid),
                statement_ids=[s.id for s in statements],
                level="accession", unresolved_reason=reason,
            ))
            if redundant:
                pass  # already counted under its author-year citation
            elif statements:
                n_resolved += 1
            else:
                n_unresolved += 1

        report[topic_key] = {
            "citations_resolved": n_resolved,
            "citations_unresolved": n_unresolved,
            "read_the_ratings_slice": used_slice,
            # So the panel can tell "this narrative makes no citations" from
            # "it makes citations none of which could be bound".
            "citations_rejected": sum(
                1 for a in anchors
                if a.topic_key == topic_key and not a.redundant
                and a.pmcid in rejected_only),
        }

    # Claim-level anchors where the rating published them, citation-level
    # everywhere else. Both are emitted for a topic that has claims: the
    # citations still have to be rendered as citations, they just stop carrying
    # the marker, because the claim they sit inside already does.
    for topic_key in keys:
        tr = (record.topic_results or {}).get(topic_key)
        claims = _claim_anchors(record, topic_key, tr)
        if not claims:
            continue
        for a in anchors:
            if a.topic_key == topic_key:
                a.marker = False
        anchors.extend(claims)
        r = report.setdefault(topic_key, {})
        r["claims_total"] = len(claims)
        r["claims_bound"] = sum(1 for a in claims if a.statement_ids)
        r["level"] = "claim"

    # Narrative order, so the renderer can walk the text once and the panel's
    # card order matches the order a reader meets the citations.
    anchors.sort(key=lambda a: (a.topic_key, a.char_start, a.char_end))
    return anchors, report


def _claim_anchors(record, topic_key: str, tr) -> list[EvidenceAnchor]:
    """One anchor per published claim, located by finding its text.

    The rating returns each claim's text copied from its own narrative, so the
    claim is placed by searching for it rather than by a character offset the
    model would have had to count. A claim whose text is not in the narrative is
    DROPPED rather than placed approximately: a marker attached to the wrong
    sentence would say the assessment rests on evidence it does not.

    A claim marked ``not_characterised`` still gets an anchor with no statements.
    It is the honest case the contract exists to surface — a framing sentence or
    an inference resting on nothing in the evidence — and the interface should
    be able to show it as such rather than leave it looking unexamined.
    """
    claims = list(getattr(tr, "narrative_claims", None) or [])
    if not claims:
        return []
    narrative = (getattr(tr, "narrative", "") or "")
    admitted = {s.id for s in (record.statements or [])
                if s.span and s.status != _REJECTED()}
    # And only within what THIS rating read. A claim naming a statement from
    # another axis would make the panel show evidence the rating never saw, so
    # the id is set aside rather than bound — the same rule the citation path
    # applies, enforced here too because a model can name any handle it likes.
    slice_ids = set((getattr(tr, "supporting_statement_ids", None) or [])
                    + (getattr(tr, "counter_statement_ids", None) or []))
    if slice_ids:
        admitted &= slice_ids
    out: list[EvidenceAnchor] = []
    cursor = 0
    for cl in claims:
        text = str((cl or {}).get("text") or "").strip()
        if not text:
            continue
        # Searched forward from the previous claim, so repeated wording lands on
        # the occurrence the narrative actually reached next.
        pos = narrative.find(text, cursor)
        if pos < 0:
            pos = narrative.find(text)
        if pos < 0:
            continue
        cursor = pos + len(text)
        ids = [i for i in (cl.get("statement_ids") or []) if i in admitted]
        out.append(EvidenceAnchor(
            topic_key=topic_key, char_start=pos, char_end=pos + len(text),
            label="", pmcid=None, url="",
            statement_ids=ids,
            rejected_statement_ids=[i for i in (cl.get("statement_ids") or [])
                                    if i not in admitted],
            level="claim", replace_span=False, marker=True,
            unresolved_reason=(
                "" if ids else
                "The rating marked this claim as resting on no statement in its "
                "evidence \u2014 a framing sentence, an inference, or a statement "
                "about what the literature does not characterise."
            ),
        ))
    return out


def _REJECTED():
    from backend.models import StatementStatus
    return StatementStatus.REJECTED


def unanchored_by_topic(record, anchors: list[EvidenceAnchor],
                        topic_keys: tuple[str, ...] | None = None,
                        ) -> dict[str, list[str]]:
    """``topic_key -> statement ids the rating read that no anchor cites``.

    Only for topics that published their own slice. A topic without one falls
    back to the whole admitted pool inside :func:`_statements_for`, and
    "everything on the axis minus what the narrative cited" is not a meaningful
    set for a reader — it would list hundreds of statements the topic never
    claimed to have used.

    The set itself is worth showing: evidence the rating counted but the prose
    never mentioned is either a gap in the write-up or a statement that carried
    no weight, and both are things an assessor should be able to see.
    """
    cited = {sid for a in anchors for sid in a.statement_ids}
    out: dict[str, list[str]] = {}
    for key, tr in (record.topic_results or {}).items():
        if topic_keys is not None and key not in topic_keys:
            continue
        slice_ids = ((getattr(tr, "supporting_statement_ids", None) or [])
                     + (getattr(tr, "counter_statement_ids", None) or []))
        if not slice_ids:
            continue
        missing = [sid for sid in dict.fromkeys(slice_ids) if sid not in cited]
        if missing:
            out[key] = missing
    return out


def evidence_cards(record, anchors: list[EvidenceAnchor],
                   extra_ids: set[str] | None = None) -> dict[str, dict]:
    """``statement_id -> card`` for every statement any anchor references."""
    wanted = ({sid for a in anchors for sid in a.statement_ids}
              | {sid for a in anchors for sid in a.rejected_statement_ids}
              | (extra_ids or set()))
    from .citations import (
        EPMC_URL, citation_index, cite, display_citation, source_url,
    )
    meta = citation_index(record)

    cards: dict[str, dict] = {}
    for s in (record.statements or []):
        if s.id not in wanted or not s.span:
            continue
        cards[s.id] = {
            "id": s.id,
            "public_id": s.public_id,
            "claim": s.claim,
            "stance": s.stance.value,
            "counter_reason": s.counter_reason,
            "stance_status": s.stance_status,
            "supports": s.supports,
            "counter": s.counter,
            "status": s.status.value,
            "consideration_key": s.consideration_key,
            "study_type": s.study_type,
            "paper_design": s.paper_design,
            "stance_basis": s.stance_basis,
            "key_start": s.key_start,
            "key_end": s.key_end,
            "gate": s.gate,
            "entailment": s.entailment,
            "pmcid": s.span.pmcid,
            "citation": (display_citation(meta.get(s.span.pmcid), s.span.pmcid)
                         or cite(record, s.span.pmcid)),
            "url": source_url(meta.get(s.span.pmcid), s.span.pmcid),
            # The Open Access full text the quote was verified against. Distinct
            # from `url`, which is the bibliographic record (PubMed where a PMID
            # exists): a reader checking a verbatim span needs the article the
            # span was taken from, not its index entry.
            "pmcid_url": EPMC_URL.format(
                digits=s.span.pmcid.replace("PMC", "")),
            "section": s.span.section_xpath,
            "paragraph_index": s.span.paragraph_index,
            "verbatim_quote": s.span.verbatim_quote,
            "scope_verdict": getattr(s, "scope_verdict", None),
            # Bank provenance. A reused statement arrives carrying a decision
            # someone already made about it on another KER, and that decision is
            # evidence about the statement but not a decision about THIS
            # relationship — so it is shown, and the controls stay open.
            "origin": getattr(s, "origin", "epmc"),
            "reused_from_ker_id": getattr(s, "reused_from_ker_id", None),
            "bank_validation_status": getattr(s, "bank_validation_status", None),
            "mechanism_similarity": getattr(s, "mechanism_similarity", None),
        }
    return cards
