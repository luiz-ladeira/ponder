"""One-off: prune a split data directory to the platform admin and one AOP.

The owner's instruction for the live migration: keep the platform admin's data
and the assessment of one AOP (default 189) with the key-relationship
assessments it links to; erase every other user; keep every other assessment
only as a reference copy in ``<data-dir>/legacy/``.

    python scripts/prune_to_keep.py <data-dir>            # dry run, writes nothing
    python scripts/prune_to_keep.py <data-dir> --apply

Dry run: opens the three files read-only (which also fails while a server holds
them) and prints what would be kept, archived and deleted, with counts.

--apply, in this order:

1. backup set (``backend.store.backup_set``), then the pre-pruning
   assessments and statements files are copied to ``legacy/`` with a README.
   The users file is NOT archived and the split files hold no ``pmcid_cache``;
2. deletes, child first, one plain statement (one catalogue) at a time: users-file
   links, statements, assessments, projects; then every other user through the
   tombstone path of ``backend/store/erasure.py``; the admin's saved key is
   cleared (``clear_user_key``), never read or printed;
3. each file is rebuilt (``COPY FROM DATABASE`` into a new file, so freed pages
   hold no deleted bytes), counts and content hashes of every table are checked
   against the pruned file, and only then are the three files swapped in;
4. ``reconcile`` runs on the reopened store; id allocators must not have moved
   backwards.

The backup set and the pre-split copies in the data directory still hold the
erased people and the old assessments. They are listed, never touched.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import duckdb  # noqa: E402

from backend.store import catalogue_map as cmap  # noqa: E402

ALIAS = {cmap.ASSESSMENTS: "a", cmap.STATEMENTS: "s", cmap.USERS: "u"}
ALLOCATORS = (("a", "public_id_seq"), ("s", "statement_id_seq"),
              ("u", "project_id_seq"))
README = (
    "Legacy copy of the assessments and statements files as they were before\n"
    "the live migration pruned them (created {when}).\n\n"
    "Reference only, not used by Ponder. Do not point Ponder at this folder.\n"
    "It holds no users file and no cached article text.\n")


class Refused(RuntimeError):
    """The data directory is not in a state this tool will touch."""


def _paths(data: str) -> dict[str, str]:
    main = os.path.join(data, "assessments.duckdb")
    return {cmap.ASSESSMENTS: main,
            cmap.STATEMENTS: cmap.sibling_path(main, "statements"),
            cmap.USERS: cmap.sibling_path(main, "users")}


def _attach(paths: dict[str, str], read_only: bool = True):
    """An in-memory connection with the three files attached as a, s, u."""
    con = duckdb.connect()
    flag = " (READ_ONLY)" if read_only else ""
    try:
        for logical, alias in ALIAS.items():
            con.execute(f"ATTACH ? AS {alias}{flag}", [paths[logical]])
    except duckdb.Error as exc:
        con.close()
        raise Refused(f"cannot open the files ({exc}). Is a Ponder server "
                      "running on this data directory?") from exc
    return con


def _rules(plan: dict) -> list[tuple]:
    """(alias, table, keep predicate, params), child first (delete order)."""
    A, E, P = plan["aops"], plan["evals"], plan["projects"]
    ev = "evaluation_id IS NULL OR list_contains(?::VARCHAR[], evaluation_id)"
    return [
        ("u", "evaluation_projects", "list_contains(?::VARCHAR[], evaluation_id)", [E]),
        ("u", "project_items",
         "list_contains(?::VARCHAR[], project_id) AND NOT (item_kind = 'aop_eval' "
         "AND NOT list_contains(?::VARCHAR[], item_id)) AND NOT (item_kind = "
         "'ke_eval' AND NOT list_contains(?::VARCHAR[], item_id))", [P, A, E]),
        ("s", "user_validations", ev, [E]),
        ("s", "statement_bank", ev, [E]),
        # The statement model, children first. An item stays when its assessment
        # stays or when a kept use still shows its statement; a statement stays
        # while a kept use or a kept item belongs to it.
        ("s", "claim_links", "list_contains(?::VARCHAR[], item_id)", [plan["items"]]),
        ("s", "claim_judgement", "list_contains(?::VARCHAR[], item_id)",
         [plan["items"]]),
        ("s", "statement_embedding", "list_contains(?::VARCHAR[], statement_id)",
         [plan["statements"]]),
        ("s", "statement_use", ev, [E]),
        ("s", "evidence_item", "list_contains(?::VARCHAR[], id)", [plan["items"]]),
        ("s", "statement", "list_contains(?::VARCHAR[], id)", [plan["statements"]]),
        ("a", "corpus_manifest", "list_contains(?::VARCHAR[], evaluation_id)", [E]),
        ("a", "aop_ker_links", "list_contains(?::VARCHAR[], aop_eval_id)", [A]),
        ("a", "aop_evaluations", "list_contains(?::VARCHAR[], id)", [A]),
        ("a", "evaluations", "list_contains(?::VARCHAR[], id)", [E]),
        ("u", "project_members", "list_contains(?::VARCHAR[], project_id)", [P]),
        ("u", "membership_requests", "list_contains(?::VARCHAR[], project_id)", [P]),
        ("u", "projects", "list_contains(?::VARCHAR[], id)", [P]),
    ]


def _kept_statement_ids(con, evals: list[str]) -> tuple[list[str], list[str]]:
    """(evidence item ids, statement ids) that survive: those of the kept
    assessments, and everything a kept use still shows."""
    used = [r[0] for r in con.execute(
        "SELECT DISTINCT statement_id FROM s.main.statement_use WHERE "
        "evaluation_id IS NULL OR list_contains(?::VARCHAR[], evaluation_id)",
        [evals]).fetchall()]
    items = con.execute(
        "SELECT id, statement_id FROM s.main.evidence_item WHERE "
        "origin_evaluation_id IS NULL OR list_contains(?::VARCHAR[], "
        "origin_evaluation_id) OR list_contains(?::VARCHAR[], statement_id)",
        [evals, used]).fetchall()
    return ([i[0] for i in items],
            sorted({i[1] for i in items} | set(used)))


def make_plan(paths: dict[str, str], keep_aop: str) -> dict:
    """Read-only: check the preconditions and work out the keep set."""
    for p in paths.values():
        if not os.path.exists(p):
            raise Refused(f"{p} is missing: this is not a split data directory")
        if os.path.exists(p + ".wal"):
            raise Refused(f"{p}.wal exists: a server stopped uncleanly or is "
                          "running. Start Ponder once, stop it cleanly, retry.")
    con = _attach(paths)
    try:
        if not con.execute("SELECT 1 FROM a.main.split_state WHERE key = ?",
                           ["split_complete"]).fetchone():
            raise Refused("the split is not marked complete")
        for t in ("pmcid_cache", "pmcid_cache_migrated"):
            if con.execute("SELECT count(*) FROM duckdb_tables() WHERE "
                           "table_name = ?", [t]).fetchone()[0]:
                raise Refused(f"a file still holds {t}: article text must not "
                              "be archived")
        for t in ("ke_evaluations", "authored_entities"):
            if con.execute(f"SELECT count(*) FROM a.main.{t}").fetchone()[0]:
                raise Refused(f"{t} holds rows; this tool does not decide "
                              "about them")
        admins = [r[0] for r in con.execute(
            "SELECT id FROM u.main.users WHERE role = 'admin' AND "
            "deleted_at IS NULL").fetchall()]
        if len(admins) != 1:
            raise Refused(f"expected exactly one platform admin, found {len(admins)}")
        plan = {"admin": admins[0], "keep_aop": keep_aop}
        plan["erase"] = [r[0] for r in con.execute(
            "SELECT id FROM u.main.users WHERE deleted_at IS NULL AND id <> ? "
            "ORDER BY id", [admins[0]]).fetchall()]
        plan["aops"] = [r[0] for r in con.execute(
            "SELECT id FROM a.main.aop_evaluations WHERE aop_id = ?",
            [keep_aop]).fetchall()]
        if not plan["aops"]:
            raise Refused(f"no assessment of AOP {keep_aop} exists")
        plan["evals"] = [r[0] for r in con.execute(
            "SELECT DISTINCT evaluation_id FROM a.main.aop_ker_links WHERE "
            "list_contains(?::VARCHAR[], aop_eval_id) AND evaluation_id IS "
            "NOT NULL ORDER BY 1", [plan["aops"]]).fetchall()]
        missing = con.execute(
            "SELECT count(*) FROM (SELECT unnest(?::VARCHAR[]) AS id) k WHERE "
            "NOT EXISTS (SELECT 1 FROM a.main.evaluations e WHERE e.id = k.id)",
            [plan["evals"]]).fetchone()[0]
        if missing:
            raise Refused(f"{missing} linked key-relationship assessment(s) "
                          "do not exist")
        plan["projects"] = [r[0] for r in con.execute(
            "SELECT project_id FROM u.main.evaluation_projects WHERE "
            "list_contains(?::VARCHAR[], evaluation_id) UNION SELECT project_id "
            "FROM u.main.project_items WHERE item_kind = 'aop_eval' AND "
            "list_contains(?::VARCHAR[], item_id) ORDER BY 1",
            [plan["evals"], plan["aops"]]).fetchall()]
        bad = con.execute(
            "SELECT count(*) FROM u.main.projects WHERE list_contains("
            "?::VARCHAR[], id) AND owner_id <> ?", [plan["projects"], admins[0]]
        ).fetchone()[0]
        if bad:
            raise Refused("a project that must be kept is not owned by the admin")
        plan["items"], plan["statements"] = _kept_statement_ids(con, plan["evals"])
        plan["counts"] = {}
        for alias, t, keep, params in _rules(plan):
            total = con.execute(f"SELECT count(*) FROM {alias}.main.{t}").fetchone()[0]
            kept = con.execute(
                f"SELECT count(*) FROM {alias}.main.{t} WHERE coalesce(({keep}), "
                "false)", params).fetchone()[0]
            plan["counts"][t] = (alias, total, kept)
        n_users = con.execute("SELECT count(*) FROM u.main.users").fetchone()[0]
        plan["counts"]["users"] = ("u", n_users, n_users)   # tombstones stay
        plan["allocators"] = {
            t: dict(con.execute(f"SELECT prefix, next_value FROM {a}.main.{t}"
                                ).fetchall()) for a, t in ALLOCATORS}
        plan["sessions_dropped"] = con.execute(
            "SELECT count(*) FROM u.main.sessions WHERE list_contains("
            "?::VARCHAR[], user_id)", [plan["erase"]]).fetchone()[0]
        return plan
    finally:
        con.close()


def old_copies(data: str) -> list[str]:
    """Everything else in the data directory that may still hold people or
    article text. Listed for the owner, never touched."""
    known = {"assessments.duckdb", "statements.duckdb",
             "users.duckdb", "secret.key", "settings.json", "legacy",
             "assessments.duckdb.secrets", "assessments.duckdb.secrets.lock",
             "assessments.duckdb.erasures"}
    out = []
    for name in sorted(os.listdir(data)):
        if name in known:
            continue
        p = os.path.join(data, name)
        size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in
                   os.walk(p) for f in fs) if os.path.isdir(p) else os.path.getsize(p)
        out.append(f"{name} ({size / 1e6:.1f} MB)")
    return out


def print_plan(plan: dict, paths: dict[str, str], data: str) -> None:
    print(f"Platform admin kept: {plan['admin']}")
    print(f"AOP {plan['keep_aop']} assessment(s) kept: {plan['aops']}")
    print(f"Key-relationship assessments kept: {plan['evals']}")
    print(f"Projects kept: {plan['projects']}")
    print(f"Users to erase (tombstone): {plan['erase']} "
          f"(their {plan['sessions_dropped']} session(s) end with them)")
    print("\nTable                  total   kept  deleted")
    archived = 0
    for t, (alias, total, kept) in plan["counts"].items():
        print(f"  {t:<20} {total:>6} {kept:>6} {total - kept:>8}")
        if alias in ("a", "s"):
            archived += total - kept
    print(f"\nArchived to {os.path.join(data, 'legacy')}: copies of "
          f"{os.path.basename(paths[cmap.ASSESSMENTS])} and "
          f"{os.path.basename(paths[cmap.STATEMENTS])} as they are now "
          f"({archived} rows are not kept). The users file is not archived.")
    print("Saved key of the platform admin: will be cleared.")
    print("Id allocators kept: " + ", ".join(
        f"{t}={len(v)} prefixes" for t, v in plan["allocators"].items()))
    copies = old_copies(data)
    if copies:
        print("\nNOT touched (may still hold erased people or article text; "
              "destroy them yourself when ready):")
        for c in copies:
            print("  " + c)


def archive(store, paths: dict[str, str], data: str) -> list[str]:
    from backend.store import backup_set
    legacy = os.path.join(data, "legacy")
    if os.path.exists(legacy) and os.listdir(legacy):
        raise Refused(f"{legacy} already holds files; move it away first")
    os.makedirs(legacy, mode=0o700, exist_ok=True)
    os.chmod(legacy, 0o700)
    made = []
    with store._gate.exclusive(timeout=60):
        store.checkpoint_all()
        for logical in (cmap.ASSESSMENTS, cmap.STATEMENTS):
            src = paths[logical]
            dst = os.path.join(legacy, os.path.basename(src))
            before = backup_set.sha256_file(src)
            backup_set._copy_private(src, dst)
            if backup_set.sha256_file(dst) != before or backup_set.sha256_file(src) != before:
                raise Refused(f"{src} changed while it was archived")
            made.append(dst)
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    with open(os.path.join(legacy, "README.txt"), "w", encoding="utf-8") as fh:
        fh.write(README.format(when=when))
    con = duckdb.connect()
    try:
        for i, dst in enumerate(made):
            con.execute(f"ATTACH ? AS x{i} (READ_ONLY)", [dst])
        names = {r[0] for r in con.execute(
            "SELECT table_name FROM duckdb_tables() WHERE database_name LIKE "
            "'x%'").fetchall()}
    finally:
        con.close()
    if names & {"users", "sessions", "pmcid_cache", "pmcid_cache_migrated"}:
        raise Refused("the archive holds a table it must not: " +
                      ", ".join(sorted(names & {"users", "sessions", "pmcid_cache"})))
    return made


def delete_rows(store, plan: dict) -> None:
    """Every statement is autocommit and writes one catalogue."""
    from backend.store import erasure
    for _alias, t, keep, params in _rules(plan):
        store.conn.execute(f"DELETE FROM {t} WHERE NOT coalesce(({keep}), false)",
                           params)
    for uid in plan["erase"]:
        erasure.tombstone_user(store, uid)
    store.clear_user_key(plan["admin"])


def _fingerprints(con, alias: str) -> dict:
    from backend.store.split_db import _columns, _fingerprint, _q
    out = {}
    tables = [r[0] for r in con.execute(
        "SELECT table_name FROM duckdb_tables() WHERE database_name = ? "
        "ORDER BY 1", [alias]).fetchall()]
    for t in tables:
        out[t] = _fingerprint(con, f"{_q(alias)}.main.{_q(t)}", _columns(con, alias, t))
    meta = {
        "constraints": con.execute("SELECT count(*) FROM duckdb_constraints() "
                                   "WHERE database_name = ?", [alias]).fetchone()[0],
        "defaults": con.execute("SELECT count(*) FROM duckdb_columns() WHERE "
                                "database_name = ? AND column_default IS NOT NULL",
                                [alias]).fetchone()[0],
        "views": con.execute("SELECT count(*) FROM duckdb_views() WHERE "
                             "database_name = ? AND NOT internal", [alias]).fetchone()[0],
    }
    return {"tables": out, "meta": meta}


def rebuild(paths: dict[str, str], plan: dict, data: str) -> None:
    """Copy each file into a fresh one, verify, then swap all three."""
    stage = os.path.join(data, ".prune-staging")
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage, mode=0o700)
    kept = {t: k for t, (_a, _tot, k) in plan["counts"].items()}
    new = {logical: os.path.join(stage, os.path.basename(p))
           for logical, p in paths.items()}
    for logical, src in paths.items():
        con = duckdb.connect()
        try:
            con.execute("ATTACH ? AS old (READ_ONLY)", [src])
            con.execute("ATTACH ? AS new", [new[logical]])
            con.execute("COPY FROM DATABASE old TO new")
            con.execute("CHECKPOINT new")
            fo, fn = _fingerprints(con, "old"), _fingerprints(con, "new")
        finally:
            con.close()
        if fo != fn:
            raise Refused(f"the rebuilt {os.path.basename(src)} differs from the "
                          "pruned file; nothing was swapped")
        for t, (n, _h) in fo["tables"].items():
            if t in kept and n != kept[t]:
                raise Refused(f"{t} holds {n} rows, the plan kept {kept[t]}; "
                              "nothing was swapped")
        os.chmod(new[logical], 0o600)
    for logical, src in paths.items():
        os.replace(new[logical], src)
    shutil.rmtree(stage, ignore_errors=True)


def run(data: str, apply: bool = False, keep_aop: str = "189", out=print) -> dict:
    data = os.path.abspath(data)
    # Keys and secrets resolve against this directory, never against ./data.
    os.environ["PONDER_DATA_DIR"] = data
    for var in ("PONDER_SPLIT_DB", "ASSESSMENTS_DB_PATH", "DB_PATH",
                "STATEMENTS_DB_PATH", "USERS_DB_PATH"):
        os.environ.pop(var, None)
    paths = _paths(data)
    plan = make_plan(paths, keep_aop)
    print_plan(plan, paths, data)
    if not apply:
        print("\nDry run: nothing was written. Re-run with --apply.")
        return {"plan": plan}

    from backend.store import backup_set, reconcile
    from backend.store.db import CausalityStore
    store = CausalityStore(paths[cmap.ASSESSMENTS])
    try:
        backup = backup_set.backup_set(store)
        print(f"\nBackup set: {backup.directory}")
        print("Archived: " + ", ".join(archive(store, paths, data)))
        delete_rows(store, plan)
    finally:
        store.close()
    rebuild(paths, plan, data)
    store = CausalityStore(paths[cmap.ASSESSMENTS])
    try:
        report = reconcile.reconcile(store, min_age_s=0)
        print("\nReconcile:", report.counts or "clean",
              "(consistent)" if report.consistent else "(NOT consistent)")
        after = {t: dict(store.conn.execute(
            f"SELECT prefix, next_value FROM {t}").fetchall())
            for _a, t in ALLOCATORS}
    finally:
        store.close()
    for t, before in plan["allocators"].items():
        for prefix, nxt in before.items():
            if after[t].get(prefix, 0) < nxt:
                raise Refused(f"allocator {t}/{prefix} moved backwards")
    print("Id allocators: none moved backwards.")
    for logical, p in paths.items():
        print(f"  {os.path.basename(p)}: {os.path.getsize(p) / 1e6:.2f} MB")
    return {"plan": plan, "reconcile": report, "backup": backup.directory}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("data_dir")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--keep-aop", default="189")
    args = ap.parse_args()
    try:
        run(args.data_dir, args.apply, args.keep_aop)
    except Refused as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
