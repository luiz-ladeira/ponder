"""
NM-03 and NM-04: writing and reading the EMOD-named half of the catalogue.

Phase 5's ``backend.catalogue.store`` owns the method row's life cycle
(extraction, reuse, identifiers, the curation gate). This module owns what 7F
adds on top:

* the Methods2AOP **field tiers** — which fields a method must carry before it
  counts as catalogued (``REQUIRED_FIELDS``, :func:`missing_required`);
* the **observation** semantics on a key-event link — polarity, direction,
  relevance, proxy-for-effect and status (NM-04);
* the **test system** and the method's **references**;
* the **provenance** row that every write leaves behind (PROV-O).

The catalogue stays out of KER weight-of-evidence. Nothing here is imported by
a verdict or prompt module, and ``tests/unit/test_catalogue_import_graph.py``
(NM-08) is what keeps that true.
"""

from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime, timezone

from backend.catalogue import authority as auth
from backend.catalogue import field_lists
from backend.catalogue import units
from backend.catalogue import visibility as vis
from backend.catalogue.store import _METHOD_COLUMNS, get_method
from backend.store.methods_db import ensure_methods_tables
from backend.vocab.terms import notations

#: Methods2AOP's required tier (plan 7F). "At least one KE link with its
#: relevance" and "at least one source" are rows elsewhere and are checked by
#: :func:`missing_required` against the database, not against the dict.
REQUIRED_FIELDS: tuple[str, ...] = (
    "study_type", "title", "endpoint", "detection_technology",
)

#: Columns this module adds to the method row (NM-03, migration 15).
EMOD_METHOD_FIELDS: tuple[str, ...] = (
    "study_type", "detection_technology", "instrument", "classification",
    "external_assay_id", "biological_action", "endpoint_curie", "endpoint_iri",
    "endpoint_label", "endpoint_free_text", "endpoint_is_free_text",
    "test_guideline", "authority", "seed_key",
    "limit_of_detection", "limit_of_quantification", "controls", "validation_state",
    "measurement_principle", "analyte", "sample_matrix", "quote_sha256",
    "extractor_confidence", "extraction_version",
    "lod_unit", "lod_unit_free", "loq_unit", "loq_unit_free", "uloq", "uloq_unit",
    "uloq_unit_free", "dynamic_range", "dynamic_range_unit", "dynamic_range_unit_free",
    "readout_unit", "readout_unit_free", "readout_scale", "readout_basis",
    "readout_basis_note",
    *field_lists.QUOTED_FIELDS_NEW, *field_lists.HUMAN_FIELDS,
)

#: Columns migration 46 adds (custom methods). ``created_at`` is read as text.
USER_FIELDS: tuple[str, ...] = (
    "origin", "visibility", "created_by", "source_kind", "source_url", "source_basis",
    "contribution_licence", "licence_consent", "entry_status",
)

#: The fields an extraction fills from a quoted sentence (catalogue phase 3). Each
#: keeps its own quote in ``catalogue_method_field``. ``validation_state`` is not
#: here: a status is conferred by a process, so a person enters it (plan 3.5).
QUOTED_FIELDS: tuple[str, ...] = field_lists.QUOTED_FIELDS

#: Columns NM-04 adds to the key-event link (migration 16).
OBSERVATION_FIELDS: tuple[str, ...] = (
    "polarity", "direction", "relevance", "proxy_for_effect", "status",
    "authority", "confirmed_by", "confirmed_at", "source_id",
)

#: The user's Handbook v2.8 judgement of a method for one key event (migration 54): fit for
#: purpose, direct or indirect measure, reproducible, accepted. Validation status is not here.
CONFIDENCE_FIELDS: tuple[str, ...] = (
    "fit_for_purpose", "direct_or_indirect", "reproducible", "accepted")
_CONFIDENCE_READ = (*CONFIDENCE_FIELDS, "confidence_by", "confidence_at")

_LINK_READ = (
    "method_id", "ke_id", "relation", "quote", "paragraph_id", "source_pmcid",
    "confidence", "linked_by", "polarity", "direction", "relevance",
    "proxy_for_effect", "status", "authority", "confirmed_by", "source_id",
    *_CONFIDENCE_READ,
)


class IncompleteMethod(ValueError):
    """A method row that does not meet the Methods2AOP required tier."""


class UnknownTerm(ValueError):
    """A closed-vocabulary field was given a value outside its scheme."""


def _check(scheme: str, value: str, field: str) -> str:
    allowed = notations(scheme)
    if value not in allowed:
        raise UnknownTerm(
            f"{field}={value!r} is not in the {scheme} vocabulary; "
            f"one of {', '.join(allowed)}")
    return value


#: An assay term id as an OBO id string: OBI or BAO, seven digits. Syntax only; nothing is looked up.
_ASSAY_TERM = re.compile(r"^(OBI|BAO):\d{7}$")


def endpoint_relationship(relevance: str | None, proxy_for_effect: bool | None) -> str:
    """The Methods2AOP Endpoint Relationship of one link: direct, indirect, proxy or unrated.

    Read from the two columns the link already holds; nothing new is stored. A method that
    measures a stand-in for the key event is a proxy whatever its relevance says.
    """
    if proxy_for_effect:
        return "proxy"
    return relevance if relevance in ("direct", "indirect") else "unrated"


def check_closed_fields(fields: dict) -> None:
    """Refuse a value outside a closed list (basis, domain match, validation state).

    The empty string passes: it means not recorded, and is a different answer from ``unknown``.
    """
    for name, allowed in field_lists.CLOSED_VALUES.items():
        if not field_lists.closed_ok(name, fields.get(name) or ""):
            raise UnknownTerm(f"{name} must be one of {', '.join(allowed)}")
    term = (fields.get("assay_term_id") or "").strip()
    if term and not _ASSAY_TERM.match(term):
        raise UnknownTerm("assay_term_id must be an OBI or BAO id such as OBI:0000070")


def set_emod_fields(conn, method_id: str, fields: dict) -> dict:
    """Write the EMOD/Methods2AOP columns of one method row.

    Separate from ``store.add_method`` on purpose: Phase 5's writer is the
    extraction path and must keep working unchanged, and these fields arrive
    later, from a curator or from a seed.
    """
    ensure_methods_tables(conn)
    if "study_type" in fields and fields["study_type"]:
        _check("m2a_study_type", fields["study_type"], "study_type")
    check_closed_fields(fields)
    if fields.get("authority"):
        auth._check(fields["authority"])
        auth.refuse_on_method(fields["authority"])
    if fields.get("biological_action"):
        _check_biological_action(fields["biological_action"])
    sets, params = [], []
    for name in EMOD_METHOD_FIELDS:
        if name in fields:
            sets.append(f"{name}=?")
            params.append(fields[name])
    if not sets:
        return read_method(conn, method_id)
    params.append(method_id)
    conn.execute(f"UPDATE catalogue_method SET {', '.join(sets)} WHERE id=?", params)
    record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                      activity="edit", agent=fields.get("_agent", "") or "",
                      agent_kind=fields.get("_agent_kind", "prov:Person"),
                      note="EMOD fields set")
    return read_method(conn, method_id)


#: EMOD's BiologicalActionEnum, which is also what a direction may be. Taken
#: from the pinned EMOD schema rather than retyped as a Ponder list: the names
#: belong to EMOD, and a Ponder copy would drift.
BIOLOGICAL_ACTIONS: tuple[str, ...] = (
    "increased", "decreased", "functional change", "abnormal", "pathological",
    "occurrence", "disrupted", "morphological change", "arrested", "delayed",
    "premature", "no change",
)


def _check_biological_action(value: str) -> str:
    if value and value not in BIOLOGICAL_ACTIONS:
        raise UnknownTerm(
            f"direction={value!r} is not an EMOD biological action; "
            f"one of {', '.join(BIOLOGICAL_ACTIONS)}")
    return value


def read_method(conn, method_id: str) -> dict | None:
    """One method row with its EMOD columns beside Phase 5's."""
    base = get_method(conn, method_id)
    if base is None:
        return None
    ensure_methods_tables(conn)
    keys = EMOD_METHOD_FIELDS + USER_FIELDS + ("created_at",)
    row = conn.execute(
        f"SELECT {', '.join(EMOD_METHOD_FIELDS + USER_FIELDS)}, CAST(created_at AS VARCHAR) "
        "FROM catalogue_method WHERE id=?", [method_id]).fetchone()
    base.update(dict(zip(keys, row)))
    for field in units.UNIT_FIELDS:
        base[units.uo_of(field)] = units.uo_for(base[field], base[units.flag_of(field)])
    base["effective_authority"] = auth.effective_authority(base)
    return base


def missing_required(conn, method_id: str) -> list[str]:
    """Which parts of the Methods2AOP required tier this row still lacks.

    Returns field names, so a curation screen can say what to ask for. An empty
    list is the catalogue's own definition of a complete row.
    """
    row = read_method(conn, method_id)
    if row is None:
        return ["method"]
    missing = []
    for field in REQUIRED_FIELDS:
        value = row.get(field)
        if field == "endpoint":
            # "a term, or free text with a flag" — either satisfies the tier,
            # and free text with no flag does not, because an unflagged string
            # reads as a term that was never resolved.
            has_term = bool((row.get("endpoint_curie") or "").strip())
            free = (row.get("endpoint_free_text") or "").strip()
            flagged = bool(row.get("endpoint_is_free_text"))
            legacy = (row.get("endpoint") or "").strip()
            if not (has_term or (free and flagged) or legacy):
                missing.append("endpoint")
            continue
        if not (value or "").strip():
            missing.append(field)
    links = conn.execute(
        "SELECT COUNT(*) FROM method_ke_link WHERE method_id=? AND relevance<>'unrated'",
        [method_id]).fetchone()[0]
    if not links:
        missing.append("ke_link_with_relevance")
    refs = conn.execute(
        "SELECT COUNT(*) FROM catalogue_method_ref WHERE method_id=?",
        [method_id]).fetchone()[0]
    if not refs and not any((row.get(f) or "") for f in
                            ("source_pmcid", "source_pmid", "source_doi")):
        missing.append("source")
    return missing


def assert_complete(conn, method_id: str) -> None:
    missing = missing_required(conn, method_id)
    if missing:
        raise IncompleteMethod(
            f"method {method_id} is missing {', '.join(missing)}; "
            "Methods2AOP's required tier is study type, method name, targeted "
            "endpoint, detection technology, one KE link with its relevance, "
            "and one source")


# ── NM-04, observations ──────────────────────────────────────────────────────

def record_observation(conn, method_id: str, ke_id: str, *,
                       polarity: str = "supports", direction: str = "",
                       relevance: str = "unrated", proxy_for_effect: bool = False,
                       status: str = "proposed", authority: str = "ponder_proposed",
                       relation: str = "measures", quote: str = "",
                       paragraph_id: str = "", source_pmcid: str | None = None,
                       source_id: str | None = None, confidence: str = "",
                       linked_by: str = "") -> dict:
    """Record what a method's reading of a key event MEANS (NM-04).

    Polarity is the field the task turns on. ``null`` is a result, not a gap: a
    method applied to a key event that found no change is evidence, and a
    catalogue that stores only ``supports`` rows cannot be read as a census of
    what has been measured.
    """
    ensure_methods_tables(conn)
    _check("observation_polarity", polarity, "polarity")
    _check("method_relevance", relevance, "relevance")
    _check("catalogue_status", status, "status")
    _check_biological_action(direction)
    auth._check(authority)
    auth.refuse_on_method(authority)
    conn.execute(
        "INSERT OR REPLACE INTO method_ke_link "
        "(method_id, ke_id, relation, quote, paragraph_id, source_pmcid, "
        " confidence, linked_at, linked_by, polarity, direction, relevance, "
        " proxy_for_effect, status, authority, confirmed_by, confirmed_at, source_id) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [method_id, str(ke_id), relation, quote, paragraph_id, source_pmcid,
         confidence, datetime.now(timezone.utc), linked_by, polarity, direction,
         relevance, bool(proxy_for_effect), status, authority, None, None, source_id])
    record_provenance(conn, entity_table="method_ke_link",
                      entity_id=f"{method_id}|{ke_id}|{relation}",
                      activity="extraction" if linked_by == "" else "curation",
                      agent=linked_by or "", agent_kind="prov:Person" if linked_by else
                      "prov:SoftwareAgent", note=f"polarity={polarity}")
    return observation(conn, method_id, ke_id, relation=relation)


def observation(conn, method_id: str, ke_id: str, *, relation: str = "measures") -> dict | None:
    ensure_methods_tables(conn)
    row = conn.execute(
        f"SELECT {', '.join(_LINK_READ)} FROM method_ke_link "
        "WHERE method_id=? AND ke_id=? AND relation=?",
        [method_id, str(ke_id), relation]).fetchone()
    return dict(zip(_LINK_READ, row)) if row else None


def set_link_confidence(conn, method_id: str, ke_id: str, fields: dict, *, user_id: str,
                        relation: str = "measures", viewer=None) -> dict:
    """A named person writes the confidence fields of one method-to-KE link.

    Only the fields given change; an empty string clears one. The name and date are those of
    this edit. No model writes these fields, and validation status is not among them. The person
    must be able to see the method (``viewer``, by default just their own rows and the platform's);
    a method they cannot see answers as not linked.
    """
    if not (user_id or "").strip():
        raise ValueError("a confidence entry must name the person who made it")
    unknown = sorted(set(fields) - set(CONFIDENCE_FIELDS))
    if unknown:
        raise ValueError(f"not a confidence field: {', '.join(unknown)}; "
                         f"one of {', '.join(CONFIDENCE_FIELDS)}")
    viewer = viewer or vis.Viewer(user_id.strip())
    if (observation(conn, method_id, ke_id, relation=relation) is None
            or not vis.visible(conn, method_id, viewer)):
        raise LookupError(f"method {method_id} is not linked to {ke_id}")
    sets = [f"{k}=?" for k in fields] + ["confidence_by=?", "confidence_at=?"]
    conn.execute(
        f"UPDATE method_ke_link SET {', '.join(sets)} WHERE method_id=? AND ke_id=? AND relation=?",
        [*(str(v or "").strip() for v in fields.values()), user_id,
         datetime.now(timezone.utc).isoformat(timespec="seconds"), method_id, str(ke_id), relation])
    record_provenance(conn, entity_table="method_ke_link",
                      entity_id=f"{method_id}|{ke_id}|{relation}", activity="curation",
                      agent=user_id, agent_kind="prov:Person", note="confidence fields set")
    return observation(conn, method_id, ke_id, relation=relation)


def confirm_observation(conn, method_id: str, ke_id: str, *, relation: str = "measures",
                        confirmer_id: str, note: str = "") -> dict:
    """A named person confirms an observation (NM-06's human step, NM-04's status).

    An unattributed confirmation is refused for the same reason Phase 5 refuses
    an unattributed approval: it is indistinguishable from no confirmation.
    """
    if not (confirmer_id or "").strip():
        raise ValueError("a confirmation must name the person who made it")
    ensure_methods_tables(conn)
    conn.execute(
        "UPDATE method_ke_link SET status='confirmed', confirmed_by=?, confirmed_at=?, "
        "authority='ponder_curated' WHERE method_id=? AND ke_id=? AND relation=?",
        [confirmer_id, datetime.now(timezone.utc), method_id, str(ke_id), relation])
    record_provenance(conn, entity_table="method_ke_link",
                      entity_id=f"{method_id}|{ke_id}|{relation}", activity="curation",
                      agent=confirmer_id, agent_kind="prov:Person", note=note)
    return observation(conn, method_id, ke_id, relation=relation)


def methods_for_ke(conn, ke_id: str, *, polarity: str | None = None,
                   relevance: str | None = None, status: str | None = None,
                   authority_floor: str | None = None,
                   shared_only: bool = False, viewer=None) -> list[dict]:
    """"Methods for this key event", with NM-04's filters.

    One row per observation, carrying the method's fields and the link's. The
    filter arguments are the acceptance: one row of each polarity is returned
    unfiltered, and a filter returns only its own.
    """
    ensure_methods_tables(conn)
    method_cols = ", ".join(f"m.{c}" for c in _METHOD_COLUMNS)
    emod_cols = ", ".join(f"m.{c}" for c in EMOD_METHOD_FIELDS + USER_FIELDS)
    link_cols = ", ".join(f"l.{c}" for c in
                          ("relation", "polarity", "direction", "relevance",
                           "proxy_for_effect", "status", "authority", "quote",
                           "source_id", "confirmed_by", *_CONFIDENCE_READ))
    seen, seen_params = vis.clause(viewer)
    where, params = ["l.ke_id=?", seen], [str(ke_id), *seen_params]
    if polarity is not None:
        _check("observation_polarity", polarity, "polarity")
        where.append("l.polarity=?"); params.append(polarity)
    if relevance is not None:
        _check("method_relevance", relevance, "relevance")
        where.append("l.relevance=?"); params.append(relevance)
    if status is not None:
        _check("catalogue_status", status, "status")
        where.append("l.status=?"); params.append(status)
    if shared_only:
        where.append("m.share_state='approved'")
    rows = conn.execute(
        f"SELECT {method_cols}, {emod_cols}, {link_cols} FROM catalogue_method m "
        f"JOIN method_ke_link l ON l.method_id = m.id WHERE {' AND '.join(where)} "
        "ORDER BY m.public_id", params).fetchall()
    keys = (list(_METHOD_COLUMNS) + list(EMOD_METHOD_FIELDS) + list(USER_FIELDS) +
            ["relation", "link_polarity", "link_direction", "link_relevance",
             "proxy_for_effect", "link_status", "link_authority", "link_quote",
             "source_id", "confirmed_by", *_CONFIDENCE_READ])
    out = []
    for r in rows:
        row = dict(zip(keys, r))
        row["polarity"] = row["link_polarity"]
        row["relevance"] = row["link_relevance"]
        row["status"] = row["link_status"]
        # The link's authority never exceeds the method's: a confirmed link on
        # a model-drafted method is still a model-drafted method.
        row["authority"] = auth.weaker_of(auth.effective_authority(row),
                                          auth.effective_authority(
                                              {"authority": row["link_authority"],
                                               "confirmed_by": row["confirmed_by"]}))
        out.append(vis.present(row, viewer))
    if authority_floor is not None:
        out = auth.filter_exportable(out, floor=authority_floor)
    return out


def polarity_census(conn, ke_id: str, viewer=None) -> dict:
    """How many observations of each polarity one key event carries, among rows ``viewer`` may see."""
    ensure_methods_tables(conn)
    seen, seen_params = vis.clause(viewer)
    rows = conn.execute(
        "SELECT l.polarity, COUNT(*) FROM method_ke_link l JOIN catalogue_method m "
        f"ON m.id = l.method_id WHERE l.ke_id=? AND {seen} GROUP BY l.polarity",
        [str(ke_id), *seen_params]).fetchall()
    census = {p: 0 for p in notations("observation_polarity")}
    census.update({r[0]: r[1] for r in rows})
    return census


# ── test systems, references, provenance ─────────────────────────────────────

_TEST_SYSTEM_FIELDS = (
    "label", "taxon_curie", "taxon_iri", "taxon_label", "taxon_text", "strain",
    "sex_curie", "sex_iri", "sex_label", "sex_text", "life_stage_curie",
    "life_stage_iri", "life_stage_label", "life_stage_text", "cell_curie",
    "cell_label", "cell_line_curie", "cell_line_label", "organ_curie",
    "organ_label", "culture_mode", "exposure_route", "release_id",
)


def add_test_system(conn, method_id: str, fields: dict) -> dict:
    """Record the system a method is run in (EMOD ExperimentSetup)."""
    ensure_methods_tables(conn)
    row = {"id": fields.get("id") or str(uuid.uuid4()), "method_id": method_id}
    for name in _TEST_SYSTEM_FIELDS:
        value = fields.get(name)
        row[name] = value if value is not None else (
            None if name.endswith(("_curie", "_iri")) or name == "release_id" else "")
    conn.execute(
        "INSERT OR REPLACE INTO catalogue_test_system (id, method_id, {}, recorded_at) "
        "VALUES ({}, ?)".format(", ".join(_TEST_SYSTEM_FIELDS),
                                ", ".join("?" for _ in range(2 + len(_TEST_SYSTEM_FIELDS)))),
        [row["id"], method_id] + [row[n] for n in _TEST_SYSTEM_FIELDS]
        + [datetime.now(timezone.utc)])
    return row


def set_quoted_field(conn, method_id: str, field: str, value: str, *, quote: str,
                     paragraph_id: str) -> None:
    """Write one extracted field and the quote it rests on.

    A field with no quote is refused: an extracted figure that cannot be quoted
    stays empty (plan 3.8).
    """
    if field not in QUOTED_FIELDS:
        raise UnknownTerm(f"{field!r} is not a quoted field; one of {', '.join(QUOTED_FIELDS)}")
    if not (quote or "").strip():
        raise ValueError(f"{field} has no quote; an unquoted field is left empty")
    check_closed_fields({field: value})
    ensure_methods_tables(conn)
    if field in units.UNIT_FIELDS:
        # The quote keeps the unit as the paper wrote it; the row keeps the listed code.
        stored, free = units.map_written(value)
        conn.execute(f"UPDATE catalogue_method SET {field}=?, {units.flag_of(field)}=? WHERE id=?",
                     [stored, free, method_id])
    else:
        conn.execute(f"UPDATE catalogue_method SET {field}=? WHERE id=?", [value, method_id])
    conn.execute(
        "INSERT OR REPLACE INTO catalogue_method_field "
        "(method_id, field, value, quote, paragraph_id, quote_sha256, recorded_at) "
        "VALUES (?,?,?,?,?,?,?)",
        [method_id, field, value, quote, paragraph_id,
         hashlib.sha256(quote.encode("utf-8")).hexdigest(), datetime.now(timezone.utc)])


def field_quotes_of(conn, method_id: str, viewer=None) -> dict[str, dict]:
    """``{field: {value, quote, paragraph_id}}`` for the fields that carry a quote.

    Empty for a row ``viewer`` may not see.
    """
    ensure_methods_tables(conn)
    if not vis.visible(conn, method_id, viewer):
        return {}
    rows = conn.execute(
        "SELECT field, value, quote, paragraph_id FROM catalogue_method_field "
        "WHERE method_id=? ORDER BY field", [method_id]).fetchall()
    return {r[0]: {"value": r[1], "quote": r[2], "paragraph_id": r[3]} for r in rows}


def test_systems_of(conn, method_id: str) -> list[dict]:
    ensure_methods_tables(conn)
    cols = ("id", "method_id") + _TEST_SYSTEM_FIELDS
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM catalogue_test_system WHERE method_id=? ORDER BY id",
        [method_id]).fetchall()
    return [dict(zip(cols, r)) for r in rows]


#: What a reference is TO the method. Closed: an export cites a SOP differently
#: from a paper.
REF_ROLES: tuple[str, ...] = ("sop", "publication", "test_guideline", "data_source", "seed")


def add_method_ref(conn, method_id: str, source_id: str, *, role: str,
                   locator: str = "") -> dict:
    ensure_methods_tables(conn)
    if role not in REF_ROLES:
        raise UnknownTerm(f"{role!r} is not a reference role; one of {', '.join(REF_ROLES)}")
    conn.execute(
        "INSERT OR REPLACE INTO catalogue_method_ref "
        "(method_id, source_id, role, locator, added_at) VALUES (?,?,?,?,?)",
        [method_id, source_id, role, locator, datetime.now(timezone.utc)])
    return {"method_id": method_id, "source_id": source_id, "role": role,
            "locator": locator}


def refs_of(conn, method_id: str) -> list[dict]:
    ensure_methods_tables(conn)
    cols = ("method_id", "source_id", "role", "locator", "title", "doi", "url")
    rows = conn.execute(
        "SELECT r.method_id, r.source_id, r.role, r.locator, COALESCE(s.title,''), "
        "COALESCE(s.doi,''), COALESCE(s.url,'') FROM catalogue_method_ref r "
        "LEFT JOIN source_record s ON s.id = r.source_id WHERE r.method_id=? "
        "ORDER BY r.role, r.source_id", [method_id]).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def record_provenance(conn, *, entity_table: str, entity_id: str, activity: str,
                      agent: str, agent_kind: str = "prov:Person", used: str = "",
                      derived_from: str = "", note: str = "") -> str:
    """One PROV-O row: an Entity generated by an Activity, with its Agent.

    Appended, never updated. The history of a catalogue row is the sequence of
    its provenance rows; a provenance field that is overwritten records only the
    last thing that happened, which is the one fact nobody needs.
    """
    ensure_methods_tables(conn)
    _check("prov_activity", activity, "activity")
    prov_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO catalogue_provenance (id, entity_table, entity_id, activity, "
        "agent, agent_kind, used, derived_from, generated_at, note) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        [prov_id, entity_table, entity_id, activity, agent, agent_kind, used,
         derived_from, datetime.now(timezone.utc), note])
    return prov_id


def provenance_of(conn, entity_table: str, entity_id: str) -> list[dict]:
    ensure_methods_tables(conn)
    cols = ("id", "entity_table", "entity_id", "activity", "agent", "agent_kind",
            "used", "derived_from", "note")
    rows = conn.execute(
        f"SELECT {', '.join(cols)}, CAST(generated_at AS VARCHAR) FROM catalogue_provenance "
        "WHERE entity_table=? AND entity_id=? ORDER BY generated_at, id",
        [entity_table, entity_id]).fetchall()
    return [dict(zip(list(cols) + ["generated_at"], r)) for r in rows]
