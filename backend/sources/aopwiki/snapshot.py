"""
AOP-Wiki KER ingestion.
Primary:  local XML dump (snapshot-pinned, reproducible).
Fallback: AOP-Wiki REST API (vhp4safety Swagger service).
AOP-Wiki is a STRUCTURE source only — never read its causality ratings.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterator

from lxml import etree
from tenacity import retry, stop_after_attempt, wait_exponential

from backend.models import (
    ApplicabilityRecord,
    BiologicalOrganizationLevel,
    BiologicalTermRef,
    ConfidenceLevel,
    KERDetailLevel,
    KERStructure,
    KeyEventStructure,
    LifeStageApplicability,
    QuantitativeUnderstanding,
    SexApplicability,
    TaxonomyApplicability,
    WeightOfEvidence,
)
from backend.models.aop import Adjacency, AopStressor, AopStructure, KeyEventRole
from backend.sources.source_ref import SourceKind, SourceRef, WikiStatus

# Re-exported here so every caller resolving an AOP imports its failure
# modes from one place.
from .native_json import AdjacencyMissing
from .structure_only import strip_to_structure

log = logging.getLogger(__name__)


def _read_release_meta(path: Path) -> dict:
    """The ``.meta.json`` sidecar the downloader writes beside a snapshot.

    Holds the quarterly release date, the source URL, the digest recorded at
    download time and the retrieval timestamp. Read here rather than imported
    from ``backend.api.settings_mgr`` so ingestion does not depend on the API
    layer, and so a snapshot opened from any path finds its own sidecar.
    """
    for candidate in (path.with_suffix(path.suffix + ".meta.json"),
                      path.with_suffix(".meta.json")):
        try:
            if candidate.exists():
                data = json.loads(candidate.read_text())
                return data if isinstance(data, dict) else {}
        except Exception as exc:  # noqa: BLE001 — provenance is never fatal
            log.warning("Could not read snapshot meta %s: %s", candidate, exc)
    return {}

NS = "http://www.aopkb.org/aop-xml"
_NS = {"a": NS}

# Process-wide handle to the currently-loaded snapshot, set by the API on startup
# (and on re-download). Lets structural lookups (e.g. AOPs-referencing) use the
# authoritative in-memory snapshot without threading it through every call.
_ACTIVE_SNAPSHOT: "AopWikiSnapshot | None" = None


def set_active_snapshot(snap: "AopWikiSnapshot | None") -> None:
    global _ACTIVE_SNAPSHOT
    _ACTIVE_SNAPSHOT = snap


def get_active_snapshot() -> "AopWikiSnapshot | None":
    return _ACTIVE_SNAPSHOT

# Native content-negotiated JSON feeds (the old /api/v1/ REST path is dead — §6).
# Resolution now uses backend.sources.aopwiki.native_json.


class AopWikiSnapshot:
    """Parsed in-memory view of an AOP-Wiki XML dump."""

    def __init__(self, path: Path) -> None:
        self.path = path
        #: Full sha256 of the file. ``version`` keeps the 12-character content
        #: id every existing row and renderer already quotes; the full digest
        #: is what the snapshot register and every ``SourceRef`` carry, because
        #: a 12-character prefix identifies a file but does not verify it.
        self.sha256 = self._compute_sha256(path)
        self.version = self.sha256[:12]
        self.release_meta = _read_release_meta(path)
        self.loaded_at = datetime.now(UTC)
        log.info("Loading AOP-Wiki snapshot from %s (version=%s)", path, self.version)
        self._tree = etree.parse(str(path))
        self._root = self._tree.getroot()
        # Detect whether the file uses the expected namespace
        self._ns = _NS if self._root.tag.startswith("{") else {"a": ""}
        self._ke_guid_map:  dict[str, str] = {}  # aop-wiki-id → guid
        self._ker_guid_map: dict[str, str] = {}
        self._ke_num_map:   dict[str, str] = {}  # guid → aop-wiki-id (inverse)
        self._ker_num_map:  dict[str, str] = {}
        self._aop_guid_map: dict[str, str] = {}  # aop-wiki-id → guid
        self._aop_num_map:  dict[str, str] = {}  # guid → aop-wiki-id (inverse)
        # <taxonomy> vocabulary: guid → (name, source-id, source). Applicability
        # entries reference taxa by GUID only, so without this map the authored
        # taxonomic domain cannot be displayed or compared by name.
        self._taxonomy_map: dict[str, tuple[str | None, str | None, str | None]] = {}
        self._build_id_maps()
        self._build_taxonomy_map()
        # KE search index, built on first use: (ke numeric id, title, short name,
        # organ, cell, level). Without it the question "does this key event already
        # exist in AOP-Wiki?" cannot be asked at all, and a re-typed key event
        # silently becomes a second entity whose relationship can never be compared
        # with the authored one.
        self._ke_index: list[dict] | None = None
        # (upstream guid, downstream guid) → KER numeric id, built on first use.
        self._ker_endpoint_index: dict[tuple[str, str], str] | None = None

    def _build_id_maps(self) -> None:
        """Build numeric-ID → GUID maps from <key-event-reference> and
        <key-event-relationship-reference> elements (which carry aop-wiki-id)."""
        ns = self._ns
        for ref in self._root.iter():
            tag = ref.tag.split("}")[-1] if "}" in ref.tag else ref.tag
            aop_id = ref.get("aop-wiki-id")
            guid   = ref.get("id")
            if not aop_id or not guid:
                continue
            if tag == "key-event-reference":
                self._ke_guid_map[aop_id] = guid
                self._ke_num_map[guid] = aop_id
            elif tag in ("key-event-relationship-reference", "ker-reference"):
                self._ker_guid_map[aop_id] = guid
                self._ker_num_map[guid] = aop_id
            elif tag == "aop-reference":
                self._aop_guid_map[aop_id] = guid
                self._aop_num_map[guid] = aop_id

        log.info(
            "AOP-Wiki ID maps built: %d KEs, %d KERs",
            len(self._ke_guid_map), len(self._ker_guid_map),
        )

    def _build_taxonomy_map(self) -> None:
        """Index the snapshot's <taxonomy> vocabulary by GUID."""
        ns = self._ns
        for tx in self._root.iter():
            tag = tx.tag.split("}")[-1] if "}" in tx.tag else tx.tag
            if tag != "taxonomy":
                continue
            guid = tx.get("id")
            if not guid:
                continue  # applicability <taxonomy> entries carry taxonomy-id, not id
            self._taxonomy_map[guid] = (
                _text(tx, "name", ns=bool(ns.get("a"))),
                _text(tx, "source-id", ns=bool(ns.get("a"))),
                _text(tx, "source", ns=bool(ns.get("a"))),
            )
        log.info("AOP-Wiki taxonomy vocabulary indexed: %d terms", len(self._taxonomy_map))

    @staticmethod
    def _compute_sha256(path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def source_ref(self, **kw) -> SourceRef:
        """The provenance block every structure read from this file carries."""
        return SourceRef.from_snapshot(self, **kw)

    def entity_counts(self) -> dict[str, int]:
        """What this file holds, for the snapshot register (NA-20)."""
        return {"key_events": len(self._ke_guid_map),
                "relationships": len(self._ker_guid_map),
                "aops": len(self._aop_guid_map)}

    def find_ker(self, ker_id: str) -> etree._Element | None:
        guid = self._ker_guid_map.get(ker_id)
        if guid:
            el = self._root.find(f'.//a:key-event-relationship[@id="{guid}"]', _NS)
            if el is not None:
                return el
        # Direct numeric id fallback (in case some exports use numeric id directly)
        return self._root.find(f'.//a:key-event-relationship[@id="{ker_id}"]', _NS)

    def find_ke(self, ke_id: str) -> etree._Element | None:
        guid = self._ke_guid_map.get(ke_id)
        if guid:
            el = self._root.find(f'.//a:key-event[@id="{guid}"]', _NS)
            if el is not None:
                return el
        return self._root.find(f'.//a:key-event[@id="{ke_id}"]', _NS)

    def find_aop(self, aop_id: str) -> etree._Element | None:
        guid = self._aop_guid_map.get(str(aop_id))
        if guid:
            el = self._root.find(f'.//a:aop[@id="{guid}"]', _NS)
            if el is not None:
                return el
        return self._root.find(f'.//a:aop[@id="{aop_id}"]', _NS)

    def aop_structure(self, aop_id: str) -> AopStructure | None:
        """One AOP's structure, read from the snapshot. STRUCTURE ONLY.

        The <relationship> elements inside an AOP carry three children:
        ``adjacency``, ``quantitative-understanding-value`` and ``evidence``.
        Only ``adjacency`` is read. The other two are AOP-Wiki's own confidence
        ratings, and the project holds it as an invariant that those never enter
        the assessment path — they may exist only in a separate quarantined path
        used for benchmarking.
        """
        el = self.find_aop(aop_id)
        if el is None:
            return None
        return _parse_aop(el, self, str(aop_id))

    def _build_ke_index(self) -> list[dict]:
        """Index every key event in the snapshot by its searchable text."""
        ns_on = bool(self._ns.get("a"))
        index: list[dict] = []
        for el in self._root.iter():
            tag = el.tag.split("}")[-1] if "}" in el.tag else el.tag
            if tag != "key-event":
                continue
            guid = el.get("id") or ""
            title = _text(el, "title", ns=ns_on) or ""
            short = _text(el, "short-name", ns=ns_on) or ""
            if not (title or short):
                continue
            organ = _parse_biological_term(el, "organ-term")
            cell = _parse_biological_term(el, "cell-term")
            index.append({
                "guid": guid,
                "aop_wiki_id": self._ke_num_map.get(guid),
                "title": title,
                "short_name": short,
                "biological_organization_level": _text(el, "biological-organization-level", ns=ns_on),
                "organ_term": organ.name if organ else None,
                "cell_term": cell.name if cell else None,
            })
        log.info("AOP-Wiki key-event search index built: %d events", len(index))
        return index

    def ke_index(self) -> list[dict]:
        if self._ke_index is None:
            self._ke_index = self._build_ke_index()
        return self._ke_index

    def ke_summary(self, ke_id: str) -> dict | None:
        """``{"title", "level"}`` of the key event with this AOP-Wiki number, or ``None``.

        STRUCTURE ONLY: the title and the biological level, nothing else.
        """
        guid = self._ke_guid_map.get(str(ke_id))
        if not guid:
            return None
        for entry in self.ke_index():
            if entry["guid"] == guid:
                return {"title": entry["title"] or entry["short_name"],
                        "level": entry["biological_organization_level"] or ""}
        return None

    def search_kes(self, query: str, limit: int = 12) -> list[dict]:
        """
        Key events whose title or short name matches *query*, best first.

        Scoring is deterministic and explainable rather than clever: an exact
        match, then a containment match, then token overlap combined with a
        sequence ratio. A reviewer has to be able to see why a candidate was
        offered, because accepting one of these replaces what they typed.
        """
        from difflib import SequenceMatcher

        q = " ".join((query or "").lower().split())
        if len(q) < 3:
            return []
        q_tokens = {t for t in q.replace("/", " ").replace(",", " ").split() if len(t) > 2}
        scored: list[tuple[float, str, dict]] = []
        for entry in self.ke_index():
            best = 0.0
            reason = ""
            for field, label in ((entry["title"], "title"), (entry["short_name"], "short name")):
                text = " ".join((field or "").lower().split())
                if not text:
                    continue
                if text == q:
                    score, why = 1.0, f"exact {label} match"
                elif q in text or text in q:
                    score, why = 0.9, f"{label} contains the text entered"
                else:
                    tokens = {t for t in text.replace("/", " ").replace(",", " ").split() if len(t) > 2}
                    overlap = len(q_tokens & tokens) / len(q_tokens) if q_tokens else 0.0
                    ratio = SequenceMatcher(None, q, text).ratio()
                    score = 0.6 * overlap + 0.4 * ratio
                    shared = sorted(q_tokens & tokens)
                    why = (f"shares {len(shared)} term(s) with the {label}: " + ", ".join(shared[:4])
                           if shared else f"{label} is textually similar")
                if score > best:
                    best, reason = score, why
            if best >= 0.34:
                scored.append((best, reason, entry))
        scored.sort(key=lambda x: (-x[0], x[2]["title"]))
        return [
            {**entry, "score": round(score, 3), "match_reason": reason}
            for score, reason, entry in scored[:limit]
        ]

    def _build_ker_endpoint_index(self) -> dict[tuple[str, str], str]:
        """Index the snapshot's relationships by their two endpoints."""
        ns_on = bool(self._ns.get("a"))
        index: dict[tuple[str, str], str] = {}
        for el in self._root.iter():
            tag = el.tag.split("}")[-1] if "}" in el.tag else el.tag
            if tag != "key-event-relationship":
                continue
            guid = el.get("id") or ""
            title_el = el.find("a:title", _NS) if ns_on else el.find("title")
            up = _text(title_el, "upstream-id", ns=ns_on)
            dn = _text(title_el, "downstream-id", ns=ns_on)
            numeric = self._ker_num_map.get(guid)
            if up and dn and numeric:
                index[(up, dn)] = numeric
        log.info("AOP-Wiki relationship endpoint index built: %d relationships", len(index))
        return index

    def find_ker_by_endpoints(self, upstream_ke_id: str, downstream_ke_id: str) -> dict | None:
        """
        The relationship AOP-Wiki already holds between two key events, if any.

        Accepts either numeric AOP-Wiki ids or GUIDs for the endpoints. The
        reverse pairing is reported too, flagged as reversed: a relationship is
        directional, so the reverse is NOT the same relationship, but a user who
        has entered the pair the other way round needs to be told it exists rather
        than left to create a duplicate.
        """
        if self._ker_endpoint_index is None:
            self._ker_endpoint_index = self._build_ker_endpoint_index()
        up_guid = self._ke_guid_map.get(upstream_ke_id, upstream_ke_id)
        dn_guid = self._ke_guid_map.get(downstream_ke_id, downstream_ke_id)
        forward = self._ker_endpoint_index.get((up_guid, dn_guid))
        if forward:
            return {"ker_id": forward, "reversed": False}
        backward = self._ker_endpoint_index.get((dn_guid, up_guid))
        if backward:
            return {"ker_id": backward, "reversed": True}
        return None

    def iter_kers(self) -> Iterator[etree._Element]:
        yield from self._root.findall("a:key-event-relationship", _NS)

    def aops_referencing_ker(self, ker_id: str) -> list[dict]:
        """Return the AOPs whose key-event-relationship list includes *ker_id*.

        STRUCTURE ONLY — never reads AOP-Wiki causality ratings (Weight-of-Evidence,
        Quantitative Understanding). Each row:
        ``{aop_id, title, url, adjacency, author_status, oecd_status}`` where
        ``adjacency`` is this KER's adjacency *within that AOP*.
        """
        guid = self._ker_guid_map.get(str(ker_id))
        if guid is None:
            # input may already be a GUID
            guid = str(ker_id) if "-" in str(ker_id) else None
        if guid is None:
            return []
        aops = self._root.findall("a:aop", _NS) or self._root.findall("aop")
        rows: list[dict] = []
        for aop in aops:
            rel = aop.find(f'.//a:relationship[@id="{guid}"]', _NS)
            if rel is None:
                rel = aop.find(f'.//relationship[@id="{guid}"]')
            if rel is None:
                continue
            aop_guid = aop.get("id") or ""
            aop_num = self._aop_num_map.get(aop_guid, "")
            status = aop.find("a:status", _NS)
            rows.append({
                "aop_id": aop_num or aop_guid,
                "title": _text(aop, "title") or "",
                "url": f"https://aopwiki.org/aops/{aop_num}" if aop_num else f"https://aopwiki.org/aops/{aop_guid}",
                "adjacency": _text(rel, "adjacency") or "—",
                # The XML <status> block carries ONLY wiki-license and oecd-status
                # (schema/aop-wiki.xsd). The AOP-Wiki page's "Author Status" column
                # ("Open for citation & comment") is NOT in the export, so it cannot
                # be populated from the snapshot — this is the licence, labelled as such.
                "wiki_license": (_text(status, "wiki-license") if status is not None else None) or "—",
                # Deprecated alias kept so existing consumers keep rendering; prefer
                # wiki_license. Do not add new readers of this key.
                "author_status": (_text(status, "wiki-license") if status is not None else None) or "—",
                "oecd_status": (_text(status, "oecd-status") if status is not None else None) or "—",
            })
        rows.sort(key=lambda r: (not str(r["aop_id"]).isdigit(), int(r["aop_id"]) if str(r["aop_id"]).isdigit() else 0, str(r["aop_id"])))
        return rows

    def aops_containing_ke(self, ke_id: str) -> list[dict]:
        """The AOPs that include key event *ke_id*, with its role in each.

        STRUCTURE ONLY, mirroring :meth:`aops_referencing_ker`. Each row is
        ``{aop_id, title, url, role}`` with ``role`` one of ``MIE`` / ``KE`` / ``AO``.
        """
        guid = self._ke_guid_map.get(str(ke_id))
        if guid is None:
            guid = str(ke_id) if "-" in str(ke_id) else None
        if guid is None:
            return []
        rows: list[dict] = []
        for aop in self._root.findall("a:aop", _NS):
            role = next((r for r, path in (
                ("MIE", "a:molecular-initiating-event"),
                ("AO", "a:adverse-outcome"),
                ("KE", "a:key-events/a:key-event"),
            ) if any(e.get("key-event-id") == guid for e in aop.findall(path, _NS))), None)
            if role is None:
                continue
            aop_num = self._aop_num_map.get(aop.get("id") or "", "")
            rows.append({
                "aop_id": aop_num or aop.get("id") or "",
                "title": _text(aop, "title") or "",
                "url": f"https://aopwiki.org/aops/{aop_num or aop.get('id') or ''}",
                "role": role,
                "status": _text(aop.find("a:status", _NS), "oecd-status") or "",
            })
        rows.sort(key=lambda r: (not str(r["aop_id"]).isdigit(),
                                 int(r["aop_id"]) if str(r["aop_id"]).isdigit() else 0))
        return rows


def _text(el: etree._Element | None, tag: str, ns: bool = True) -> str | None:
    if el is None:
        return None
    tag_q = f"a:{tag}" if ns else tag
    child = el.find(tag_q, _NS)
    return child.text.strip() if child is not None and child.text else None


def _parse_applicability(
    el: etree._Element | None,
    taxonomy_map: dict[str, tuple[str | None, str | None, str | None]] | None = None,
) -> ApplicabilityRecord | None:
    if el is None:
        return None
    app_el = el.find("a:applicability", _NS)
    if app_el is None:
        return None
    r = ApplicabilityRecord()
    for s in app_el.findall("a:sex", _NS):
        ev = s.find("a:evidence", _NS)
        sv = s.find("a:sex", _NS)
        if sv is not None and sv.text:
            r.sex.append(SexApplicability(
                evidence=ConfidenceLevel(ev.text.strip()) if ev is not None and ev.text else ConfidenceLevel.NOT_SPECIFIED,
                sex=sv.text.strip(),
            ))
    for ls in app_el.findall("a:life-stage", _NS):
        ev = ls.find("a:evidence", _NS)
        lv = ls.find("a:life-stage", _NS)
        if lv is not None and lv.text:
            r.life_stage.append(LifeStageApplicability(
                evidence=ConfidenceLevel(ev.text.strip()) if ev is not None and ev.text else ConfidenceLevel.NOT_SPECIFIED,
                life_stage=lv.text.strip(),
            ))
    for tx in app_el.findall("a:taxonomy", _NS):
        ev = tx.find("a:evidence", _NS)
        tid = tx.get("taxonomy-id")
        if tid:
            name, src_id, src = (taxonomy_map or {}).get(tid, (None, None, None))
            r.taxonomy.append(TaxonomyApplicability(
                evidence=ConfidenceLevel(ev.text.strip()) if ev is not None and ev.text else ConfidenceLevel.NOT_SPECIFIED,
                taxonomy_id=tid,
                taxonomy_name=name,
                taxonomy_source_id=src_id,
                taxonomy_source=src,
            ))
    return r


def _parse_biological_term(el: etree._Element | None, tag: str) -> BiologicalTermRef | None:
    if el is None:
        return None
    child = el.find(f"a:{tag}", _NS)
    if child is None:
        return None
    name_el = child.find("a:name", _NS)
    if name_el is None or not name_el.text:
        return None
    return BiologicalTermRef(
        source_id=_text(child, "source-id"),
        source=_text(child, "source"),
        name=name_el.text.strip(),
        synonym=_text(child, "synonym"),
    )


def _vocab_name(root: etree._Element, tag: str, guid: str) -> str:
    """The name of a document-level vocabulary term (object / process / action)."""
    if not guid:
        return ""
    term = root.find(f'a:{tag}[@id="{guid}"]', _NS)
    return (_text(term, "name") or "") if term is not None else ""


def _parse_ke_extras(el: etree._Element) -> dict:
    """Components, stressors, references and associated tests of one key event.

    Reuses the NA-08 readers; only the GUID-to-name lookups are added here.
    """
    from . import dropped_fields as _df
    root = el.getroottree().getroot()
    components = [
        {"object": _vocab_name(root, "biological-object", ev["object_id"]),
         "process": _vocab_name(root, "biological-process", ev["process_id"]),
         "action": _vocab_name(root, "biological-action", ev["action_id"])}
        for ev in _df.ke_biological_events(el)
    ]
    stressors = []
    holder = el.find("a:key-event-stressors", _NS)
    for st in (holder.findall("a:key-event-stressor", _NS) if holder is not None else []):
        sid = st.get("stressor-id") or ""
        src = root.find(f'a:stressor[@id="{sid}"]', _NS) if sid else None
        stressors.append({"id": sid, "name": (_text(src, "name") or "") if src is not None else ""})
    return {
        "components": components,
        "stressors": stressors,
        "references": _df.ke_references(el) or None,
        "associated_tests": _df.ke_associated_tests(el) or None,
    }


def _parse_ke(
    el: etree._Element, snapshot_version: str,
    taxonomy_map: dict[str, tuple[str | None, str | None, str | None]] | None = None,
    source_ref: SourceRef | None = None,
) -> KeyEventStructure:
    ke_id = el.get("id", "")
    bol_text = _text(el, "biological-organization-level")
    bol = None
    if bol_text:
        try:
            bol = BiologicalOrganizationLevel(bol_text)
        except ValueError:
            pass

    return KeyEventStructure(
        id=ke_id,
        title=_text(el, "title") or "",
        short_name=_text(el, "short-name") or "",
        biological_organization_level=bol,
        description=_text(el, "description") or "",
        measurement_methodology=_text(el, "measurement-methodology"),
        evidence_supporting_taxonomic_applicability=_text(el, "evidence-supporting-taxonomic-applicability"),
        organ_term=_parse_biological_term(el, "organ-term"),
        cell_term=_parse_biological_term(el, "cell-term"),
        applicability=_parse_applicability(el, taxonomy_map),
        **_parse_ke_extras(el),
        source=_text(el, "source"),
        source_internal_id=_text(el, "source-internal-id"),
        uri=_text(el, "uri"),
        source_ref=source_ref,
        aop_wiki_snapshot_version=snapshot_version,
    )


def _parse_ker(
    el: etree._Element, snapshot_version: str,
    taxonomy_map: dict[str, tuple[str | None, str | None, str | None]] | None = None,
    source_ref: SourceRef | None = None,
) -> KERStructure:
    ker_id = el.get("id", "")
    title_el = el.find("a:title", _NS)
    upstream_id = _text(title_el, "upstream-id") or ""
    downstream_id = _text(title_el, "downstream-id") or ""
    detail_level_text = _text(title_el, "detail-level") or "Hypothetical"
    try:
        detail_level = KERDetailLevel(detail_level_text)
    except ValueError:
        detail_level = KERDetailLevel.HYPOTHETICAL

    woe_el = el.find("a:weight-of-evidence", _NS)
    woe = None
    if woe_el is not None:
        woe = WeightOfEvidence(
            value=_text(woe_el, "value") or "",
            biological_plausibility=_text(woe_el, "biological-plausibility"),
            emperical_support_linkage=_text(woe_el, "emperical-support-linkage"),
            uncertainties_or_inconsistencies=_text(woe_el, "uncertainties-or-inconsistencies"),
        )

    qu_el = el.find("a:quantitative-understanding", _NS)
    qu = None
    if qu_el is not None:
        qu = QuantitativeUnderstanding(
            description=_text(qu_el, "description") or "",
            support_evidence=_text(qu_el, "support-evidence"),
            response_response_relationship=_text(qu_el, "response-response-relationship"),
            time_scale=_text(qu_el, "time-scale"),
            feedforward_feedback_loops=_text(qu_el, "feedforward-feedback-loops"),
        )

    return KERStructure(
        id=ker_id,
        upstream_ke_id=upstream_id,
        downstream_ke_id=downstream_id,
        detail_level=detail_level,
        description=_text(el, "description"),
        evidence_collection_strategy=_text(el, "evidence-collection-strategy"),
        weight_of_evidence=woe,
        quantitative_understanding=qu,
        applicability=_parse_applicability(el, taxonomy_map),
        evidence_supporting_taxonomic_applicability=_text(el, "evidence-supporting-taxonomic-applicability"),
        references=_text(el, "references"),
        source=_text(el, "source"),
        source_internal_id=_text(el, "source-internal-id"),
        uri=_text(el, "uri"),
        source_ref=source_ref,
        aop_wiki_snapshot_version=snapshot_version,
    )


def fetch_ker(ker_id: str, snapshot: AopWikiSnapshot | None = None) -> KERStructure:
    """KERStructure from snapshot, REST fallback or stub, reduced to structure."""
    return strip_to_structure(_resolve_ker(ker_id, snapshot))


def _resolve_ker(ker_id: str, snapshot: AopWikiSnapshot | None) -> KERStructure:
    if snapshot is not None:
        el = snapshot.find_ker(ker_id)
        if el is not None:
            ker = _parse_ker(el, snapshot.version, snapshot._taxonomy_map,
                             source_ref=snapshot.source_ref())
            # Attach human-readable numeric ID; ker_id itself may already be numeric
            num = snapshot._ker_num_map.get(ker.id) or (ker_id if ker_id.isdigit() else None)
            ker.aop_wiki_id = num
            return ker
    try:
        ker = _fetch_ker_rest(ker_id)
        ker.aop_wiki_id = ker_id if ker_id.isdigit() else None
        ker.source_ref = SourceRef(source=SourceKind.AOPWIKI_NATIVE,
                                   retrieved_at=datetime.now(UTC),
                                   source_url=f"https://aopwiki.org/relationships/{ker_id}")
        return ker
    except Exception as exc:
        msg = _unwrap_error(exc)
        log.warning("KER %s not in snapshot and REST failed (%s). Using stub — "
                    "upload an AOP-Wiki snapshot for full structure.", ker_id, msg)
        ker = _stub_ker(ker_id, msg)
        ker.aop_wiki_id = ker_id if ker_id.isdigit() else None
        return ker


def fetch_ke(ke_id: str, snapshot: AopWikiSnapshot | None = None) -> KeyEventStructure:
    """KeyEventStructure from snapshot, REST fallback or stub, reduced to structure."""
    return strip_to_structure(_resolve_ke(ke_id, snapshot))


def _resolve_ke(ke_id: str, snapshot: AopWikiSnapshot | None) -> KeyEventStructure:
    if snapshot is not None:
        el = snapshot.find_ke(ke_id)
        if el is not None:
            ke = _parse_ke(el, snapshot.version, snapshot._taxonomy_map,
                           source_ref=snapshot.source_ref())
            num = snapshot._ke_num_map.get(ke.id) or (ke_id if ke_id.isdigit() else None)
            ke.aop_wiki_id = num
            return ke
    try:
        ke = _fetch_ke_rest(ke_id)
        ke.aop_wiki_id = ke_id if ke_id.isdigit() else None
        ke.source_ref = SourceRef(source=SourceKind.AOPWIKI_NATIVE,
                                  retrieved_at=datetime.now(UTC),
                                  source_url=f"https://aopwiki.org/events/{ke_id}")
        return ke
    except Exception as exc:
        msg = _unwrap_error(exc)
        log.warning("KE %s not in snapshot and REST failed (%s). Using stub.", ke_id, msg)
        ke = _stub_ke(ke_id, msg)
        ke.aop_wiki_id = ke_id if ke_id.isdigit() else None
        return ke


def _unwrap_error(exc: Exception) -> str:
    """Extract the innermost meaningful message from a tenacity RetryError."""
    cause = exc
    while hasattr(cause, "__cause__") and cause.__cause__ is not None:
        cause = cause.__cause__
    if hasattr(cause, "response"):
        r = cause.response
        return f"HTTP {r.status_code} from {r.url}"
    return str(cause)


def _stub_ker(ker_id: str, reason: str) -> KERStructure:
    """Minimal placeholder used when no snapshot and REST is unavailable."""
    return KERStructure(
        id=ker_id,
        upstream_ke_id="unknown",
        downstream_ke_id="unknown",
        detail_level=KERDetailLevel.HYPOTHETICAL,
        description=(
            f"[STRUCTURE UNAVAILABLE — {reason}. "
            "Upload an AOP-Wiki snapshot via Settings → AOP-Wiki to resolve this.]"
        ),
        source_ref=SourceRef.stub(reason),
        aop_wiki_snapshot_version="stub",
    )


def _stub_ke(ke_id: str, reason: str) -> KeyEventStructure:
    return KeyEventStructure(
        id=ke_id,
        title=f"Key Event {ke_id}",
        short_name=f"KE {ke_id}",
        description=(
            f"[STRUCTURE UNAVAILABLE — {reason}. "
            "Upload an AOP-Wiki snapshot via Settings → AOP-Wiki to resolve this.]"
        ),
        source_ref=SourceRef.stub(reason),
        aop_wiki_snapshot_version="stub",
    )


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=8),
    reraise=True,
)
def _fetch_ker_rest(ker_id: str) -> KERStructure:
    """Resolve KER structure from the native content-negotiated JSON feed (§6)."""
    from .native_json import fetch_relationship_json, ker_from_native_json
    data = fetch_relationship_json(ker_id)
    if not data:
        raise ValueError(f"AOP-Wiki relationships/{ker_id}.json returned no data")
    return ker_from_native_json(ker_id, data)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=8),
    reraise=True,
)
def _fetch_ke_rest(ke_id: str) -> KeyEventStructure:
    """Resolve KE structure from the native content-negotiated JSON feed (§6)."""
    from .native_json import fetch_event_json, ke_from_native_json
    data = fetch_event_json(ke_id)
    if not data:
        raise ValueError(f"AOP-Wiki events/{ke_id}.json returned no data")
    return ke_from_native_json(ke_id, data)


# ── AOP structure (roadmap A-01 / A-09) ──────────────────────────────────

class AopStructureUnavailable(RuntimeError):
    """The AOP's structure could not be resolved from any source.

    Raised loudly rather than returning a stub: the KER path already learned
    that lesson — an assessment driven off placeholder structure is a phantom
    assessment, and an AOP's topology is the one thing the whole layer rests on.
    """


def _aop_adjacency(rel_el: etree._Element, aop_id: str, ker_id: str) -> Adjacency:
    raw = _text(rel_el, "adjacency")
    text = (raw or "").strip().lower()
    if text == "adjacent":
        return Adjacency.ADJACENT
    if text in ("non-adjacent", "nonadjacent", "non adjacent"):
        return Adjacency.NON_ADJACENT
    raise AdjacencyMissing(aop_id, ker_id)


def _parse_aop(el: etree._Element, snapshot: AopWikiSnapshot,
               requested_id: str) -> AopStructure:
    guid = el.get("id", "")
    num = snapshot._aop_num_map.get(guid) or (requested_id if requested_id.isdigit() else "")

    def _ke_refs(tag: str, role: KeyEventRole, wrapper: str | None = None) -> list:
        parent = el if wrapper is None else el.find(f"a:{wrapper}", _NS)
        if parent is None:
            return []
        out = []
        for ref in parent.findall(f"a:{tag}", _NS):
            ke_guid = ref.get("key-event-id")
            if not ke_guid:
                continue
            out.append((snapshot._ke_num_map.get(ke_guid, ke_guid), role))
        return out

    kes = (_ke_refs("molecular-initiating-event", KeyEventRole.MIE)
           + _ke_refs("key-event", KeyEventRole.KE, wrapper="key-events")
           + _ke_refs("adverse-outcome", KeyEventRole.AO))
    # An MIE or AO is also listed in <key-events>; the specific role wins and the
    # duplicate is dropped, preserving AOP-Wiki's own order.
    seen: dict[str, KeyEventRole] = {}
    ordered: list = []
    for ke_id, role in kes:
        if ke_id in seen:
            if seen[ke_id] is KeyEventRole.KE and role is not KeyEventRole.KE:
                ordered = [(k, role if k == ke_id else r) for k, r in ordered]
                seen[ke_id] = role
            continue
        seen[ke_id] = role
        ordered.append((ke_id, role))

    rels: list = []
    rel_parent = el.find("a:key-event-relationships", _NS)
    for rel in (rel_parent.findall("a:relationship", _NS) if rel_parent is not None else []):
        rel_guid = rel.get("id") or ""
        ker_num = snapshot._ker_num_map.get(rel_guid, rel_guid)
        rels.append((ker_num, _aop_adjacency(rel, num or guid, ker_num)))

    stressors: list[AopStressor] = []
    st_parent = el.find("a:aop-stressors", _NS)
    for st in (st_parent.findall("a:aop-stressor", _NS) if st_parent is not None else []):
        sid = st.get("stressor-id") or ""
        name, desc = "", ""
        src = snapshot._root.find(f'.//a:stressor[@id="{sid}"]', _NS) if sid else None
        if src is not None:
            name = _text(src, "name") or ""
            desc = _text(src, "description") or ""
        stressors.append(AopStressor(id=sid, name=name, description=desc))

    status_el = el.find("a:status", _NS)
    oa_el = el.find("a:overall-assessment", _NS)
    overall: dict[str, str] = {}
    if oa_el is not None:
        for child in ("description", "applicability", "key-event-essentiality-summary",
                      "weight-of-evidence-summary", "known-modulating-factors",
                      "quantitative-considerations"):
            value = _text(oa_el, child)
            if value:
                overall[child] = value

    return AopStructure(
        aop_id=num or guid,
        guid=guid,
        title=_text(el, "title") or "",
        short_name=_text(el, "short-name") or "",
        abstract=_text(el, "abstract") or "",
        background=_text(el, "background") or "",
        status={
            "oecd_status": (_text(status_el, "oecd-status") if status_el is not None else "") or "",
            "saaop_status": "",
            # The XSD carries no development status (see the comment in the
            # relationship rows above), so this stays empty. It used to hold the
            # <wiki-license> text, which made the workspace show "BY-SA" as a
            # development-status pill; the licence is wiki_license below.
            "wiki_development_status": "",
            "wiki_license": (
                _text(status_el, "wiki-license") if status_el is not None else "") or "",
            # The AOP's own contact, kept so an all-rights-reserved export can
            # say whom to ask. Absent means none was recorded, not "unknown".
            "wiki_point_of_contact": _text(el, "point-of-contact") or "",
        },
        oecd_project=_text(el, "oecd-project") or "",
        key_event_ids=ordered,
        relationships=rels,
        stressors=stressors,
        overall_assessment=overall,
        potential_applications=_text(el, "potential-applications") or "",
        source_ref=snapshot.source_ref(
            wiki_status=WikiStatus.from_status_map({
                "oecd_status": (_text(status_el, "oecd-status")
                                if status_el is not None else "") or "",
                "wiki_license": (_text(status_el, "wiki-license")
                                 if status_el is not None else "") or "",
            })),
        snapshot_version=snapshot.version,
        source="snapshot",
    )


def fetch_aop(aop_id: str, snapshot: AopWikiSnapshot | None = None) -> AopStructure:
    """An AOP's structure (free text blanked): see :func:`_resolve_aop`."""
    return strip_to_structure(_resolve_aop(aop_id, snapshot))


def _resolve_aop(aop_id: str, snapshot: AopWikiSnapshot | None) -> AopStructure:
    """Return an AOP's structure: snapshot first, native JSON next, loud failure last.

    The same resolution order the KER path uses, with one deliberate difference:
    there is no stub. A KER stub lets the interface show a relationship it could
    not resolve; an AOP stub would be a pathway with no key events and no
    relationships, which is not a degraded result but a different object.
    """
    if snapshot is not None:
        structure = snapshot.aop_structure(aop_id)
        if structure is not None:
            return structure
    try:
        from .native_json import aop_from_native_json, fetch_aop_json
        data = fetch_aop_json(aop_id)
        if not data:
            raise ValueError(f"AOP-Wiki aops/{aop_id}.json returned no data")
        return aop_from_native_json(aop_id, data)
    except AdjacencyMissing:
        raise
    except Exception as exc:
        msg = _unwrap_error(exc)
        raise AopStructureUnavailable(
            f"AOP {aop_id} could not be resolved (not in the loaded snapshot, and "
            f"the native AOP-Wiki JSON feed failed: {msg}). Load an AOP-Wiki "
            f"snapshot via Settings → AOP-Wiki, or restore network access. No "
            f"AOP was assembled on placeholder structure.") from exc


def is_stub(structure) -> bool:
    """True when a KER/KE structure is a placeholder (no real AOP-Wiki structure)."""
    return getattr(structure, "aop_wiki_snapshot_version", "") == "stub"
