"""
AOP-Wiki native content-negotiated JSON client (design §6).

Replaces the dead ``aopwiki.org/api/v1/...`` REST path with the live per-entity
JSON feeds:
  - https://aopwiki.org/relationships/{id}.json
  - https://aopwiki.org/events/{id}.json
  - https://aopwiki.org/aops/{id}.json

AOP-Wiki remains a STRUCTURE source only — its causality ratings are never read.

The JSON feeds are tolerant-parsed (key names vary across the live feed and the
VHP4Safety mirror). For ``aops_referencing`` we resolve which AOPs reference a KER
by walking the relationship's linked KEs to their AOP membership; when the native
feed cannot enumerate referencing AOPs we fall back to the VHP4Safety SPARQL
endpoint and note the snapshot lag in the methods field.

All HTTP access is injectable (``get_json``) so the client is unit-tested against
captured fixtures, not live calls.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

import httpx

from backend.models import (
    BiologicalOrganizationLevel,
    KERDetailLevel,
    KERStructure,
    KeyEventStructure,
)
from backend.models.aop import Adjacency, AopStressor, AopStructure, KeyEventRole

log = logging.getLogger(__name__)

_BASE = "https://aopwiki.org"
_SPARQL = "https://aopwiki.cloud.vhp4safety.nl/sparql/"
_AOP_PAGE = "https://aopwiki.org/aops/{aop_id}"

GetJson = Callable[[str], Any]


class AopWikiUnavailable(RuntimeError):
    """Raised when AOP-Wiki structure cannot be resolved (no snapshot, native JSON down)."""


def _default_get_json(url: str) -> Any:
    """Content-negotiated GET returning parsed JSON, or None on 404."""
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        r = client.get(url, headers={"Accept": "application/json"})
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()


# ── id helpers ──────────────────────────────────────────────────────────────────

def _num(idval: str) -> str:
    """Strip a leading 'Relationship:'/'Event:'/'Aop:' or 'KER'/'KE' prefix to the bare number."""
    s = str(idval).strip()
    for sep in (":", "/"):
        if sep in s:
            s = s.split(sep)[-1]
    for pre in ("Relationship", "Event", "Aop", "AOP", "KER", "KE"):
        if s.upper().startswith(pre.upper()):
            tail = s[len(pre):].lstrip(" -_")
            if tail.isdigit():
                return tail
    return s


def _first(d: dict, *keys: str, default: Any = None) -> Any:
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return default


# ── entity fetchers ──────────────────────────────────────────────────────────────

def fetch_relationship_json(ker_id: str, get_json: GetJson | None = None) -> dict | None:
    get_json = get_json or _default_get_json
    return get_json(f"{_BASE}/relationships/{_num(ker_id)}.json")


def fetch_event_json(ke_id: str, get_json: GetJson | None = None) -> dict | None:
    get_json = get_json or _default_get_json
    return get_json(f"{_BASE}/events/{_num(ke_id)}.json")


def fetch_aop_json(aop_id: str, get_json: GetJson | None = None) -> dict | None:
    get_json = get_json or _default_get_json
    return get_json(f"{_BASE}/aops/{_num(aop_id)}.json")


# ── mappers (structure only) ─────────────────────────────────────────────────────

def ker_from_native_json(ker_id: str, data: dict) -> KERStructure:
    up = _first(data, "upstream_id", "upstream_event_id")
    dn = _first(data, "downstream_id", "downstream_event_id")
    # nested event objects
    if up is None:
        ev = _first(data, "upstream_event", "key_event_upstream", default={})
        if isinstance(ev, dict):
            up = _first(ev, "id", "event_id")
    if dn is None:
        ev = _first(data, "downstream_event", "key_event_downstream", default={})
        if isinstance(ev, dict):
            dn = _first(ev, "id", "event_id")
    detail = _first(data, "adjacency", "detail_level")
    try:
        detail_level = KERDetailLevel(detail) if detail else KERDetailLevel.HYPOTHETICAL
    except ValueError:
        detail_level = KERDetailLevel.HYPOTHETICAL
    return KERStructure(
        id=str(ker_id),
        upstream_ke_id=str(up) if up is not None else "",
        downstream_ke_id=str(dn) if dn is not None else "",
        detail_level=detail_level,
        description=_first(data, "description", "title"),
        aop_wiki_snapshot_version="native-json",
    )


def level_from_native_json(data: dict) -> BiologicalOrganizationLevel | None:
    """The key event's biological level, mapped onto the XSD enumeration.

    The level was not read on this path at all, so a live-first load silently
    produced key events with no level — and an AOP whose levels are missing
    cannot be laid out, cannot say whether a relationship crosses levels, and
    cannot carry the level annotation into its exports. A value the enumeration
    does not contain is logged and dropped rather than coerced.
    """
    raw = _first(data, "biological_organization_level", "level_of_biological_organization",
                 "biological_organisation_level", "level")
    if raw in (None, ""):
        return None
    text = str(raw).strip()
    try:
        return BiologicalOrganizationLevel(text)
    except ValueError:
        # Case and spacing vary across the feed and the VHP4Safety mirror.
        for member in BiologicalOrganizationLevel:
            if member.value.lower() == text.lower():
                return member
        log.warning("AOP-Wiki native feed gave biological level %r, which is not a "
                    "value of the XSD enumeration — left unset.", text)
        return None


def ke_from_native_json(ke_id: str, data: dict) -> KeyEventStructure:
    title = _first(data, "title", "name", default="")
    return KeyEventStructure(
        id=str(ke_id),
        title=title,
        short_name=(_first(data, "short_name", default=title) or "")[:80],
        biological_organization_level=level_from_native_json(data),
        description=_first(data, "description", default="") or "",
        aop_wiki_snapshot_version="native-json",
    )


def _aop_ids_from_event(data: dict) -> list[str]:
    """Extract referenced AOP ids from an event JSON feed (tolerant)."""
    out: list[str] = []
    aops = _first(data, "aops", "aop_ids", "aop", default=[])
    if isinstance(aops, dict):
        aops = [aops]
    if isinstance(aops, list):
        for a in aops:
            if isinstance(a, dict):
                aid = _first(a, "id", "aop_id")
                if aid is not None:
                    out.append(str(aid))
            elif a is not None:
                out.append(str(a))
    return out


def _aop_ids_from_relationship(data: dict) -> list[str]:
    """Extract referenced AOP ids from a relationship JSON feed (tolerant).

    The relationship feed uses different key names than the event feed:
    ``aop_relationships`` is the canonical key in the live AOP-Wiki API.
    Falls back to ``_aop_ids_from_event`` for overlap with shared key names.
    """
    out: list[str] = list(_aop_ids_from_event(data))
    # relationship-specific: "aop_relationships": [{"aop_id": "123", ...}]
    aop_rels = _first(data, "aop_relationships", "key_event_relationships", default=[])
    if isinstance(aop_rels, dict):
        aop_rels = [aop_rels]
    if isinstance(aop_rels, list):
        for r in aop_rels:
            if isinstance(r, dict):
                aid = _first(r, "aop_id", "aop", "id")
                if aid is not None:
                    # nested {"id": ...} within aop_id field
                    if isinstance(aid, dict):
                        aid = _first(aid, "id")
                    if aid is not None:
                        out.append(str(aid))
    return list(dict.fromkeys(out))


def _linked_ke_ids(rel: dict) -> list[str]:
    ids: list[str] = []
    for direct in ("upstream_id", "downstream_id", "upstream_event_id", "downstream_event_id"):
        v = rel.get(direct)
        if v not in (None, ""):
            ids.append(str(v))
    for nested in ("upstream_event", "downstream_event", "key_event_upstream", "key_event_downstream"):
        ev = rel.get(nested)
        if isinstance(ev, dict):
            v = _first(ev, "id", "event_id")
            if v is not None:
                ids.append(str(v))
    return list(dict.fromkeys(ids))


# ── aops_referencing resolution (design §6) ──────────────────────────────────────

def resolve_referencing_aops(
    ker_id: str,
    get_json: GetJson | None = None,
    sparql_query: Callable[[str], list[dict]] | None = None,
) -> tuple[list[dict], str]:
    """
    Resolve which AOPs reference this KER.

    Returns ``(rows, methods_note)`` where each row is
    ``{"aop_id": "...", "title": "...", "url": "https://aopwiki.org/aops/<id>"}``.

    Preference order (design §6):
      1. native per-page JSON — walk the relationship's linked KEs to their AOP
         membership, then resolve each AOP's title;
      2. VHP4Safety SPARQL fallback (snapshot-lagged) — noted in the methods.
    """
    get_json = get_json or _default_get_json
    notes: list[str] = []

    aop_ids: set[str] = set()
    try:
        rel = fetch_relationship_json(ker_id, get_json)
        if rel:
            # direct AOP membership on the relationship, if the feed provides it
            # uses _aop_ids_from_relationship to handle aop_relationships key name
            for aid in _aop_ids_from_relationship(rel):
                aop_ids.add(_num(aid))
            for ke_id in _linked_ke_ids(rel):
                ev = fetch_event_json(ke_id, get_json)
                if ev:
                    for aid in _aop_ids_from_event(ev):
                        aop_ids.add(_num(aid))
            notes.append("native AOP-Wiki JSON (live)")
    except Exception as exc:  # noqa: BLE001
        log.warning("native AOP enumeration failed for KER %s: %s", ker_id, exc)

    # SPARQL fallback when native could not enumerate.
    if not aop_ids and sparql_query is not None:
        try:
            rows = sparql_query(ker_id)
            for r in rows:
                if r.get("aop_id"):
                    aop_ids.add(_num(r["aop_id"]))
            notes.append("VHP4Safety SPARQL fallback (snapshot-lagged — may trail the live wiki)")
        except Exception as exc:  # noqa: BLE001
            log.warning("SPARQL fallback failed for KER %s: %s", ker_id, exc)

    rows: list[dict] = []
    for aid in sorted(aop_ids, key=lambda x: (len(x), x)):
        title = ""
        # Structural AOP fields (NOT causality ratings like Weight-of-Evidence or Quantitative Understanding)
        adjacency = "—"
        point_of_contact = "—"
        wiki_license = "—"
        oecd_status = "—"
        try:
            aop = fetch_aop_json(aid, get_json)
            if aop:
                title = _first(aop, "title", "short_name", "name", default="") or ""
                # Extract structural fields; tolerant parsing with "—" fallback for missing data
                adjacency = _first(aop, "adjacency", "detail_level", default="—") or "—"
                point_of_contact = _first(
                    aop, "corresponding_author", "point_of_contact", "poc", "contact",
                    default="—") or "—"
                # The live AOP feed exposes neither a licence nor an author status
                # (keys are: aop_aos, aop_kes, aop_mies, aop_stressors,
                # corresponding_author, created_at, id, relationships, short_name,
                # title, updated_at), so this stays "—" on the native path.
                wiki_license = _first(aop, "wiki_license", "license", default="—") or "—"
                oecd_status = _first(aop, "oecd_status", "oecd_project", "status", default="—") or "—"
        except Exception as exc:  # noqa: BLE001
            log.debug("AOP metadata lookup failed for %s: %s", aid, exc)
        rows.append({
            "aop_id": aid,
            "title": title,
            "url": _AOP_PAGE.format(aop_id=aid),
            "adjacency": adjacency,
            "point_of_contact": point_of_contact,
            "wiki_license": wiki_license,
            "author_status": wiki_license,  # deprecated alias; prefer wiki_license
            "oecd_status": oecd_status,
        })

    method = "AOPs referencing this KER resolved via " + (" → ".join(notes) if notes else
             "no source available (AOP-Wiki unreachable)")
    return rows, method


# ── AOP structure (roadmap A-01 / A-09) ──────────────────────────────────

class AdjacencyMissing(ValueError):
    """The AOP does not state a relationship's adjacency.

    Raised rather than defaulted. The XSD makes ``adjacency`` mandatory on every
    ``aop/key-event-relationships/relationship`` and gives it no default, and
    guessing ``adjacent`` would assert a topology the data does not support — a
    non-adjacent relationship presented as adjacent claims a direct causal step
    that nobody authored.
    """

    def __init__(self, aop_id: str, ker_id: str) -> None:
        self.aop_id, self.ker_id = str(aop_id), str(ker_id)
        super().__init__(
            f"AOP {self.aop_id} lists relationship {self.ker_id} without an "
            f"adjacency value. Adjacency is mandatory per relationship in the "
            f"AOP-Wiki schema and is not defaulted: load an AOP-Wiki snapshot "
            f"that carries it, or correct the source record.")


def _adjacency(raw, aop_id: str, ker_id: str) -> Adjacency:
    text = str(raw or "").strip().lower().replace("_", "-").replace(" ", "-")
    if text in ("adjacent",):
        return Adjacency.ADJACENT
    if text in ("non-adjacent", "nonadjacent"):
        return Adjacency.NON_ADJACENT
    raise AdjacencyMissing(aop_id, ker_id)


def aop_from_native_json(aop_id: str, data: dict) -> AopStructure:
    """Map the native AOP feed onto :class:`AopStructure`. Structure only.

    AOP-Wiki's own confidence values are never read: the relationship objects in
    the feed carry ``weight_of_evidence`` and ``quantitative_understanding``
    alongside ``adjacency``, and only ``adjacency`` is taken.
    """
    def _event_ids(key: str, role: KeyEventRole) -> list[tuple[str, KeyEventRole]]:
        out: list[tuple[str, KeyEventRole]] = []
        raw = _first(data, key, default=[]) or []
        if isinstance(raw, dict):
            raw = [raw]
        for item in raw:
            if isinstance(item, dict):
                val = _first(item, "event_id", "id", "key_event_id")
            else:
                val = item
            if val not in (None, ""):
                out.append((_num(val), role))
        return out

    kes = (_event_ids("aop_mies", KeyEventRole.MIE)
           + _event_ids("aop_kes", KeyEventRole.KE)
           + _event_ids("aop_aos", KeyEventRole.AO))

    rels: list[tuple[str, Adjacency]] = []
    raw_rels = _first(data, "relationships", "aop_relationships", default=[]) or []
    if isinstance(raw_rels, dict):
        raw_rels = [raw_rels]
    for item in raw_rels:
        if isinstance(item, dict):
            rid = _first(item, "relationship_id", "id", "ker_id")
            adj = _first(item, "adjacency", "adjacency_type")
        else:
            rid, adj = item, None
        if rid in (None, ""):
            continue
        rels.append((_num(rid), _adjacency(adj, aop_id, _num(rid))))

    stressors: list[AopStressor] = []
    raw_str = _first(data, "aop_stressors", "stressors", default=[]) or []
    if isinstance(raw_str, dict):
        raw_str = [raw_str]
    for item in raw_str:
        if isinstance(item, dict):
            stressors.append(AopStressor(
                id=str(_first(item, "stressor_id", "id", default="") or ""),
                name=str(_first(item, "name", "title", default="") or ""),
                description=str(_first(item, "description", default="") or ""),
            ))
        elif item:
            stressors.append(AopStressor(name=str(item)))

    return AopStructure(
        aop_id=_num(aop_id),
        title=str(_first(data, "title", "name", default="") or ""),
        short_name=str(_first(data, "short_name", default="") or ""),
        abstract=str(_first(data, "abstract", "summary", default="") or ""),
        background=str(_first(data, "background", default="") or ""),
        status={
            "oecd_status": str(_first(data, "oecd_status", default="") or ""),
            "saaop_status": str(_first(data, "saaop_status", default="") or ""),
            "wiki_development_status": str(
                _first(data, "wiki_status", "development_stage", default="") or ""),
        },
        oecd_project=str(_first(data, "oecd_project", default="") or ""),
        key_event_ids=kes,
        relationships=rels,
        stressors=stressors,
        snapshot_version="native-json",
        source="native-json",
    )
