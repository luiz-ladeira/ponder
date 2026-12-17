"""
Custom methods: a method a user types by hand.

A hand-entered row is the user's statement, and the catalogue labels it so:

* ``origin = 'user_entered'``; it is exempt from the "quote or empty" rule that
  governs extracted rows, because nobody extracted it from a paper;
* its authority never rises above ``ponder_proposed`` (``authority.effective_authority``),
  and its ``share_state`` stays ``draft`` ("not reviewed") until a curator decides;
* ``validation_state`` is a closed list, picked by the user, and never inferred;
* a unit is a UCUM code from ``units.py`` that suits its field, or free text the author
  flags as such; ``readout_scale`` and ``readout_basis`` are closed lists too;
* it is private until its author says otherwise. Sharing with projects, or with the
  all users, is an explicit act, and the platform needs a written consent to the
  contribution licence. Every change is logged in ``catalogue_provenance``.

Who may change or remove a row: its author, or the owner of a project it is shared
into. Removing a row that is private and that nobody else linked deletes it; any other
row is withdrawn, which blanks its content and leaves a tombstone, so a link someone
else made does not silently vanish.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from backend.catalogue import methods as m
from backend.catalogue import units
from backend.catalogue.method_ids import allocate_method_id, new_method_id
from backend.catalogue.store import link_method_to_ke
from backend.catalogue.visibility import USER_ENTERED, VISIBILITIES
from backend.export.source_licence import EXPORT_QUOTE_MAX_CHARS
from backend.store.methods_db import ensure_methods_tables

#: How a user's method is validated. Chosen from this list, never typed.
VALIDATION_STATES: tuple[str, ...] = (
    "oecd_tg", "iso_or_cen", "validated_not_tg", "published_method", "single_use", "unknown")

SOURCE_KINDS: tuple[str, ...] = ("publication", "in_house_sop", "vendor", "other", "none")

#: The licence a user grants on the text they share with the platform. Counsel
#: decides whether it is adequate (plan, counsel question list); the wording of the
#: consent line in the interface names it.
CONTRIBUTION_LICENCE = "CC-BY-4.0"

TEXT_FIELDS: tuple[str, ...] = (
    "description", "measurement_principle", "analyte", "sample_matrix", "test_system",
    "detection_technology", "limit_of_detection", "limit_of_quantification", "controls",
    "source_basis", "uloq", "dynamic_range", "readout_basis_note",
)
_MAX_TITLE, _MAX_TEXT = 300, 2000

#: What the author may change after creation.
EDITABLE: tuple[str, ...] = (
    "title", "quote", "study_type", "validation_state", "source_kind", "source_doi",
    "source_url", "readout_scale", "readout_basis", *units.UNIT_FIELDS, *TEXT_FIELDS)

_DOI = re.compile(r"^10\.\d{4,9}/\S+$")


class NotAllowed(PermissionError):
    """The caller may not change this row."""


def _clean(fields: dict) -> dict:
    """The validated, trimmed values of the fields present in ``fields``."""
    out: dict = {}
    for name in EDITABLE:
        if name not in fields:
            continue
        value = str(fields[name] or "").strip()
        if name == "title" and not value:
            raise ValueError("a method needs a name")
        if len(value) > (_MAX_TITLE if name == "title" else _MAX_TEXT):
            raise ValueError(f"{name} is too long")
        out[name] = value
    if out.get("validation_state") and out["validation_state"] not in VALIDATION_STATES:
        raise m.UnknownTerm(f"validation_state must be one of {', '.join(VALIDATION_STATES)}")
    if out.get("source_kind") and out["source_kind"] not in SOURCE_KINDS:
        raise m.UnknownTerm(f"source_kind must be one of {', '.join(SOURCE_KINDS)}")
    for name in units.UNIT_FIELDS:
        if name in out:
            out[name], out[units.flag_of(name)] = units.check(
                name, out[name], bool(fields.get(units.flag_of(name))))
    if out.get("readout_scale") and out["readout_scale"] not in units.READOUT_SCALES:
        raise m.UnknownTerm(f"readout_scale must be one of {', '.join(units.READOUT_SCALES)}")
    if out.get("readout_basis") and out["readout_basis"] not in units.READOUT_BASES:
        raise m.UnknownTerm(f"readout_basis must be one of {', '.join(units.READOUT_BASES)}")
    if out.get("study_type"):
        m._check("m2a_study_type", out["study_type"], "study_type")
    if out.get("source_doi"):
        doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", out["source_doi"], flags=re.I)
        if not _DOI.match(doi):
            raise ValueError("the DOI is not in the form 10.xxxx/yyyy")
        out["source_doi"] = doi
    if out.get("source_url") and not re.match(r"^https?://\S+$", out["source_url"]):
        raise ValueError("the link must start with http:// or https://")
    if len(out.get("quote", "")) > EXPORT_QUOTE_MAX_CHARS:
        raise ValueError(
            f"a quote typed from an article is limited to {EXPORT_QUOTE_MAX_CHARS} characters "
            "(the release limit); shorten it and give the DOI")
    return out


def _check_source(values: dict) -> None:
    """A recorded answer: a DOI, a link or a basis, unless the author says there is none."""
    kind = values.get("source_kind") or ""
    if not kind:
        raise ValueError("say where the method comes from: a publication, an in-house SOP, "
                         "a vendor, something else, or none")
    if kind == "other" and not values.get("source_basis"):
        raise ValueError("describe the source in the basis field when the source kind is 'other'")
    if kind != "none" and not any(values.get(f) for f in ("source_doi", "source_url", "source_basis")):
        raise ValueError("give a DOI, a link or a short basis for the method, "
                         "or choose 'none' as the source")
    if values.get("quote") and kind != "publication":
        raise ValueError("a quote needs a publication as its source")


def _row(conn, method_id: str) -> dict | None:
    row = m.read_method(conn, method_id)
    return row if row and row.get("origin") == USER_ENTERED else None


def create(conn, fields: dict, *, user_id: str, ke_ids: list[str]) -> dict:
    """Store a new private method. ``ke_ids`` are already checked against the caller's key events."""
    ensure_methods_tables(conn)
    if not ke_ids:
        raise ValueError("pick at least one key event the method measures")
    values = _clean(fields)
    values.setdefault("title", "")
    if not values["title"]:
        raise ValueError("a method needs a name")
    values.setdefault("validation_state", "unknown")
    values["validation_state"] = values["validation_state"] or "unknown"
    _check_source(values)
    method_id = new_method_id()
    public_id = allocate_method_id(conn, "other")
    now = datetime.now(timezone.utc)
    conn.execute(
        "INSERT INTO catalogue_method (id, public_id, title, method_kind, extracted_at, "
        "share_state, authority, origin, visibility, created_by, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [method_id, public_id, values["title"], "other", now, "draft", "ponder_proposed",
         USER_ENTERED, "private", user_id, now])
    _write(conn, method_id, {k: v for k, v in values.items() if k != "title"})
    for ke_id in dict.fromkeys(str(k) for k in ke_ids):
        link_method_to_ke(conn, method_id, ke_id, relation="measures", linked_by=user_id)
    _log(conn, method_id, user_id, "created, private")
    return m.read_method(conn, method_id)


def _write(conn, method_id: str, values: dict) -> None:
    if not values:
        return
    sets = ", ".join(f"{k}=?" for k in values)
    conn.execute(f"UPDATE catalogue_method SET {sets} WHERE id=?", [*values.values(), method_id])


def _log(conn, method_id: str, user_id: str, note: str) -> None:
    m.record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                        activity="edit", agent=user_id, agent_kind="prov:Person", note=note)


def project_owners(conn, method_id: str) -> set[str]:
    """The owners of the projects a row is shared into."""
    return {r[0] for r in conn.execute(
        "SELECT p.owner_id FROM project_items pi JOIN projects p ON p.id = pi.project_id "
        "WHERE pi.item_kind='catalogue_row' AND pi.item_id=?", [method_id]).fetchall()}


def may_change(conn, row: dict, user_id: str) -> bool:
    """The author, or the owner of a project the row is shared into."""
    return bool(user_id) and (row.get("created_by") == user_id
                              or user_id in project_owners(conn, row["id"]))


def _owned(conn, method_id: str, user_id: str) -> dict:
    row = _row(conn, method_id)
    if row is None or not may_change(conn, row, user_id):
        # The same answer for a missing row and for one the caller may not touch.
        raise LookupError(f"No custom method {method_id}.")
    return row


def edit(conn, method_id: str, fields: dict, *, user_id: str,
         ke_ids: list[str] | None = None) -> dict:
    row = _owned(conn, method_id, user_id)
    values = _clean(fields)
    merged = {**{k: row.get(k) or "" for k in EDITABLE}, **values}
    _check_source(merged)
    if "validation_state" in values and not values["validation_state"]:
        values["validation_state"] = "unknown"
    _write(conn, method_id, values)
    if ke_ids is not None:
        if not ke_ids:
            raise ValueError("pick at least one key event the method measures")
        wanted = {str(k) for k in ke_ids}
        have = set(m_links(conn, method_id))
        for ke_id in have - wanted:
            conn.execute("DELETE FROM method_ke_link WHERE method_id=? AND ke_id=?",
                         [method_id, ke_id])
        for ke_id in wanted - have:
            link_method_to_ke(conn, method_id, ke_id, relation="measures", linked_by=user_id)
    _log(conn, method_id, user_id, "edited: " + ", ".join(sorted(values)))
    return m.read_method(conn, method_id)


def m_links(conn, method_id: str) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT DISTINCT ke_id FROM method_ke_link WHERE method_id=?", [method_id]).fetchall()]


def set_visibility(conn, method_id: str, visibility: str, *, user_id: str,
                   project_ids: list[str] | None = None, consent: bool = False) -> dict:
    """Make the row private, share it with ``project_ids``, or share it with the platform.

    The caller has already checked that they belong to every project in ``project_ids``.
    """
    row = _owned(conn, method_id, user_id)
    if visibility not in VISIBILITIES:
        raise m.UnknownTerm(f"visibility must be one of {', '.join(VISIBILITIES)}")
    projects = list(dict.fromkeys(project_ids or [])) if visibility == "projects" else []
    if visibility == "projects" and not projects:
        raise ValueError("pick the projects to share the method with")
    if visibility == "platform" and not consent:
        raise ValueError("sharing with all users needs your consent to the "
                         f"{CONTRIBUTION_LICENCE} licence on the text you wrote")
    conn.execute("DELETE FROM project_items WHERE item_kind='catalogue_row' AND item_id=?",
                 [method_id])
    for pid in projects:
        conn.execute(
            "INSERT INTO project_items (project_id, item_kind, item_id, added_at, added_by) "
            "VALUES (?,?,?,?,?)", [pid, "catalogue_row", method_id, datetime.now(timezone.utc), user_id])
    licence = (CONTRIBUTION_LICENCE, True) if visibility == "platform" else ("", False)
    _write(conn, method_id, {"visibility": visibility, "contribution_licence": licence[0],
                             "licence_consent": licence[1]})
    note = f"visibility {row['visibility']} -> {visibility}"
    if projects:
        note += " (" + ", ".join(projects) + ")"
    if visibility == "platform":
        note += f"; consent to {CONTRIBUTION_LICENCE} recorded"
    _log(conn, method_id, user_id, note)
    return m.read_method(conn, method_id)


def _others_linked(conn, row: dict) -> bool:
    """Whether anyone but the author built on this row: a share, a link, a decision."""
    if row["visibility"] != "private" or row["share_state"] != "draft":
        return True
    if conn.execute("SELECT 1 FROM project_items WHERE item_kind='catalogue_row' AND item_id=?",
                    [row["id"]]).fetchone():
        return True
    return conn.execute(
        "SELECT 1 FROM method_ke_link WHERE method_id=? AND COALESCE(linked_by,'') <> ?",
        [row["id"], row.get("created_by") or ""]).fetchone() is not None


def remove(conn, method_id: str, *, user_id: str) -> str:
    """Delete the row, or withdraw it. Returns ``'deleted'`` or ``'withdrawn'``."""
    row = _owned(conn, method_id, user_id)
    withdraw = _others_linked(conn, row)
    if withdraw:
        conn.execute("DELETE FROM project_items WHERE item_kind='catalogue_row' AND item_id=?",
                     [method_id])
        _write(conn, method_id, {
            "title": "[withdrawn]", "description": "", "measurement_principle": "", "analyte": "",
            "sample_matrix": "", "test_system": "", "detection_technology": "", "endpoint": "",
            "limit_of_detection": "", "limit_of_quantification": "", "controls": "",
            **{k: "" for k in ("uloq", "dynamic_range", "readout_scale", "readout_basis",
                               "readout_basis_note", *units.UNIT_FIELDS)},
            **{units.flag_of(k): False for k in units.UNIT_FIELDS},
            "quote": "", "quote_sha256": "", "source_doi": None, "source_url": "",
            "source_basis": "", "validation_state": "", "visibility": "private",
            "created_by": "", "contribution_licence": "", "licence_consent": False,
            "share_state": "rejected"})
        conn.execute("DELETE FROM catalogue_method_field WHERE method_id=?", [method_id])
        conn.execute("DELETE FROM catalogue_test_system WHERE method_id=?", [method_id])
        conn.execute("DELETE FROM catalogue_method_ref WHERE method_id=?", [method_id])
    else:
        for table in ("method_ke_link", "catalogue_method_field", "catalogue_test_system",
                      "catalogue_method_ref"):
            conn.execute(f"DELETE FROM {table} WHERE method_id=?", [method_id])
        conn.execute("DELETE FROM catalogue_method WHERE id=?", [method_id])
    _log(conn, method_id, user_id, "withdrawn, content removed" if withdraw else "deleted")
    return "withdrawn" if withdraw else "deleted"
