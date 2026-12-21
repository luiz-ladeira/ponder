"""Schema for things that belong to a project but are not evaluations (NA-05),
plus the columns the account tiers, ORCID sign-in and privacy levels need.

Why a separate module. ``db.py`` registers migrations 1-3 and ``aop_db.py``
registers 4-5; a sixth written into either would be edited by two lanes at
once. ``MIGRATION_MODULES`` imports this one, so the numbering stays in one
list and the statements stay next to the thing they are about.

The central idea is ``project_items``. An AOP evaluation, a key event
evaluation and an authored entity each had no project at all: the policy
middleware can resolve a project from ``eval_id``, ``project_id`` and
``statement_id``, and an AOP route carries ``aop_eval_id``, which resolved to
nothing — so the fourteen AOP routes were classified "any signed-in user" and
every AOP in the installation was readable by everyone in it. A join table
rather than a column, for the reason ``evaluation_projects`` is one: the same
AOP is legitimately worked on from several projects, and the alternative is a
copy per project with its own drifting assessment of the same pathway.
"""
from __future__ import annotations

import json

import logging

from backend.store.db import _table_columns, register_migration

log = logging.getLogger(__name__)

#: The kinds of thing that can sit in a project. Named here so the policy
#: layer and the store cannot disagree about what is scopeable.
ITEM_KINDS = ("aop_eval", "ke_eval", "authored_ke", "authored_ker",
              "catalogue_row")

#: ``(number, name, sql)``, in this module's own numbering, the way
#: ``aop_db`` states its own. Append-only: a number is never reused and a
#: shipped statement is never edited, because a database that has applied it
#: will not apply it again.
MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (1, "project_items and membership_requests", """
CREATE TABLE IF NOT EXISTS project_items (
    project_id VARCHAR NOT NULL,
    item_kind  VARCHAR NOT NULL,
    item_id    VARCHAR NOT NULL,
    added_at   TIMESTAMPTZ NOT NULL,
    added_by   VARCHAR,
    PRIMARY KEY (project_id, item_kind, item_id)
);

-- A request to join a project, which an administrator approves (OD-02).
-- Project creators can no longer grant membership themselves, so there has to
-- be somewhere for the asking to be recorded; a request that lives only in an
-- email is a request nobody can audit.
CREATE TABLE IF NOT EXISTS membership_requests (
    id           VARCHAR PRIMARY KEY,
    project_id   VARCHAR NOT NULL,
    user_id      VARCHAR NOT NULL,
    rights_asked VARCHAR NOT NULL,
    reason       VARCHAR,
    status       VARCHAR NOT NULL DEFAULT \'pending\',
    requested_at TIMESTAMPTZ NOT NULL,
    decided_at   TIMESTAMPTZ,
    decided_by   VARCHAR
);
"""),
)

PROJECT_ITEMS_DDL: str = "\n".join(sql for _n, _name, sql in MIGRATIONS)

#: Where this module's migrations sit in the store-wide numbering. 1-3 are
#: ``db.py``'s and 4-5 are the AOP layer's, so this module's first is 6.
_GLOBAL_MIGRATION_BASE = 5


def _m006_project_items_and_identity(conn) -> None:
    """``project_items``, the identity columns, and the visibility columns.

    One migration rather than four because they are one change: an AOP cannot
    be scoped to a project until the join table exists, a component cannot
    carry a visibility until it can be found through a project, and an account
    cannot be pending until there is somewhere to record who approved it.
    """
    conn.execute(PROJECT_ITEMS_DDL)

    for table, column, coltype in (
        # ── accounts (NS-01, NS-02, NS-04) ──────────────────────────────
        # The ORCID iD, stored as the bare 16-digit form with hyphens.
        # Uniqueness is enforced at link time, where the refusal can say that
        # the iD is already bound without saying to whom.
        ("users", "orcid", "VARCHAR"),
        ("users", "orcid_name", "VARCHAR"),
        ("users", "approved_at", "TIMESTAMPTZ"),
        ("users", "approved_by", "VARCHAR"),
        # ── privacy (NP-01, NP-02) ──────────────────────────────────────
        # private | platform | public. NULL means private, which is what every
        # existing project already behaves as, so nothing changes meaning on
        # the day this ships and there is no backfill to get wrong.
        ("projects", "visibility", "VARCHAR"),
        # inherit | private | platform | public, defaulting to inherit.
        ("evaluations", "visibility", "VARCHAR"),
        ("aop_evaluations", "visibility", "VARCHAR"),
        # Who confirmed that a component may be MORE open than its project
        # (NP-05). On the row, because "they clicked yes" is not a record
        # anybody can check a year later.
        ("evaluations", "visibility_confirmed_by", "VARCHAR"),
        ("evaluations", "visibility_confirmed_at", "TIMESTAMPTZ"),
        ("aop_evaluations", "visibility_confirmed_by", "VARCHAR"),
        ("aop_evaluations", "visibility_confirmed_at", "TIMESTAMPTZ"),
    ):
        if not _table_columns(conn, table):
            # The AOP tables are created by migrations 4-5, which run first; a
            # table that still does not exist is one this installation does not
            # have, and inventing it here would hide the reason.
            log.debug("table %s absent; skipping its columns", table)
            continue
        conn.execute(
            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {coltype}")

    # Password hashes become nullable: an ORCID-only account has no password
    # and never will (owner decision). Where DuckDB will not drop the
    # constraint in place, the account layer writes a sentinel that no password
    # can verify against instead.
    for column in ("password_hash", "password_salt", "password_params"):
        try:
            conn.execute(
                f"ALTER TABLE users ALTER COLUMN {column} DROP NOT NULL")
        except Exception as exc:        # noqa: BLE001 — reported, not fatal
            log.info("users.%s stays NOT NULL on this DuckDB (%s); "
                     "ORCID-only accounts use the no-password sentinel",
                     column, exc)


def _register_global_migrations() -> None:
    """Hand this module's DDL and column additions to the store-wide runner.

    The tables go in as a numbered, recorded migration; the ALTERs follow in
    the same one, because a column on a table that does not exist yet is not a
    migration anybody can apply out of order.
    """
    for number, name, _sql in MIGRATIONS:
        # Home is users (it creates project_items and membership_requests and
        # alters users and projects); evaluations and aop_evaluations are
        # altered through the cursor's search path in the assessments file.
        register_migration(_GLOBAL_MIGRATION_BASE + number,
                           f"{name} (entities layer)",
                           _m006_project_items_and_identity,
                           dbs=("users", "assessments"))


def _m028_users_deleted_at(conn) -> None:
    """Rollout step 5: a deleted account stays as a tombstone row (id and
    deleted_at only), so ids written into records keep meaning something."""
    conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ")


# 27 is reserved for NRL-03 (see db.py); 28 and 29 belong to step 5.
register_migration(28, "users.deleted_at (tombstone)", _m028_users_deleted_at,
                   dbs=("users",))

_register_global_migrations()


def _m033_project_start_mode(conn) -> None:
    """projects.start_mode: retired. The column stays (no drop migration) but
    nothing writes or reads it. Owning file: users (where ``projects`` lives).
    """
    conn.execute("ALTER TABLE projects ADD COLUMN IF NOT EXISTS start_mode VARCHAR")


#: The console takes the global numbers 33 to 36 (the split tree ends at 32).
register_migration(33, "projects.start_mode (project console)",
                   _m033_project_start_mode, dbs=("users",))


def _m034_component_visibility(conn) -> None:
    """visibility on key event assessments and authored entities.

    Same three columns the AOP and KER assessments already carry (see
    ``_m006``): NULL means ``inherit``, and the confirmation columns record who
    opened a component wider than its project. Owning file: assessments
    (both tables live there).
    """
    for table in ("ke_evaluations", "authored_entities"):
        if not _table_columns(conn, table):
            log.debug("table %s absent; skipping its visibility columns", table)
            continue
        for column, coltype in (("visibility", "VARCHAR"),
                                ("visibility_confirmed_by", "VARCHAR"),
                                ("visibility_confirmed_at", "TIMESTAMPTZ")):
            conn.execute(
                f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {coltype}")


register_migration(34, "ke_evaluations and authored_entities visibility "
                   "(project console)", _m034_component_visibility,
                   dbs=("assessments",))


# ── reading and writing the join table ───────────────────────────────────────

def projects_of_item(conn, kind: str, item_id: str) -> list[str]:
    """Every project an item is available in.

    A list, not a single id, for the same reason ``projects_of_evaluation``
    returns one: the same AOP is legitimately worked on from several projects,
    and the caller's rights are decided across all of them together.
    """
    if not item_id:
        return []
    rows = conn.execute(
        "SELECT project_id FROM project_items WHERE item_kind=? AND item_id=?",
        [kind, item_id]).fetchall()
    return [r[0] for r in rows]


#: Where each item kind keeps the id that says whether it is Ponder's or the
#: AOP-Wiki's. Authored entities are always Ponder's, so they have no column.
_ORIGIN_COLUMN = {"aop_eval": ("aop_evaluations", "aop_id"),
                  "ke_eval": ("ke_evaluations", "ke_id")}


def is_custom_item(conn, kind: str, item_id: str) -> bool:
    """True when the item is not AOP-Wiki's: custom origin, private by default."""
    from backend.store.entity_ids import entity_origin
    if kind in ("authored_ke", "authored_ker"):
        return True
    table, column = _ORIGIN_COLUMN.get(kind, (None, None))
    if not table:
        return False
    row = conn.execute(f"SELECT {column} FROM {table} WHERE id=?",
                       [item_id]).fetchone()
    return bool(row) and entity_origin(row[0]) != "aopwiki"


def add_item_to_project(conn, *, project_id: str, kind: str, item_id: str,
                        added_by: str | None = None,
                        allow_share: bool = False) -> None:
    """Place an item in a project.

    A custom item belongs to the one project it was made in. Putting it into a
    second needs ``allow_share=True``, which only an explicit owner action
    passes (project console privacy rule).
    """
    from datetime import datetime, timezone
    if kind not in ITEM_KINDS:
        raise ValueError(f"unknown item kind: {kind}")
    if (not allow_share and is_custom_item(conn, kind, item_id)
            and any(p != project_id
                    for p in projects_of_item(conn, kind, item_id))):
        raise ValueError(
            "This is a custom item and is private to its project; it cannot "
            "be added to another project unless its owner shares it.")
    conn.execute(
        "INSERT OR REPLACE INTO project_items "
        "(project_id,item_kind,item_id,added_at,added_by) VALUES (?,?,?,?,?)",
        [project_id, kind, item_id, datetime.now(timezone.utc), added_by])


def remove_item_from_project(conn, *, project_id: str, kind: str,
                             item_id: str) -> None:
    conn.execute(
        "DELETE FROM project_items WHERE project_id=? AND item_kind=? "
        "AND item_id=?", [project_id, kind, item_id])


def items_in_projects(conn, kind: str, project_ids: list[str]) -> set[str]:
    """The ids of one kind visible from any of ``project_ids``.

    Used by the list endpoints, which must filter rather than return
    everything: a list route that shows every title in the installation leaks
    the same information as a read route that returns the record, more
    conveniently.
    """
    if not project_ids:
        return set()
    marks = ",".join("?" for _ in project_ids)
    rows = conn.execute(
        f"SELECT item_id FROM project_items WHERE item_kind=? "
        f"AND project_id IN ({marks})", [kind, *project_ids]).fetchall()
    return {r[0] for r in rows}


def item_projects(conn, kind: str) -> dict[str, list[dict]]:
    """``{item_id: [{"id", "name"}]}`` for every item of one kind: the project(s)
    that hold it, so a console list can say where each row sits."""
    out: dict[str, list[dict]] = {}
    for item_id, pid, name in conn.execute(
            "SELECT pi.item_id, p.id, p.name FROM project_items pi "
            "JOIN projects p ON p.id = pi.project_id WHERE pi.item_kind=? "
            "ORDER BY p.name", [kind]).fetchall():
        out.setdefault(item_id, []).append({"id": pid, "name": name})
    return out


def backfill_unassigned(conn, *, kind: str, table: str, id_column: str = "id",
                        project_id: str | None = None) -> int:
    """Put every row of ``table`` that sits in no project into ``project_id``.

    Needed once, when scoping is introduced: an AOP evaluation written before
    ``project_items`` existed belongs to no project, and a middleware that
    resolves "no project" to "no rights" would make every existing AOP
    unreachable by the person who created it. The Legacy project is where
    everything from before tenancy already lives, so it is where these go.

    Idempotent: a row that already has an entry is skipped, so this runs on
    every start and does nothing after the first.
    """
    from datetime import datetime, timezone
    if not project_id:
        row = conn.execute(
            "SELECT id FROM projects WHERE name='Legacy' LIMIT 1").fetchone()
        if not row:
            return 0
        project_id = row[0]
    if not _table_columns(conn, table):
        return 0
    rows = conn.execute(
        f"SELECT t.{id_column} FROM {table} t LEFT JOIN project_items pi "
        f"ON pi.item_kind = ? AND pi.item_id = t.{id_column} "
        f"WHERE pi.item_id IS NULL", [kind]).fetchall()
    now = datetime.now(timezone.utc)
    for (item_id,) in rows:
        conn.execute(
            "INSERT OR REPLACE INTO project_items "
            "(project_id,item_kind,item_id,added_at,added_by) "
            "VALUES (?,?,?,?,NULL)", [project_id, kind, item_id, now])
    if rows:
        log.info("backfilled %d %s row(s) into the Legacy project",
                 len(rows), kind)
    return len(rows)


def ke_user_terms(conn) -> dict[str, dict[str, str]]:
    """``{ke_id: {"level"|"organ_term"|"cell_term": value}}`` from the shared ``entity_term`` rows.

    These are the values a person set from an AOP or the KE workspace; they win
    over the AOP-Wiki snapshot's. Empty when the table does not exist yet.
    """
    if not _table_columns(conn, "entity_term"):
        return {}
    out: dict[str, dict[str, str]] = {}
    for ke_id, field, label in conn.execute(
            "SELECT entity_id, field, COALESCE(label, free_text, '') FROM entity_term "
            "WHERE entity_kind='key_event' AND field IN ('level','organ_term','cell_term')"
            ).fetchall():
        if label:
            out.setdefault(str(ke_id), {})[field] = label
    return out


def ke_user_edits(conn, ke_id: str) -> dict[str, tuple[str, str]]:
    """``{field: (value, edited_by)}`` for one key event's level, organ and cell term."""
    if not _table_columns(conn, "entity_term"):
        return {}
    return {field: (label, by or "") for field, label, by in conn.execute(
        "SELECT field, COALESCE(label, free_text, ''), annotated_by FROM entity_term "
        "WHERE entity_kind='key_event' AND entity_id=? "
        "AND field IN ('level','organ_term','cell_term')", [str(ke_id)]).fetchall() if label}


def ke_directory(conn, project_ids: list[str] | None = None) -> dict[str, dict]:
    """The key events these projects work on, read from what they hold.

    ``{ke_id: {"title", "short_name", "level", "projects", "aops", "kers"}}``.
    A key event is listed when a project holds a key-event assessment of it, a
    KER assessment that names it at either end, or an AOP whose key events
    include it. Nothing is written: assembling an AOP or assessing a KER needs
    no key-event row of its own.

    ``None`` means every project (an administrator, or the installation-wide
    explorer). An empty list means none, never "no filter".
    """
    if project_ids is not None and not project_ids:
        return {}
    marks = ",".join("?" for _ in project_ids or [])
    params = list(project_ids or [])

    def where(column: str) -> str:
        return f" AND {column} IN ({marks})" if project_ids is not None else ""
    out: dict[str, dict] = {}

    def add(ke_id, title, short_name, level, project, *, aop=None, ker=None, when=None) -> None:
        if not ke_id:
            return
        e = out.setdefault(str(ke_id), {"title": "", "short_name": "", "level": "",
                                        "projects": {}, "aops": set(), "kers": set(),
                                        "date": ""})
        # The newest date among the items that hold it; an assessment's own date wins in the list.
        e["date"] = max(e["date"], str(when or ""))
        e["title"] = e["title"] or title or ""
        e["short_name"] = e["short_name"] or short_name or ""
        e["level"] = e["level"] or level or ""
        e["projects"][project[0]] = project[1]
        if aop:
            e["aops"].add(str(aop))
        if ker:
            e["kers"].add(str(ker))

    for r in conn.execute(
            "SELECT k.ke_id, json_extract_string(k.payload,'$.structure.title'), "
            "json_extract_string(k.payload,'$.structure.short_name'), "
            "json_extract_string(k.payload,'$.structure.biological_organization_level'), "
            "pi.project_id, COALESCE(p.name, pi.project_id) FROM project_items pi "
            "JOIN ke_evaluations k ON k.id = pi.item_id "
            f"LEFT JOIN projects p ON p.id = pi.project_id WHERE pi.item_kind='ke_eval'{where('pi.project_id')}",
            params).fetchall():
        add(*r[:4], r[4:])
    for end in ("upstream_ke", "downstream_ke"):
        for r in conn.execute(
                f"SELECT COALESCE(json_extract_string(e.payload,'$.{end}.aop_wiki_id'), "
                f"json_extract_string(e.payload,'$.{end}.id')), "
                f"json_extract_string(e.payload,'$.{end}.title'), "
                f"json_extract_string(e.payload,'$.{end}.short_name'), "
                f"json_extract_string(e.payload,'$.{end}.biological_organization_level'), "
                "ep.project_id, COALESCE(p.name, ep.project_id), e.ker_id, CAST(e.created_at AS VARCHAR) FROM evaluations e "
                "JOIN evaluation_projects ep ON ep.evaluation_id = e.id "
                f"LEFT JOIN projects p ON p.id = ep.project_id WHERE 1=1{where('ep.project_id')}",
                params).fetchall():
            add(*r[:4], r[4:6], ker=r[6], when=r[7])
    for aop_id, payload, pid, pname, made in conn.execute(
            "SELECT a.aop_id, a.payload, pi.project_id, COALESCE(p.name, pi.project_id), "
            "CAST(a.created_at AS VARCHAR) "
            "FROM project_items pi "
            "JOIN aop_evaluations a ON a.id = pi.item_id "
            f"LEFT JOIN projects p ON p.id = pi.project_id WHERE pi.item_kind='aop_eval'{where('pi.project_id')}",
            params).fetchall():
        data = json.loads(payload) if isinstance(payload, str) else (payload or {})
        for ke in data.get("key_events") or []:
            s = ke.get("structure") or {}
            add(s.get("aop_wiki_id") or s.get("id"), s.get("title"), s.get("short_name"),
                s.get("biological_organization_level"), (pid, pname), aop=aop_id, when=made)
    if _table_columns(conn, "authored_entities"):
        # Authored key events: listed from the project that holds them, on
        # their current version, with no assessment needed.
        for r in conn.execute(
                "SELECT ae.id, json_extract_string(v.payload,'$.structure.title'), "
                "json_extract_string(v.payload,'$.structure.short_name'), "
                "json_extract_string(v.payload,'$.structure.biological_organization_level'), "
                "pi.project_id, COALESCE(p.name, pi.project_id) FROM project_items pi "
                "JOIN authored_entities ae ON ae.id = pi.item_id AND ae.deleted_at IS NULL "
                "JOIN authored_entity_versions v ON v.entity_id = ae.id AND v.version = ae.current_ver "
                f"LEFT JOIN projects p ON p.id = pi.project_id WHERE pi.item_kind='authored_ke'{where('pi.project_id')}",
                params).fetchall():
            add(*r[:4], r[4:])
    return out
