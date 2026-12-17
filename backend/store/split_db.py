"""The one-time, resumable split of a legacy single-file database into the
three-file layout (database separation, rollout step 4).

Called from ``CausalityStore._init_split`` through ``prepare_layout`` BEFORE
anything opens the main file for a schema check. It looks at the files on disk
and does one of:

========================  =====================================================
main file                 what happens
========================  =====================================================
absent                    nothing, except finishing an interrupted publish
split (``split_state``)   nothing (a second run is a no-op); leftover staging
                          directory and file modes are tidied
legacy single file        the split below
anything else             nothing (the store's own checks decide)
========================  =====================================================

The split never works in place. The legacy file is only ever read (after one
CHECKPOINT that folds its write-ahead log in) and finally RENAMED, never
deleted:

1. probe the legacy file read-only; refuse (fail closed) if it is older or newer
   than this code's migration chain, or the disk cannot hold backup + staging;
2. CHECKPOINT it (a plain read-write open; a running server holding the file
   makes this fail, which is the right refusal) and take its SHA-256;
3. BACKUP SET first: a copy of the file (and any ``.wal``, and the secrets file)
   with a hash manifest, under one timestamp (``backup_set.backup_files``);
4. STAGE: in ``<main>.split-staging/`` create the three files under their final
   NAMES (so catalogue names are identical) by running the FULL DDL and the whole
   migration chain on empty files, so primary keys, UNIQUE(ker_id, version),
   defaults and the four foreign keys all exist (never CREATE TABLE AS SELECT).
   Empty the rows the chain seeded, ATTACH the legacy file READ_ONLY as ``old``
   and copy table by table, parents first, with
   ``INSERT INTO x (named columns) SELECT named columns FROM old.x``. It is pure
   SQL, so nothing crosses into Python and the TIMESTAMPTZ conversion that needs
   pytz (migration 2's workaround) is never involved;
5. VERIFY every table: row count and an order-independent content hash
   (``sum(hash(columns in sorted name order))``) on both sides. Any difference
   raises ``SplitVerificationError`` and nothing is published;
6. write the durable ``split_complete`` marker row LAST, CHECKPOINT the three
   staged files and close;
7. PUBLISH, each step decided by what is on disk so it can resume: make the
   legacy file read-only (a stray single-file server cannot write to it), move
   the staged siblings into place, hard-link the legacy file to
   ``<main>.pre-split-<timestamp>`` and ``os.replace`` the staged main over the
   main path (atomic, main is never missing), set the preserved file to 0600,
   remove the staging directory.

Special tables
--------------
* ``statement_id_seq``: the single legacy allocator is PARTITIONED into the
  three per-file allocators (PJ -> users ``project_id_seq``; ``PS*`` -> statements
  ``statement_id_seq``; the rest -> assessments ``public_id_seq``) so no counter
  restarts at 1 and no public id is ever issued twice.
* ``user_validations``: the table gains ``legacy_session``. ``user_session`` is
  copied unchanged and stays NOT NULL (it is the voter key of the tally and of
  the latest-vote-per-voter rule, and 100 % of the real rows are 'ui-user' or
  'anonymous'). ``legacy_session`` carries the same raw value when it is NOT a
  ``users.id`` and is NULL for a genuine user id. It is a marker, not a move: a
  later step can blank ``user_session`` where ``legacy_session`` is set.
* ``users.api_key_encrypted``: v2 blobs are written to the secrets store and
  fsynced BEFORE the users rows are copied, and are copied as NULL. A value in
  another (legacy) format is copied unchanged and stays for
  scripts/migrate_secrets.py. The users hash excludes that column; a separate
  count checks no key was lost.
* ``schema_meta``: the legacy versions are copied into each file, filtered by
  each migration's ``dbs`` (so ``is applied`` is recorded per file). No migration
  runs on the real data.

Crash safety
------------
``STEP_HOOK(name)`` is called after every step (tests raise from it). Before the
publish phase the legacy layout is untouched and fully usable, and the next
start rebuilds the staging directory from scratch (it is derived data, the only
thing ever removed). From the publish phase on the next start resumes. A second
run after completion finds ``split_state`` in the main file and does nothing.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from backend.store import catalogue_map as cmap

log = logging.getLogger(__name__)

STAGING_SUFFIX = ".split-staging"
MARKER_KEY = "split_complete"

#: Test seam: called with a step name after each step. Raising from it injects a
#: crash at that boundary.
STEP_HOOK: Callable[[str], None] | None = None


class SplitVerificationError(RuntimeError):
    """A table did not copy faithfully (count or content hash differs)."""


def _hook(step: str) -> None:
    if STEP_HOOK is not None:
        STEP_HOOK(step)


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _incomplete(msg: str):
    from backend.store.db import SplitSetIncomplete
    return SplitSetIncomplete(msg)


def _staging_dir(main: str) -> Path:
    p = Path(main)
    return p.with_name(p.name + STAGING_SUFFIX)


def _stamp() -> str:
    return f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"


def _sha(path: str | os.PathLike) -> str:
    from backend.store.backup_set import sha256_file
    return sha256_file(path)


def _fsync_dir(path: str | os.PathLike) -> None:
    try:
        fd = os.open(str(path), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _move(src: str, dst: str) -> None:
    """os.replace, falling back to copy + replace across filesystems."""
    try:
        os.replace(src, dst)
    except OSError:
        tmp = dst + ".moving"
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
        os.unlink(src)


# ── probing ──────────────────────────────────────────────────────────────────

def _probe(main: str) -> tuple[str, bool]:
    """Classify the main file read-only: ('legacy'|'split'|'other'|'unknown',
    split_complete)."""
    try:
        con = duckdb.connect(main, read_only=True)
    except Exception as exc:   # noqa: BLE001 - locked or unreadable: the store's own open reports it
        log.debug("split probe could not open %s: %s", main, exc)
        return "unknown", False
    try:
        names = {r[0] for r in con.execute(
            "SELECT table_name FROM duckdb_tables() WHERE NOT internal AND "
            "database_name = current_database() AND schema_name = 'main'"
        ).fetchall()}
        if "split_state" in names:
            done = bool(con.execute(
                "SELECT count(*) FROM split_state WHERE key = ?",
                [MARKER_KEY]).fetchone()[0])
            return "split", done
        foreign = {t for t in names
                   if cmap.TABLE_FILE.get(t) in (cmap.STATEMENTS, cmap.USERS)}
        if foreign:
            return "legacy", False
        return "other", False
    except Exception as exc:   # noqa: BLE001
        log.debug("split probe failed on %s: %s", main, exc)
        return "unknown", False
    finally:
        con.close()


def _read_marker(path: str) -> dict | None:
    """The split_complete marker of a (staged) main file, or None."""
    if not os.path.exists(path):
        return None
    try:
        con = duckdb.connect(path, read_only=True)
    except Exception:   # noqa: BLE001
        return None
    try:
        row = con.execute("SELECT value FROM split_state WHERE key = ?",
                          [MARKER_KEY]).fetchone()
        return json.loads(row[0]) if row else None
    except Exception:   # noqa: BLE001 - no table or no row: not complete
        return None
    finally:
        con.close()


# ── entry point ──────────────────────────────────────────────────────────────

def prepare_layout(paths) -> None:
    """Split a legacy single file if that is what is on disk (see module doc)."""
    main = paths.assessments
    if main == ":memory:":
        return
    stg = _staging_dir(main)
    if not os.path.exists(main):
        _resume_without_main(paths, stg)
        return
    kind, done = _probe(main)
    if kind == "split":
        if done:
            _housekeeping(main, stg)
        return
    if kind != "legacy":
        return
    siblings = [p for p in (paths.statements, paths.users) if os.path.exists(p)]
    marker = _read_marker(str(stg / os.path.basename(main)))
    if siblings:
        # Siblings beside a legacy main: only a publish that was interrupted
        # explains it, and only with a valid staged marker for THIS legacy file.
        if marker and not os.path.exists(main + ".wal") and (
                _sha(main) == marker.get("legacy_sha256")):
            _publish(paths, stg, marker)
            return
        raise _incomplete(
            f"{', '.join(siblings)} exist beside a single-file database "
            f"{main}, and there is no valid staged split to resume. Ponder "
            "will not guess which is current; restore the set or move the "
            "stray file(s) away.")
    _split_legacy(paths, stg, marker)


def _resume_without_main(paths, stg: Path) -> None:
    """Crash inside the rename-then-replace fallback: the legacy file is
    already preserved and the staged main is waiting."""
    staged = stg / os.path.basename(paths.assessments)
    marker = _read_marker(str(staged))
    if not marker:
        return
    pre = paths.assessments + ".pre-split-" + marker["timestamp"]
    if os.path.exists(pre):
        log.warning("Resuming an interrupted split publish for %s",
                    paths.assessments)
        _publish(paths, stg, marker)


def _housekeeping(main: str, stg: Path) -> None:
    """After a completed split: leftover staging directory, preserved file mode."""
    pat = re.compile(re.escape(os.path.basename(main))
                     + r"\.pre-split-\d{8}T\d{6}Z$")
    for p in Path(main).parent.iterdir():
        if p.is_file() and pat.match(p.name) and (p.stat().st_mode & 0o077):
            os.chmod(p, 0o600)
    if stg.exists():
        shutil.rmtree(stg, ignore_errors=True)


# ── legacy preconditions ─────────────────────────────────────────────────────

def _legacy_versions(main: str) -> set[int]:
    try:
        con = duckdb.connect(main, read_only=True)
    except Exception as exc:   # noqa: BLE001
        raise _incomplete(
            f"Cannot open {main} to read it ({exc}). Is a Ponder server still "
            "running on it? Stop it first; nothing was changed.") from exc
    try:
        has = con.execute(
            "SELECT count(*) FROM duckdb_tables() WHERE table_name = "
            "'schema_meta' AND database_name = current_database()"
        ).fetchone()[0]
        if not has:
            return set()
        return {int(r[0]) for r in con.execute(
            "SELECT version FROM schema_meta").fetchall()}
    finally:
        con.close()


def _check_preconditions(main: str) -> None:
    from backend.store.db import (
        _MIGRATIONS, SchemaVersionTooNew, code_schema_version,
        load_migration_modules)
    load_migration_modules()
    have = _legacy_versions(main)
    ceiling = code_schema_version()
    if have and max(have) > ceiling:
        raise SchemaVersionTooNew(
            f"The single-file database is at schema version {max(have)} but "
            f"this code knows only up to {ceiling}; it will not be split.")
    missing = sorted({m.version for m in _MIGRATIONS} - have)
    if missing:
        raise _incomplete(
            f"The single-file database has not applied migration(s) {missing}. "
            "Start Ponder once with PONDER_SPLIT_DB=0 to migrate it, then "
            "remove the flag to split it.")
    size = os.path.getsize(main)
    free = shutil.disk_usage(os.path.dirname(os.path.abspath(main))).free
    if free < int(size * 2.2) + (64 << 20):
        raise _incomplete(
            f"Not enough free disk to split {main}: {free} bytes free, about "
            f"{int(size * 2.2)} needed for the backup and the staged files.")


# ── the split ────────────────────────────────────────────────────────────────

def _split_legacy(paths, stg: Path, marker: dict | None) -> None:
    main = paths.assessments
    wal = main + ".wal"
    # An earlier attempt got as far as a valid staged set and nothing changed
    # since: go straight to publishing it.
    if (marker and not os.path.exists(wal)
            and _sha(main) == marker.get("legacy_sha256")):
        log.info("Resuming a staged split of %s", main)
        _publish(paths, stg, marker)
        return
    if stg.exists():
        shutil.rmtree(stg)          # derived data only; legacy is never touched
    _check_preconditions(main)
    _hook("probe")
    legacy_sha = _checkpoint_and_hash(main)
    _hook("checkpoint")
    backup_dir = _backup_legacy(paths, legacy_sha)
    _hook("backup_manifest")
    stamp = _stamp()
    marker = _build_staging(paths, stg, legacy_sha, backup_dir, stamp)
    _publish(paths, stg, marker)


def _checkpoint_and_hash(main: str) -> str:
    try:
        os.chmod(main, 0o600)       # a previous attempt may have set 0400
        con = duckdb.connect(main)
    except Exception as exc:   # noqa: BLE001
        raise _incomplete(
            f"Cannot open {main} for writing to checkpoint it before the "
            f"split ({exc}). Is a Ponder server still running on it? Stop it "
            "first; nothing was changed.") from exc
    try:
        con.execute("CHECKPOINT")
    finally:
        con.close()
    if os.path.exists(main + ".wal") and os.path.getsize(main + ".wal"):
        raise _incomplete(f"{main}.wal is still present after a checkpoint")
    return _sha(main)


def _backup_legacy(paths, legacy_sha: str) -> str:
    from backend.store.backup_set import MANIFEST, backup_files
    from backend.store.secrets_store import secrets_path_for
    main = paths.assessments
    label = os.path.basename(main) + ".pre-split-backup"
    parent = Path(main).resolve().parent
    # Reuse a backup from an earlier attempt when it holds exactly this file.
    for d in sorted(parent.glob(label + "-*")):
        mp = d / MANIFEST
        if d.is_dir() and mp.exists():
            try:
                m = json.loads(mp.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if any(e["role"] == "legacy" and e["sha256"] == legacy_sha
                   for e in m.get("files", [])):
                return str(d)
    res = backup_files(
        [("legacy", main), ("wal:legacy", main + ".wal"),
         ("secrets", secrets_path_for(main))],
        str(parent), label=label,
        extra={"split": False, "purpose": "pre-split backup of the single file"})
    _hook("backup_copied")
    return res.directory


class _Shim:
    """What ``split_apply_ddl`` and ``run_split_migrations`` need from a store:
    a connection, the catalogue names and target-first cursors."""

    def __init__(self, conn, main_cat: str) -> None:
        self._conn = conn
        self._catalog = {cmap.ASSESSMENTS: main_cat,
                         cmap.STATEMENTS: cmap.ALIAS[cmap.STATEMENTS],
                         cmap.USERS: cmap.ALIAS[cmap.USERS]}

    def _search_path_stmt(self, first: str) -> str:
        from backend.store.db import CausalityStore
        return CausalityStore._search_path_stmt(self, first)

    def _cursor_for(self, logical: str):
        cur = self._conn.cursor()
        cur.execute(self._search_path_stmt(logical))
        return cur


#: Tables with foreign keys, parents first. Everything else follows, any order.
_PARENTS_FIRST = ("users", "projects", "project_members", "sessions", "statement")

#: Legacy columns of user_validations (the split adds legacy_session).
_VALIDATION_COLS = ("id", "evaluation_id", "user_session", "statement_id",
                    "action", "rationale", "timestamp")


def _build_staging(paths, stg: Path, legacy_sha: str, backup_dir: str,
                   stamp: str) -> dict:
    from backend.store import accounts as acc
    from backend.store.db import (
        check_main_catalogue, run_split_migrations, split_apply_ddl)
    from backend.store.secrets_store import SecretsStore, secrets_path_for

    main = paths.assessments
    names = {l: os.path.basename(paths.for_file(l)) for l in cmap.ALL_DBS}
    if len(set(names.values())) != 3:
        raise _incomplete("the three database files need distinct file names")
    stg.mkdir(mode=0o700, parents=True)
    st = {l: str(stg / names[l]) for l in cmap.ALL_DBS}
    con = duckdb.connect(st[cmap.ASSESSMENTS])
    try:
        main_cat = con.execute("SELECT current_database()").fetchone()[0]
        check_main_catalogue(main_cat)
        for logical in (cmap.STATEMENTS, cmap.USERS):
            con.execute(f"ATTACH ? AS {cmap.ALIAS[logical]}", [st[logical]])
        shim = _Shim(con, main_cat)
        cats = shim._catalog
        # The FULL DDL and the whole migration chain, on empty files: every
        # constraint a fresh install has. Nothing is created by CTAS.
        split_apply_ddl(shim)
        run_split_migrations(shim)
        _hook("staged_ddl")
        _clear_rows(con, cats)
        con.execute("ATTACH ? AS old (READ_ONLY)", [main])

        legacy_tables = [r[0] for r in con.execute(
            "SELECT table_name FROM duckdb_tables() WHERE database_name = "
            "'old' AND schema_name = 'main' AND NOT internal").fetchall()]
        legacy_tables = [t for t in legacy_tables if t not in cmap.DROPPED_TABLES]
        for t in legacy_tables:
            if t != "schema_meta" and t not in cmap.TABLE_FILE:
                raise _incomplete(
                    f"the single-file database has a table {t!r} that "
                    "backend/store/catalogue_map.py does not place in a file; "
                    "it will not be split")
            if t in cmap.TRANSIENT:
                raise _incomplete(
                    f"the single-file database has the transient table {t!r}: "
                    "a migration was interrupted. Start it once with "
                    "PONDER_SPLIT_DB=0 to finish it.")
        order = ([t for t in _PARENTS_FIRST if t in legacy_tables]
                 + sorted(t for t in legacy_tables
                          if t not in _PARENTS_FIRST
                          and t not in ("schema_meta", "statement_id_seq")))

        secrets_moved = _move_keys_to_secrets(
            con, SecretsStore(secrets_path_for(main)), acc)
        _hook("secrets_written")

        report: dict[str, dict] = {}
        for t in order:
            _copy_table(con, cats, t, secrets_moved)
            _hook(f"copied:{t}")
        if "statement_id_seq" in legacy_tables:
            _partition_allocator(con, cats)
        _hook("seq_partitioned")
        _copy_schema_meta(con, cats)
        _hook("schema_meta_copied")

        for t in order:
            report[t] = _verify_table(con, cats, t)
        if "statement_id_seq" in legacy_tables:
            report["statement_id_seq"] = _verify_allocator(con, cats)
        report["schema_meta"] = _verify_schema_meta(con, cats)
        _verify_keys(con, cats, secrets_moved, SecretsStore(secrets_path_for(main)))
        _hook("verified")

        marker = {
            "legacy_sha256": legacy_sha,
            "legacy_name": os.path.basename(main),
            "timestamp": stamp,
            "pre_split_name": os.path.basename(main) + ".pre-split-" + stamp,
            "backup_dir": backup_dir,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "tables": report,
        }
        # The marker is the LAST row written.
        cur = con.cursor()
        cur.execute(
            f"INSERT INTO {_q(cats[cmap.ASSESSMENTS])}.main.split_state "
            "(key, value, written_at) VALUES (?, ?, ?)",
            [MARKER_KEY, json.dumps(marker, sort_keys=True),
             datetime.now(timezone.utc)])
        cur.close()
        _hook("marker_written")
        con.execute("DETACH old")
        for logical in cmap.ALL_DBS:
            con.execute(f"CHECKPOINT {_q(cats[logical])}")
    finally:
        con.close()
    for p in st.values():
        os.chmod(p, 0o600)
        if os.path.exists(p + ".wal"):
            raise _incomplete(f"{p}.wal remains after the staging checkpoint")
    _hook("staging_checkpointed")
    return marker


def _clear_rows(con, cats: dict) -> None:
    """Remove the rows the migration chain seeded, children before parents."""
    rows = con.execute(
        "SELECT database_name, table_name FROM duckdb_tables() WHERE NOT "
        "internal AND schema_name = 'main' AND database_name IN (?,?,?)",
        [cats[cmap.ASSESSMENTS], cats[cmap.STATEMENTS], cats[cmap.USERS]]
    ).fetchall()
    first = ["sessions", "project_members", "projects", "users"]
    rows = ([r for r in rows if r[1] not in first]
            + [r for name in first for r in rows if r[1] == name])
    for db, t in rows:
        con.execute(f"DELETE FROM {_q(db)}.main.{_q(t)}")


def _columns(con, db: str, table: str) -> list[str]:
    return [r[0] for r in con.execute(
        "SELECT column_name FROM duckdb_columns() WHERE database_name = ? AND "
        "schema_name = 'main' AND table_name = ? ORDER BY column_index",
        [db, table]).fetchall()]


def _move_keys_to_secrets(con, store, acc) -> dict[str, str]:
    """v2 key blobs go to the secrets store (fsynced) before users is copied."""
    rows = con.execute(
        "SELECT id, api_key_encrypted FROM old.main.users "
        "WHERE api_key_encrypted IS NOT NULL").fetchall()
    movable = {str(u): str(b) for u, b in rows if acc.is_encrypted(b)}
    if len(rows) != len(movable):
        log.warning("%d saved key(s) are not in the v2 format; the split copies "
                    "them unchanged. Run scripts/migrate_secrets.py",
                    len(rows) - len(movable))
    if movable:
        store.add_missing(movable)
    return movable


def _copy_table(con, cats: dict, t: str, secrets_moved: dict) -> None:
    logical = cmap.TABLE_FILE[t]
    cat = cats[logical]
    legacy_cols = _columns(con, "old", t)
    target_cols = set(_columns(con, cat, t))
    extra = [c for c in legacy_cols if c not in target_cols]
    if extra:
        raise _incomplete(f"legacy table {t} has column(s) {extra} that the "
                          "split schema does not")
    cols = ", ".join(_q(c) for c in legacy_cols)
    sel = cols
    params: list = []
    ins_cols = cols
    if t == "users":
        sel = ", ".join(
            "CASE WHEN list_contains(?::VARCHAR[], id) THEN NULL ELSE "
            "api_key_encrypted END" if c == "api_key_encrypted" else _q(c)
            for c in legacy_cols)
        params = [sorted(secrets_moved)]
    elif t == "user_validations":
        ins_cols = cols + ", legacy_session"
        sel = cols + (", CASE WHEN user_session IN (SELECT id FROM "
                      "old.main.users) THEN NULL ELSE user_session END")
    cur = con.cursor()
    try:
        cur.execute(cmap_search(cats, logical))
        cur.execute(
            f"INSERT INTO {_q(cat)}.main.{_q(t)} ({ins_cols}) "
            f"SELECT {sel} FROM old.main.{_q(t)}", params)
    finally:
        cur.close()


def cmap_search(cats: dict, first: str) -> str:
    order = [first] + [f for f in cmap.ALL_DBS if f != first]
    path = ",".join(f"{_q(cats[f])}.main" for f in order)
    return "SET search_path = '" + path.replace("'", "''") + "'"


def _partition_allocator(con, cats: dict) -> None:
    """Split the legacy single allocator into the three per-file ones."""
    targets = (
        ("prefix = 'PJ'", cats[cmap.USERS], "project_id_seq"),
        ("prefix LIKE 'PS%'", cats[cmap.STATEMENTS], "statement_id_seq"),
        ("prefix <> 'PJ' AND prefix NOT LIKE 'PS%'", cats[cmap.ASSESSMENTS],
         "public_id_seq"),
    )
    for cond, cat, table in targets:
        con.execute(
            f"INSERT INTO {_q(cat)}.main.{_q(table)} (prefix, next_value) "
            f"SELECT prefix, next_value FROM old.main.statement_id_seq "
            f"WHERE {cond}")


def _copy_schema_meta(con, cats: dict) -> None:
    from backend.store.db import _MIGRATIONS
    for logical in cmap.ALL_DBS:
        versions = sorted(m.version for m in _MIGRATIONS if logical in m.dbs)
        con.execute(f"DELETE FROM {_q(cats[logical])}.main.schema_meta")
        con.execute(
            f"INSERT INTO {_q(cats[logical])}.main.schema_meta "
            "(version, applied_at, description) SELECT version, applied_at, "
            "description FROM old.main.schema_meta WHERE list_contains("
            "?::INTEGER[], version)", [versions])


# ── verification ─────────────────────────────────────────────────────────────

def _fingerprint(con, rel: str, cols: list[str]) -> tuple[int, int]:
    if not cols:
        n = con.execute(f"SELECT count(*) FROM {rel}").fetchone()[0]
        return int(n), 0
    args = ", ".join(_q(c) for c in sorted(cols))
    n, h = con.execute(
        f"SELECT count(*), coalesce(sum(hash({args})::HUGEINT), 0) FROM {rel}"
    ).fetchone()
    return int(n), int(h)


def _verify_table(con, cats: dict, t: str) -> dict:
    cat = cats[cmap.TABLE_FILE[t]]
    cols = _columns(con, "old", t)
    if t == "users":
        cols = [c for c in cols if c != "api_key_encrypted"]
    if t == "user_validations":
        cols = list(_VALIDATION_COLS)
    old = _fingerprint(con, f"old.main.{_q(t)}", cols)
    new = _fingerprint(con, f"{_q(cat)}.main.{_q(t)}", cols)
    if old != new:
        raise SplitVerificationError(
            f"table {t}: legacy has {old[0]} rows (hash {old[1]}), the split "
            f"has {new[0]} rows (hash {new[1]}); nothing was published")
    out = {"count": old[0], "hash": str(old[1])}
    if t == "user_validations":
        out["legacy_session"] = int(con.execute(
            f"SELECT count(*) FROM {_q(cat)}.main.user_validations "
            "WHERE legacy_session IS NOT NULL").fetchone()[0])
        # Whatever is NOT a user id must be marked, and nothing else.
        bad = con.execute(
            f"SELECT count(*) FROM {_q(cat)}.main.user_validations v WHERE "
            "(legacy_session IS NULL) = (user_session NOT IN (SELECT id FROM "
            "old.main.users))").fetchone()[0]
        if bad:
            raise SplitVerificationError(
                f"user_validations: legacy_session is wrong on {bad} row(s)")
    return out


def _verify_allocator(con, cats: dict) -> dict:
    old = _fingerprint(con, "old.main.statement_id_seq",
                       ["prefix", "next_value"])
    n = h = 0
    for logical, table in ((cmap.ASSESSMENTS, "public_id_seq"),
                           (cmap.STATEMENTS, "statement_id_seq"),
                           (cmap.USERS, "project_id_seq")):
        cn, ch = _fingerprint(
            con, f"{_q(cats[logical])}.main.{_q(table)}", ["prefix", "next_value"])
        n, h = n + cn, h + ch
    if (n, h) != old:
        raise SplitVerificationError(
            f"statement_id_seq: legacy {old}, the three allocators {(n, h)}")
    return {"count": n, "hash": str(h)}


def _verify_schema_meta(con, cats: dict) -> dict:
    total = 0
    for logical in cmap.ALL_DBS:
        got = {int(r[0]) for r in con.execute(
            f"SELECT version FROM {_q(cats[logical])}.main.schema_meta"
        ).fetchall()}
        from backend.store.db import _MIGRATIONS
        want = {m.version for m in _MIGRATIONS if logical in m.dbs}
        if got != want:
            raise SplitVerificationError(
                f"schema_meta of the {logical} file holds {sorted(got)}, "
                f"expected {sorted(want)}")
        total += len(got)
    return {"count": total}


def _verify_keys(con, cats: dict, moved: dict, store) -> None:
    legacy_n = con.execute("SELECT count(*) FROM old.main.users WHERE "
                           "api_key_encrypted IS NOT NULL").fetchone()[0]
    kept = con.execute(
        f"SELECT count(*) FROM {_q(cats[cmap.USERS])}.main.users WHERE "
        "api_key_encrypted IS NOT NULL").fetchone()[0]
    in_store = sum(1 for u, b in moved.items() if store.get(u) == b)
    if legacy_n != kept + in_store:
        raise SplitVerificationError(
            f"saved keys: {legacy_n} in the legacy file but {kept} copied and "
            f"{in_store} in the secrets store")


# ── publish ──────────────────────────────────────────────────────────────────

def _publish(paths, stg: Path, marker: dict) -> None:
    """Put the staged set in place. Every step is decided by file state."""
    main = paths.assessments
    pre = main + ".pre-split-" + marker["timestamp"]
    staged = {l: str(stg / os.path.basename(paths.for_file(l)))
              for l in cmap.ALL_DBS}
    if os.path.exists(main):
        if not os.path.exists(pre):
            if _sha(main) != marker["legacy_sha256"]:
                raise _incomplete(
                    f"{main} changed after the split was staged; refusing to "
                    "publish. Remove the staging directory and start again.")
            if os.path.exists(main + ".wal"):
                raise _incomplete(f"{main}.wal exists; refusing to publish")
            # (i) nothing can write to the legacy file from here on.
            os.chmod(main, 0o400)
    _hook("legacy_locked")
    # (ii) siblings.
    for logical in (cmap.STATEMENTS, cmap.USERS):
        final, src = paths.for_file(logical), staged[logical]
        if os.path.exists(src):
            if os.path.exists(final):
                if _sha(final) != _sha(src):
                    raise _incomplete(f"{final} exists and differs from the "
                                      "staged file; refusing to overwrite it")
                os.unlink(src)
            else:
                _move(src, final)
    _fsync_dir(Path(main).parent)
    _hook("siblings_published")
    # (iii) preserve legacy, swap the new main in.
    if os.path.exists(main) and not os.path.exists(pre):
        try:
            os.link(main, pre)
        except OSError:
            os.rename(main, pre)        # short window; resume handles it
    _hook("legacy_preserved")
    if os.path.exists(staged[cmap.ASSESSMENTS]):
        if os.path.exists(main + ".wal"):
            raise _incomplete(f"{main}.wal would be replayed onto the new "
                              "main file; refusing")
        _move(staged[cmap.ASSESSMENTS], main)
    _hook("main_replaced")
    # (iv) preserved legacy file: restricted, never deleted.
    if os.path.exists(pre):
        os.chmod(pre, 0o600)
    _fsync_dir(Path(main).parent)
    # (v) the staging directory is the only thing ever removed.
    if stg.exists():
        shutil.rmtree(stg, ignore_errors=True)
    _hook("done")
    log.info("Split %s into three files; the single file is kept as %s",
             main, os.path.basename(pre))
