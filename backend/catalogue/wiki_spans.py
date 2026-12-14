"""
NM-06: a model proposes the structure of "how measured"; a person confirms it.

The AOP-Wiki carries a free-text ``measurement-methodology`` field on a key
event. Turning that paragraph into catalogue fields — detection technology,
endpoint, test system — is work a model can draft and a person must accept.
Three rules make that safe, and each is a function here:

1. **Every proposed field is anchored.** The anchor is a NEW kind for Ponder:
   source id, the snapshot's sha256, and a character range into the snapshot's
   text. A quote that is not found verbatim at that range is refused
   (:class:`NonVerbatimQuote`), not stored with the quote trimmed to fit.
2. **A proposed row is not an exported row.** It enters with
   ``authority='ponder_llm_proposed'`` and ``status='proposed'``, and
   :func:`exportable` filters on the effective authority, which NM-10 computes
   from the row rather than reading from the column.
3. **Confirmation names a person.** :func:`confirm` takes a principal and
   refuses anything that is not authenticated and identified. An unattributed
   confirmation is indistinguishable from none.

What is NOT exercised anywhere in this module's tests: whether a real model
produces usable structure for a real wiki paragraph. ``.env`` is masked in this
sandbox, so every test drives a stub.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from backend.catalogue import methods as m
from backend.catalogue.store import add_method
from backend.store.methods_db import ensure_methods_tables

#: Whitespace is normalised before comparison, so a quote broken across lines in
#: the snapshot still matches. A CHANGED WORD still fails: this collapses runs
#: of whitespace and nothing else.
_WS = re.compile(r"\s+")


class NonVerbatimQuote(ValueError):
    """A proposed quote is not present in the text it claims to come from."""


class NotAuthenticated(PermissionError):
    """A confirmation arrived without an authenticated, identified user."""


@dataclass(frozen=True)
class WikiSpan:
    """Where a quote sits in a pinned snapshot."""
    source_id: str
    snapshot_sha256: str
    entity_kind: str
    entity_id: str
    field: str
    char_start: int
    char_end: int
    quote: str

    def as_dict(self) -> dict:
        return {
            "source_id": self.source_id, "snapshot_sha256": self.snapshot_sha256,
            "entity_kind": self.entity_kind, "entity_id": self.entity_id,
            "field": self.field, "char_start": self.char_start,
            "char_end": self.char_end, "quote": self.quote,
        }


def _normalise(text: str) -> str:
    return _WS.sub(" ", text).strip()


def anchor(text: str, quote: str, *, source_id: str, snapshot_sha256: str,
           entity_kind: str = "key_event", entity_id: str = "",
           field: str = "measurement-methodology") -> WikiSpan:
    """Locate ``quote`` in ``text`` and return its span. Raises if absent.

    The offsets returned are into ``text`` AS GIVEN, not into its normalised
    form: an offset that cannot be used to re-read the original is not an
    anchor. Normalisation is used only to find the match.
    """
    if not (quote or "").strip():
        raise NonVerbatimQuote("an empty quote anchors nothing")
    start = text.find(quote)
    if start >= 0:
        return WikiSpan(source_id, snapshot_sha256, entity_kind, str(entity_id),
                        field, start, start + len(quote), quote)
    # Second attempt: the model reflowed the whitespace. Walk the original and
    # compare the normalised forms, so the offsets stay in the original text.
    want = _normalise(quote)
    if want and want in _normalise(text):
        for begin in range(len(text)):
            if _normalise(text[begin:begin + len(quote) * 2 + 8]).startswith(want):
                end = begin
                seen = ""
                while end < len(text) and _normalise(seen) != want:
                    end += 1
                    seen = text[begin:end]
                if _normalise(seen) == want:
                    return WikiSpan(source_id, snapshot_sha256, entity_kind,
                                    str(entity_id), field, begin, end, text[begin:end])
    raise NonVerbatimQuote(
        f"the quote is not in the {field} text of {entity_kind} {entity_id}: {quote[:80]!r}")


def store_span(conn, span: WikiSpan) -> str:
    ensure_methods_tables(conn)
    span_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO wiki_span (id, source_id, snapshot_sha256, entity_kind, "
        "entity_id, field, char_start, char_end, quote, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        [span_id, span.source_id, span.snapshot_sha256, span.entity_kind,
         span.entity_id, span.field, span.char_start, span.char_end, span.quote,
         datetime.now(timezone.utc)])
    return span_id


def spans_of(conn, entity_kind: str, entity_id: str) -> list[dict]:
    ensure_methods_tables(conn)
    cols = ("id", "source_id", "snapshot_sha256", "entity_kind", "entity_id",
            "field", "char_start", "char_end", "quote")
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM wiki_span WHERE entity_kind=? AND entity_id=? "
        "ORDER BY char_start", [entity_kind, str(entity_id)]).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def verify_span(text: str, span: dict | WikiSpan) -> bool:
    """Re-read a stored span from the text and check it still says the same thing."""
    data = span.as_dict() if isinstance(span, WikiSpan) else span
    extract = text[data["char_start"]:data["char_end"]]
    return _normalise(extract) == _normalise(data["quote"])


def propose_structuring(conn, *, ke_id: str, measurement_text: str, proposal: dict,
                        source_id: str, snapshot_sha256: str, model: str,
                        prompt_id: str = "", prompt_sha256: str = "",
                        run_id: str = "") -> dict:
    """Store one model proposal for a key event's "how measured" text.

    ``proposal`` is the model's reply, already parsed: ``title``, optional
    ``detection_technology``, ``endpoint``, ``test_system``, and a ``quote``
    for each of them. Every quote is anchored first; if any fails, NOTHING is
    written. A half-stored proposal is worse than none, because the half that
    stored looks confirmed.
    """
    ensure_methods_tables(conn)
    quotes = {"title": proposal.get("quote") or "",
              **{k: v for k, v in (proposal.get("quotes") or {}).items()}}
    spans = []
    for field, quote in quotes.items():
        if not (quote or "").strip():
            continue
        spans.append((field, anchor(measurement_text, quote, source_id=source_id,
                                    snapshot_sha256=snapshot_sha256,
                                    entity_id=ke_id)))
    if not spans:
        raise NonVerbatimQuote(
            "a proposal with no quote cannot be anchored, and is refused")

    if not (proposal.get("title") or "").strip():
        raise NonVerbatimQuote("a proposal with no method name is refused")
    stored = add_method(conn, {
        "title": (proposal.get("title") or "").strip(),
        "description": (proposal.get("description") or "").strip(),
        "method_kind": proposal.get("method_kind") or "assay",
        "endpoint": (proposal.get("endpoint") or "").strip(),
        "test_system": (proposal.get("test_system") or "").strip(),
        "source_doi": proposal.get("source_doi") or "",
        "source_pmcid": proposal.get("source_pmcid") or "",
        "source_id": source_id,
        "quote": spans[0][1].quote,
        "paragraph_id": f"aopwiki:KE{ke_id}/measurement-methodology",
        "jats_sha256": "",
        "prompt_id": prompt_id,
        "prompt_sha256": prompt_sha256,
        "model": model,
        "run_id": run_id,
    })
    method_id = stored["id"]
    m.set_emod_fields(conn, method_id, {
        "detection_technology": (proposal.get("detection_technology") or "").strip(),
        "endpoint_free_text": (proposal.get("endpoint") or "").strip(),
        "endpoint_is_free_text": True,
        "authority": "ponder_llm_proposed",
        "_agent": model, "_agent_kind": "prov:SoftwareAgent",
    })
    for field, span in spans:
        store_span(conn, span)
    m.record_observation(conn, method_id, ke_id, polarity="supports",
                         relevance="unrated", status="proposed",
                         authority="ponder_llm_proposed",
                         quote=spans[0][1].quote,
                         paragraph_id=f"aopwiki:KE{ke_id}/measurement-methodology",
                         source_id=source_id)
    m.record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                        activity="extraction", agent=model,
                        agent_kind="prov:SoftwareAgent",
                        used=f"aopwiki snapshot {snapshot_sha256[:12]}",
                        note="NM-06 proposal, unconfirmed")
    return m.read_method(conn, method_id)


def confirm(conn, method_id: str, *, principal, note: str = "") -> dict:
    """A named, authenticated person confirms a proposal (NM-06).

    ``principal`` is anything carrying ``id`` and ``is_authenticated``: the API
    layer's user object, or a small stand-in in a test. Ponder's own auth module
    is not imported here, because the catalogue must not grow a dependency on
    the API package; what the catalogue requires is the PROPERTY, not the class.
    """
    user_id = getattr(principal, "id", None) or (
        principal.get("id") if isinstance(principal, dict) else None)
    authenticated = getattr(principal, "is_authenticated", None)
    if authenticated is None and isinstance(principal, dict):
        authenticated = principal.get("is_authenticated")
    if not authenticated or not (user_id or "").strip():
        raise NotAuthenticated(
            "confirming a model proposal needs an authenticated, identified user; "
            "an anonymous confirmation is indistinguishable from none")
    ensure_methods_tables(conn)
    conn.execute(
        "UPDATE catalogue_method SET authority='ponder_curated', curated_by=?, "
        "curated_at=?, curation_note=?, share_state='approved' WHERE id=?",
        [user_id, datetime.now(timezone.utc), note, method_id])
    conn.execute(
        "UPDATE method_ke_link SET status='confirmed', authority='ponder_curated', "
        "confirmed_by=?, confirmed_at=? WHERE method_id=?",
        [user_id, datetime.now(timezone.utc), method_id])
    m.record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                        activity="curation", agent=user_id, agent_kind="prov:Person",
                        note=note or "NM-06 confirmation")
    return m.read_method(conn, method_id)


def proposed_methods(conn) -> list[dict]:
    """Every row still waiting for a person."""
    ensure_methods_tables(conn)
    ids = conn.execute(
        "SELECT id FROM catalogue_method WHERE authority='ponder_llm_proposed' "
        "ORDER BY public_id").fetchall()
    return [m.read_method(conn, i[0]) for i in ids]
