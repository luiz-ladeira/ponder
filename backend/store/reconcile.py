"""Cross-file consistency check and repair (database separation, rollout step 4).

With three files a single transaction cannot span them, so a crash between two
writes can leave one file ahead of another. The write ORDER (assessment first,
then statements and bank, then the users-side link; deletes child-first) makes
the possible leftovers few and recognisable. This module finds them.

The checks (every query is a plain autocommit SELECT, which may read all three
catalogues; flag-off, the same queries run on the one file):

``orphan_statement``
    a ``grounded_statements`` row (subject_kind 'ker') whose assessment is gone.
``orphan_use``
    a ``statement_use`` row (subject_kind 'ker') whose assessment is gone. The
    statement and its evidence items stay (they are the reusable evidence);
    ``move_orphans`` deletes the use.
``use_missing``
    an assessment whose stored payload lists a statement that has no
    ``statement_use`` row: a save stopped part-way. Resumed like
    ``statement_missing``.
``bank_without_statement``
    a ``statement_bank`` row with no ``grounded_statements`` row while its
    assessment STILL EXISTS: a writer stopped between the two. Resumed by
    saving the evaluation again (``save_evaluation`` completes what is missing).
``statement_missing``
    an assessment whose stored payload lists a statement that has no
    ``grounded_statements`` row: a save stopped part-way (statements are written
    one at a time, after the assessment). Resumed by saving the record again
    (``save_evaluation`` completes what is missing) or by the repair rule
    ``complete_saves``.
``bank_missing``
    a statement of the payload that was grounded by this run (origin other than
    ``bank``; reused copies legitimately have no bank row of their own) and has
    a ``grounded_statements`` row but no ``statement_bank`` row. Same remedy.
``bank_survivor`` (information only, never repaired)
    a bank row whose assessment was deleted. By design: admin delete keeps the
    bank and the validations (backend/api/admin.py), so this is not a defect.
``dangling_link`` / ``dangling_item``
    ``evaluation_projects`` / ``project_items`` rows pointing at a missing
    assessment, AOP evaluation, key-event evaluation or authored entity.
``unlinked_assessment``
    an assessment with no ``evaluation_projects`` row. It is INVISIBLE to every
    project-scoped list and to non-administrators (fail closed); the next
    start's ``_seed_admin`` re-links it from ``evaluations.project_id``.
``unknown_user_id`` / ``non_user_label`` (information)
    a ``*_by`` or voter column holding a uuid-shaped value that is not a
    ``users.id`` / holding a non-uuid label such as 'ui-user', 'anonymous',
    'system', 'seed:...'. Rows whose ``legacy_session`` is set are ignored (that
    column exists to mark exactly those).

Rows younger than ``min_age_s`` seconds are skipped (a writer may be between its
steps). ``grounded_statements`` has no timestamp; a statement is judged by its
bank row's ``created_at`` when it has one, otherwise it is reported at once.

REPAIR (``mode='repair'``, explicit; each rule opt-in through ``repair``):

* NEVER deletes an assessment and never deletes a bank row.
* ``dangling_links`` (default): delete dangling ``evaluation_projects`` and
  ``project_items`` rows (users file, one autocommit DELETE each).
* ``relink_from_origin``: insert the missing link from ``evaluations.project_id``
  when that project exists.
* ``complete_saves``: re-run the missing half of an interrupted save from the
  stored payload (``save_evaluation`` resume path): writes only the statements
  and bank rows that are absent, touches nothing that exists.
* orphan statements are only REPORTED unless ``move_orphans=True``, which copies
  each into ``orphan_statements`` (statements file, split layout only) and then
  deletes it from ``grounded_statements``: copy first, delete second, so a crash
  repeats harmlessly.
* a run that changed anything is written to ``admin_audit`` once
  (``reconcile.repair``) and logged at INFO by id, never by e-mail.

``assert_consistent`` is the precondition the release export calls (step 5);
``reconcile_after_restore`` is the same check, run after any restore.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from backend.store import catalogue_map as cmap

log = logging.getLogger(__name__)

#: Kinds that block an export and need attention.
ACTIONABLE = frozenset({
    "orphan_statement", "orphan_use", "use_missing", "bank_without_statement",
    "dangling_link", "dangling_item", "unlinked_assessment",
    "statement_missing", "bank_missing"})
#: Reported, never blocking.
INFORMATION = frozenset({"bank_survivor", "unknown_user_id", "non_user_label"})

REPAIR_RULES = frozenset({"dangling_links", "relink_from_origin",
                          "complete_saves"})

_UUID = ("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
         "[0-9a-fA-F]{12}$")

#: Columns that name a user, in the assessment-side tables.
_USER_COLUMNS = ("created_by", "deleted_by", "curated_by", "linked_by",
                 "confirmed_by", "asserted_by", "retired_by",
                 "visibility_confirmed_by", "design_by", "decided_by")


class ReconcileFailed(RuntimeError):
    """The databases are not consistent enough for the operation asked for."""

    def __init__(self, kinds: dict[str, int]):
        self.kinds = kinds
        super().__init__(
            "The database files are not consistent: "
            + ", ".join(f"{k} x{n}" for k, n in sorted(kinds.items()))
            + ". Run the reconciliation report and repair before continuing.")


class ReconcileError(RuntimeError):
    """A repair that cannot be done in this layout."""


@dataclass
class Finding:
    kind: str
    table: str
    id: str
    detail: str = ""
    age_s: int | None = None
    action: str = ""

    def as_dict(self) -> dict:
        return {"kind": self.kind, "table": self.table, "id": self.id,
                "detail": self.detail, "age_s": self.age_s,
                "action": self.action}


@dataclass
class ReconcileReport:
    mode: str = "report"
    min_age_s: int = 300
    checked_at: str = ""
    findings: list[Finding] = field(default_factory=list)
    skipped_young: int = 0
    repaired: int = 0

    @property
    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for f in self.findings:
            out[f.kind] = out.get(f.kind, 0) + 1
        return out

    @property
    def actionable(self) -> dict[str, int]:
        return {k: n for k, n in self.counts.items() if k in ACTIONABLE}

    @property
    def consistent(self) -> bool:
        return not self.actionable

    def as_dict(self, limit: int = 200) -> dict:
        return {"mode": self.mode, "min_age_s": self.min_age_s,
                "checked_at": self.checked_at, "consistent": self.consistent,
                "counts": self.counts, "skipped_young": self.skipped_young,
                "repaired": self.repaired,
                "findings": [f.as_dict() for f in self.findings[:limit]],
                "truncated": max(0, len(self.findings) - limit)}


def _has_table(cur, name: str) -> bool:
    return bool(cur.execute(
        "SELECT count(*) FROM duckdb_tables() WHERE NOT internal AND "
        "schema_name = 'main' AND table_name = ?", [name]).fetchone()[0])


def _has_column(cur, table: str, column: str) -> bool:
    return bool(cur.execute(
        "SELECT count(*) FROM duckdb_columns() WHERE schema_name = 'main' AND "
        "table_name = ? AND column_name = ?", [table, column]).fetchone()[0])


def _age(row_age) -> int | None:
    return None if row_age is None else int(row_age)


def reconcile(store, *, min_age_s: int = 300, now: datetime | None = None,
              mode: str = "report", move_orphans: bool = False,
              repair: frozenset[str] | set[str] = frozenset({"dangling_links"}),
              actor=None) -> ReconcileReport:
    """Run every check; in ``mode='repair'`` apply the opted-in rules."""
    if mode not in ("report", "repair"):
        raise ValueError("mode must be 'report' or 'repair'")
    unknown = set(repair) - REPAIR_RULES
    if unknown:
        raise ValueError(f"unknown repair rule(s): {sorted(unknown)}")
    now = now or datetime.now(timezone.utc)
    report = ReconcileReport(mode=mode, min_age_s=int(min_age_s),
                             checked_at=now.isoformat())
    cur = store.conn

    def young(age: int | None) -> bool:
        return min_age_s > 0 and age is not None and age < min_age_s

    def add(kind, table, id_, detail="", age=None):
        report.findings.append(Finding(kind, table, str(id_), detail, age))

    # 1. statements whose assessment is gone ---------------------------------
    for sid, eid, bank_age in cur.execute(
            "SELECT g.id, g.evaluation_id, date_diff('second', b.created_at, "
            "?::TIMESTAMPTZ) FROM grounded_statements g "
            "LEFT JOIN statement_bank b ON b.statement_id = g.id "
            "WHERE g.subject_kind = 'ker' AND g.evaluation_id IS NOT NULL "
            "AND NOT EXISTS (SELECT 1 FROM evaluations e "
            "WHERE e.id = g.evaluation_id)", [now]).fetchall():
        age = _age(bank_age)
        if young(age):
            report.skipped_young += 1
            continue
        add("orphan_statement", "grounded_statements", sid,
            f"assessment {eid} is missing", age)

    # 1b. uses whose assessment is gone (the statement model) -----------------
    for uid, eid in cur.execute(
            "SELECT u.id, u.evaluation_id FROM statement_use u "
            "WHERE u.subject_kind = 'ker' AND u.evaluation_id IS NOT NULL "
            "AND NOT EXISTS (SELECT 1 FROM evaluations e "
            "WHERE e.id = u.evaluation_id)").fetchall():
        add("orphan_use", "statement_use", uid, f"assessment {eid} is missing")

    # 2. bank rows without statements ----------------------------------------
    for sid, eid, age_raw, has_eval in cur.execute(
            "SELECT b.statement_id, b.evaluation_id, date_diff('second', "
            "b.created_at, ?::TIMESTAMPTZ), EXISTS (SELECT 1 FROM evaluations "
            "e WHERE e.id = b.evaluation_id) FROM statement_bank b WHERE NOT "
            "EXISTS (SELECT 1 FROM grounded_statements g "
            "WHERE g.id = b.statement_id)", [now]).fetchall():
        age = _age(age_raw)
        if not has_eval:
            add("bank_survivor", "statement_bank", sid,
                f"its assessment {eid} was deleted (kept by design)", age)
        elif young(age):
            report.skipped_young += 1
        else:
            add("bank_without_statement", "statement_bank", sid,
                f"assessment {eid} exists but the statement is missing", age)

    # 2b. a save that stopped part-way: the payload (written first) lists
    # statements or bank rows the later writes never produced ----------------
    for eid, sid, origin, age_raw, has_stmt, has_bank, has_use in cur.execute(
            "SELECT e.id, je.value->>'id', coalesce(je.value->>'origin', "
            "'epmc'), date_diff('second', e.created_at, ?::TIMESTAMPTZ), "
            "EXISTS (SELECT 1 FROM grounded_statements g WHERE g.id = "
            "je.value->>'id'), EXISTS (SELECT 1 FROM statement_bank b WHERE "
            "b.statement_id = je.value->>'id'), EXISTS (SELECT 1 FROM "
            "statement_use u WHERE u.id = je.value->>'id') FROM evaluations e, "
            "json_each(e.payload::JSON, '$.statements') je "
            "WHERE je.value->>'id' IS NOT NULL", [now]).fetchall():
        if has_use and has_stmt and (has_bank or origin == "bank"):
            continue
        age = _age(age_raw)
        if young(age):
            report.skipped_young += 1
            continue
        if not has_use:
            add("use_missing", "statement_use", sid,
                f"assessment {eid} lists it but it was never stored", age)
        if not has_stmt:
            add("statement_missing", "grounded_statements", sid,
                f"assessment {eid} lists it but it was never stored", age)
        elif not (has_bank or origin == "bank"):
            add("bank_missing", "statement_bank", sid,
                f"statement of assessment {eid} has no bank row", age)
    # 3. links to nothing -----------------------------------------------------
    for eid, pid, age_raw in cur.execute(
            "SELECT ep.evaluation_id, ep.project_id, date_diff('second', "
            "ep.added_at, ?::TIMESTAMPTZ) FROM evaluation_projects ep WHERE "
            "NOT EXISTS (SELECT 1 FROM evaluations e WHERE e.id = "
            "ep.evaluation_id)", [now]).fetchall():
        age = _age(age_raw)
        if young(age):
            report.skipped_young += 1
            continue
        add("dangling_link", "evaluation_projects", f"{eid}|{pid}",
            "points at a missing assessment", age)
    item_targets = (
        ("aop_eval", "aop_evaluations", "id"),
        ("ke_eval", "evaluations", "id"),
        ("authored_ke", "authored_entities", "id"),
        ("authored_ker", "authored_entities", "id"),
    )
    for kind, table, col in item_targets:
        if not _has_table(cur, table):
            continue
        extra = ""
        if kind == "ke_eval" and _has_table(cur, "ke_evaluations"):
            extra = " AND NOT EXISTS (SELECT 1 FROM ke_evaluations k WHERE k.id = pi.item_id)"
        for pid, iid, age_raw in cur.execute(
                "SELECT pi.project_id, pi.item_id, date_diff('second', "
                "pi.added_at, ?::TIMESTAMPTZ) FROM project_items pi WHERE "
                f"pi.item_kind = ? AND NOT EXISTS (SELECT 1 FROM {table} t "
                f"WHERE t.{col} = pi.item_id){extra}", [now, kind]).fetchall():
            age = _age(age_raw)
            if young(age):
                report.skipped_young += 1
                continue
            add("dangling_item", "project_items", f"{pid}|{kind}|{iid}",
                f"{kind} {iid} does not exist", age)

    # 4. assessments nobody can see -------------------------------------------
    for eid, pid, age_raw in cur.execute(
            "SELECT e.id, e.project_id, date_diff('second', e.created_at, "
            "?::TIMESTAMPTZ) FROM evaluations e WHERE NOT EXISTS (SELECT 1 "
            "FROM evaluation_projects ep WHERE ep.evaluation_id = e.id)",
            [now]).fetchall():
        age = _age(age_raw)
        if young(age):
            report.skipped_young += 1
            continue
        add("unlinked_assessment", "evaluations", eid,
            "no project link: invisible to project-scoped lists"
            + (f" (origin project {pid})" if pid else ""), age)

    # 5. user ids that are not users -----------------------------------------
    _check_user_ids(cur, report)

    if mode == "repair":
        _repair(store, report, move_orphans=move_orphans,
                rules=frozenset(repair), actor=actor)
    return report


def _check_user_ids(cur, report: ReconcileReport) -> None:
    cols = cur.execute(
        "SELECT table_name, column_name FROM duckdb_columns() WHERE "
        "schema_name = 'main' AND NOT internal AND column_name IN ("
        + ",".join("?" for _ in _USER_COLUMNS) + ")", list(_USER_COLUMNS)
    ).fetchall()
    probes = [(t, c, f"{t}.{c}") for t, c in sorted(set(cols))]
    probes.append(("user_validations", "user_session", "user_validations.user_session"))
    for table, col, label in probes:
        if not _has_table(cur, table):
            continue
        skip = (" AND legacy_session IS NULL"
                if table == "user_validations"
                and _has_column(cur, table, "legacy_session") else "")
        bad = cur.execute(
            f"SELECT count(*) FROM {table} WHERE {col} IS NOT NULL{skip} "
            f"AND regexp_full_match({col}, '{_UUID}') AND {col} NOT IN "
            "(SELECT id FROM users)").fetchone()[0]
        if bad:
            report.findings.append(Finding(
                "unknown_user_id", table, label,
                f"{bad} row(s) name a user id that is not in users"))
        labels = cur.execute(
            f"SELECT count(*) FROM {table} WHERE {col} IS NOT NULL{skip} "
            f"AND NOT regexp_full_match({col}, '{_UUID}')").fetchone()[0]
        if labels:
            report.findings.append(Finding(
                "non_user_label", table, label,
                f"{labels} row(s) hold a label, not a user id"))
    if _has_table(cur, "evaluations"):
        bad = cur.execute(
            "SELECT count(*) FROM evaluations WHERE project_id IS NOT NULL AND "
            "project_id NOT IN (SELECT id FROM projects)").fetchone()[0]
        if bad:
            report.findings.append(Finding(
                "unknown_user_id", "evaluations", "evaluations.project_id",
                f"{bad} row(s) name a project that is not in projects"))


def _repair(store, report: ReconcileReport, *, move_orphans: bool,
            rules: frozenset[str], actor) -> None:
    cur = store.conn
    done = 0
    for f in report.findings:
        if f.kind == "dangling_link" and "dangling_links" in rules:
            eid, pid = f.id.split("|", 1)
            cur.execute("DELETE FROM evaluation_projects WHERE "
                        "evaluation_id = ? AND project_id = ?", [eid, pid])
            f.action = "deleted"
        elif f.kind == "dangling_item" and "dangling_links" in rules:
            pid, kind, iid = f.id.split("|", 2)
            cur.execute("DELETE FROM project_items WHERE project_id = ? AND "
                        "item_kind = ? AND item_id = ?", [pid, kind, iid])
            f.action = "deleted"
        elif f.kind == "unlinked_assessment" and "relink_from_origin" in rules:
            cur.execute(
                "INSERT OR IGNORE INTO evaluation_projects (evaluation_id, "
                "project_id, added_at, added_by) SELECT e.id, e.project_id, ?, "
                "NULL FROM evaluations e WHERE e.id = ? AND e.project_id IN "
                "(SELECT id FROM projects)", [datetime.now(timezone.utc), f.id])
            ok = cur.execute("SELECT count(*) FROM evaluation_projects WHERE "
                             "evaluation_id = ?", [f.id]).fetchone()[0]
            f.action = "relinked" if ok else "no origin project to link to"
        elif (f.kind in ("statement_missing", "bank_missing", "use_missing")
              and "complete_saves" in rules):
            eid = _assessment_of(cur, f)
            record = store.get_evaluation(eid) if eid else None
            if record is None:
                f.action = "assessment not readable"
            else:
                store._write_statements(record, only_missing=True)
                f.action = "completed"
        elif f.kind == "orphan_use" and move_orphans:
            cur.execute("DELETE FROM statement_use WHERE id = ?", [f.id])
            f.action = "deleted"
        elif f.kind == "orphan_statement" and move_orphans:
            if not cur.execute(
                    "SELECT count(*) FROM duckdb_tables() WHERE table_name = "
                    "'orphan_statements'").fetchone()[0]:
                raise ReconcileError(
                    "moving orphan statements needs the split layout "
                    "(table orphan_statements)")
            cur.execute(
                "INSERT OR IGNORE INTO orphan_statements (id, evaluation_id, "
                "subject_kind, subject_id, consideration, status, payload, "
                "public_id, moved_at, reason) SELECT id, evaluation_id, "
                "subject_kind, subject_id, consideration, status, payload, "
                "public_id, ?, 'parent assessment missing' FROM "
                "grounded_statements WHERE id = ?",
                [datetime.now(timezone.utc), f.id])
            cur.execute("DELETE FROM grounded_statements WHERE id = ?", [f.id])
            f.action = "moved"
        if f.action:
            done += 1
            log.info("reconcile repair: %s %s %s -> %s", f.kind, f.table,
                     f.id, f.action)
    report.repaired = done
    if done:
        from backend.store import accounts as acc
        acc.record_audit(
            cur, actor=actor, action="reconcile.repair",
            subject_kind="database", subject_id="reconcile",
            note=f"{done} repair(s): " + ", ".join(
                f"{k} x{n}" for k, n in sorted(report.counts.items())
                if k in ACTIONABLE))


def _assessment_of(cur, f: Finding) -> str | None:
    """The assessment named in a statement_missing / bank_missing finding (its
    detail starts 'assessment <id> ...' or ends 'of assessment <id> has ...')."""
    import re
    m = re.search(r"assessment ([0-9A-Za-z-]+)", f.detail)
    return m.group(1) if m else None


def assert_consistent(store, *, min_age_s: int = 300) -> ReconcileReport:
    """Raise ``ReconcileFailed`` when anything actionable exists. The release
    export (rollout step 5) calls this before it writes a byte."""
    report = reconcile(store, min_age_s=min_age_s)
    if not report.consistent:
        raise ReconcileFailed(report.actionable)
    return report


def reconcile_after_restore(store) -> ReconcileReport:
    """The same check, run after any restore. Rows younger than the age limit
    are NOT skipped: a restored set has no writers in flight."""
    return reconcile(store, min_age_s=0)
