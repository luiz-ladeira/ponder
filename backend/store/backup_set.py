"""Backup and restore of the database SET (database separation, rollout step 4).

A split installation is three DuckDB files, the secrets file and the erasure
ledger (``<main file>.erasures``: user ids and dates, no personal data). They only
mean something together: an assessments file from Monday beside a users file
from Tuesday has statements and links that point at nothing. So a backup is one
set under one timestamp, taken while nothing is writing, with a manifest of
hashes that restore verifies BEFORE it puts anything back.

``backup_set(store)``
    1. takes the store's write gate (exclusive): waits for in-flight writers and
       open transactions, blocks new writers, raises ``BackupBusy`` on timeout;
    2. CHECKPOINTs every catalogue, so the data is in the files and (normally)
       no ``.wal`` remains; any ``.wal`` that is still there is copied too;
    3. copies each file, any ``.wal``, the secrets file and the erasure ledger into
       ``<dest>/<label>-<UTC timestamp>/`` (directory 0700, files 0600);
    4. writes ``manifest.json`` LAST (temp file, fsync, rename): file name, size,
       SHA-256, schema version per file, row count per table, split flag, git
       revision and the ``kek_id`` (the public id of the key-encryption key that
       protects the saved API keys; never the key). A directory without a manifest is not a backup;
    5. on any failure removes the partial directory.

``restore_set(backup_dir, target_dir)``
    Restores the WHOLE set only; restoring one file is refused (the manifest
    must list all of them, and every hash must match before any byte is copied).
    It refuses to overwrite files that exist unless ``force`` (then they are
    moved to ``<name>.replaced-<timestamp>``, never deleted) and refuses files
    that another process has open. Files are put back by temp name and
    ``os.replace``.

THE KEK IS NOT IN THE BACKUP. Key and ciphertext in one file would defeat the
encryption at rest, and backups are not encrypted yet. The admin downloads the
KEK separately (``POST /admin/kek/download``, re-authenticated). ``restore_set``
takes that file (``kek_file``): it must match the manifest's ``kek_id`` or the
restore is refused before anything is copied, and ``install_kek`` puts it at a
path OUTSIDE the data directory.

RULE: REPLAY ERASURES AFTER RESTORE. A restore brings back people who were
erased since the backup was taken. ``ERASURE_REPLAY_HOOKS`` is the list of
callables ``restore_set`` runs after the files are back and before the store is
opened for use; each is called with ``{role: path}`` of the restored files.
``erasure.py`` registers the tombstone replay there. The ledger in the backup is
first MERGED (union by user id) with any ledger already at the target, so the
replay sees every erasure known to either. Erasures made after the last backup
are lost if the volume is lost: those people must be erased again. After the hooks,
the consistency check (``reconcile``) is run in report mode on a READ-ONLY
attach of the restored files (opening a store would re-link lost links and
change the files after their hashes were verified). A manifest written by the
one-time split (roles ``legacy``/``wal:legacy``) is restored as the single file.

The write gate covers writers that use the store's cursors (everything in the
backend). A process that opens the files directly is not covered; the files are
locked by DuckDB for exactly that reason.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from backend.store import catalogue_map as cmap
from backend.store.write_gate import BackupBusy  # re-exported

log = logging.getLogger(__name__)

__all__ = ["BackupBusy", "BackupError", "BackupResult", "RestoreResult",
           "ERASURE_REPLAY_HOOKS", "backup_set", "backup_files", "verify_backup",
           "restore_set", "sha256_file", "list_backup_dirs"]

MANIFEST = "manifest.json"
ERASURES = "erasures"      # manifest role of the erasure ledger

#: Roles written by the one-time split's backup of the single file, and the
#: single-file roles restore_set treats them as.
_LEGACY_ROLES = {"legacy": cmap.ASSESSMENTS, "wal:legacy": "wal:" + cmap.ASSESSMENTS}

#: Callables ``hook(paths: dict[str, str])`` run by restore_set after the files
#: are back. erasure.py registers the tombstone replay.
ERASURE_REPLAY_HOOKS: list[Callable[[dict[str, str]], object]] = []


class BackupError(RuntimeError):
    """A backup could not be completed or a restore was refused."""


@dataclass
class BackupResult:
    directory: str
    manifest: dict
    files: list[str] = field(default_factory=list)


@dataclass
class RestoreResult:
    restored: dict[str, str]                 # role -> path
    moved_aside: list[str] = field(default_factory=list)
    replay_hooks_run: int = 0
    reconcile: object | None = None
    notes: list[str] = field(default_factory=list)
    kek_installed: str | None = None


def sha256_file(path: str | os.PathLike) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git_rev() -> str | None:
    try:
        root = Path(__file__).resolve().parents[2]
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root,
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() or None
    except Exception:   # noqa: BLE001 - provenance only
        return None


def _fsync_dir(path: str) -> None:
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _write_manifest(directory: str, manifest: dict) -> None:
    tmp = os.path.join(directory, MANIFEST + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, sort_keys=True)
        fh.flush()
        os.fsync(fh.fileno())
    os.chmod(tmp, 0o600)
    os.replace(tmp, os.path.join(directory, MANIFEST))
    _fsync_dir(directory)


def _new_dir(dest_dir: str, label: str) -> str:
    stamp = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    base = Path(dest_dir)
    base.mkdir(parents=True, exist_ok=True)
    for n in range(100):
        d = base / (f"{label}-{stamp}" + (f"-{n}" if n else ""))
        try:
            d.mkdir(mode=0o700)
        except FileExistsError:
            continue
        os.chmod(d, 0o700)
        return str(d)
    raise BackupError(f"could not create a backup directory under {dest_dir}")


def backup_files(files: list[tuple[str, str]], dest_dir: str, *,
                 label: str = "manual", extra: dict | None = None) -> BackupResult:
    """Copy ``[(role, path), ...]`` into a new timestamped directory with a
    hash manifest written last. No store involved: the one-time split uses it
    on the legacy file, which nobody is serving. Paths that do not exist are
    skipped (a missing ``.wal`` or secrets file). Removes the partial
    directory on any failure."""
    directory = _new_dir(dest_dir, label)
    try:
        entries = []
        copied: list[str] = []
        for role, src in files:
            if not src or not os.path.exists(src):
                continue
            name = os.path.basename(src)
            dst = os.path.join(directory, name)
            shutil.copyfile(src, dst)
            os.chmod(dst, 0o600)
            copied.append(dst)
            entries.append({"role": role, "name": name,
                            "size": os.path.getsize(dst),
                            "sha256": sha256_file(dst)})
            # The copy is hashed, then compared with the source it came from:
            # a source that changed under the copy is not a backup.
            if sha256_file(src) != entries[-1]["sha256"]:
                raise BackupError(f"{src} changed while it was being copied")
        manifest = {
            "format": 1,
            "label": label,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "git_rev": _git_rev(),
            "files": entries,
        }
        manifest.update(extra or {})
        _write_manifest(directory, manifest)
    except BaseException:
        shutil.rmtree(directory, ignore_errors=True)
        raise
    return BackupResult(directory=directory, manifest=manifest, files=copied)


def _checkpoint(store) -> None:
    """CHECKPOINT every catalogue. The write gate is held, so no writer is
    running. A single file is checkpointed on the OWNING connection: from a
    fresh cursor a plain CHECKPOINT is refused with "other write transactions
    active" (the owning connection's own transaction counts as one), and FORCE
    CHECKPOINT would wait for it for ever. A split store checkpoints each
    catalogue by name. Anything not folded in stays in the ``.wal``, which the
    backup copies as well."""
    if getattr(store, "_split", False):
        store.checkpoint_all()
        return
    try:
        store._conn.execute("CHECKPOINT")
    except Exception as exc:   # noqa: BLE001 - the .wal is copied as well
        log.warning("CHECKPOINT before the backup failed: %s", exc)


def _kek_id() -> str | None:
    """The public id of the configured KEK, or None when there is none."""
    from backend.store import accounts
    try:
        return accounts.kek_id()
    except Exception:   # noqa: BLE001 - no key configured; the manifest says None
        return None


def _row_counts(store) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    cur = store._conn.cursor()
    try:
        tables = cur.execute(
            "SELECT database_name, table_name FROM duckdb_tables() "
            "WHERE NOT internal AND schema_name = 'main' "
            "ORDER BY 1, 2").fetchall()
        for db, name in tables:
            n = cur.execute(
                f'SELECT count(*) FROM "{db}".main."{name}"').fetchone()[0]
            out.setdefault(db, {})[name] = int(n)
    finally:
        cur.close()
    return out


def _schema_versions(store) -> dict[str, int]:
    from backend.store.db import schema_version
    cur = store._conn.cursor()
    try:
        if getattr(store, "_split", False):
            return {f: schema_version(cur, store._catalog[f])
                    for f in cmap.ALL_DBS}
        return {cmap.ASSESSMENTS: schema_version(cur)}
    finally:
        cur.close()


def _db_files(store) -> tuple[str, list[tuple[str, str]]]:
    """The main file's path and ``[(role, path), ...]`` for every file of the store."""
    if getattr(store, "_split", False):
        paths = store._paths
        return paths.assessments, [(r, paths.for_file(r)) for r in cmap.ALL_DBS]
    return store._path, [(cmap.ASSESSMENTS, store._path)]


def backups_dir(store) -> str | None:
    """Where ``backup_set`` writes by default; None for an in-memory database."""
    main, _roles = _db_files(store)
    if main == ":memory:":
        return None
    return str(Path(main).resolve().parent / "backups")


def list_backups(dest: str) -> list[dict]:
    """The manifests of the backups under ``dest`` (see ``list_backup_dirs``)."""
    return [m for _name, m in list_backup_dirs(dest)]


def list_backup_dirs(dest: str) -> list[tuple[str, dict]]:
    """``[(directory name, manifest), ...]`` of the backups under ``dest``. A
    directory counts when its ``manifest.json`` parses as JSON with a
    ``created_at`` date; anything else is skipped, because it is not a backup.
    Hashes are NOT checked here."""
    out: list[tuple[str, dict]] = []
    try:
        entries = sorted(os.scandir(dest), key=lambda e: e.name)
    except OSError:
        return out
    for ent in entries:
        if not ent.is_dir():
            continue
        try:
            manifest = json.loads(Path(ent.path, MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(manifest, dict):
            continue
        try:
            datetime.fromisoformat(manifest["created_at"])
        except (KeyError, TypeError, ValueError):
            continue
        out.append((ent.name, manifest))
    return out


def backup_set(store, dest_dir: str | None = None, label: str = "manual",
               *, gate_timeout: float = 60.0) -> BackupResult:
    """Take a consistent backup of every file of ``store`` (see module doc)."""
    split = bool(getattr(store, "_split", False))
    main, roles = _db_files(store)
    if main == ":memory:":
        raise BackupError("an in-memory database has no files to back up")
    dest = dest_dir or backups_dir(store)
    with store._gate.exclusive(timeout=gate_timeout):
        _checkpoint(store)
        files: list[tuple[str, str]] = []
        for role, path in roles:
            files.append((role, path))
            files.append((f"wal:{role}", path + ".wal"))
        files.append(("secrets", getattr(store.secrets, "path", None)))
        from backend.store import erasure
        files.append((ERASURES, erasure._ledger_path(main)))
        extra = {"split": split, "kek_id": _kek_id(),
                 "schema_versions": _schema_versions(store),
                 "row_counts": _row_counts(store)}
        result = backup_files(files, dest, label=label, extra=extra)
    log.info("Backup set written to %s (%d files)", result.directory,
             len(result.manifest["files"]))
    return result


def verify_backup(backup_dir: str) -> dict:
    """Check every hash in the manifest; return the manifest. Raises
    BackupError on a missing manifest, a missing file, or a hash mismatch."""
    mpath = os.path.join(backup_dir, MANIFEST)
    if not os.path.exists(mpath):
        raise BackupError(f"{backup_dir} has no {MANIFEST}: not a complete backup")
    manifest = json.loads(Path(mpath).read_text(encoding="utf-8"))
    for ent in manifest.get("files", []):
        p = os.path.join(backup_dir, ent["name"])
        if not os.path.exists(p):
            raise BackupError(f"backup file {ent['name']} is missing")
        if sha256_file(p) != ent["sha256"]:
            raise BackupError(
                f"backup file {ent['name']} does not match its recorded hash; "
                "refusing to restore from it")
    return manifest


def _copy_private(src: str, dst: str | os.PathLike) -> None:
    """Copy ``src`` to a NEW file ``dst`` that is mode 0600 from creation: the
    umask-dependent mode of ``shutil.copyfile`` would leave the data readable
    by other local users until a later chmod."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0)
    try:
        os.unlink(dst)          # a leftover from an interrupted restore
    except FileNotFoundError:
        pass
    fd = os.open(dst, flags, 0o600)
    with os.fdopen(fd, "wb") as out, open(src, "rb") as inp:
        shutil.copyfileobj(inp, out, 1 << 20)
        out.flush()
        os.fsync(out.fileno())
    os.chmod(dst, 0o600)


def _in_use(path: str) -> bool:
    """True when another process holds this DuckDB file open."""
    import duckdb
    try:
        duckdb.connect(path).close()
        return False
    except Exception:   # noqa: BLE001 - any failure to open for write means 'in use'
        return True


def restore_set(backup_dir: str, target_dir: str, *,
                replay_hook: Callable[[dict[str, str]], None] | None = None,
                force: bool = False, check: bool = True,
                kek_file: str | None = None,
                install_kek: str | None = None) -> RestoreResult:
    """Put a verified backup set back into ``target_dir`` (see module doc).
    ``kek_file`` is checked against the manifest's ``kek_id`` before anything is
    copied; ``install_kek`` copies it to a path outside the data directory."""
    manifest = verify_backup(backup_dir)
    notes: list[str] = []
    kek = _check_kek(manifest, kek_file, install_kek, force, notes)
    # The split's own pre-split backup (split_db._backup_legacy) names the one
    # file "legacy" (and "wal:legacy"): it IS the single-file set, so it is
    # restored under the single-file roles.
    entries = [dict(e, role=_LEGACY_ROLES.get(e["role"], e["role"]))
               for e in manifest["files"]]
    roles = {e["role"] for e in entries}
    want = set(cmap.ALL_DBS) if manifest.get("split") else {cmap.ASSESSMENTS}
    if not want <= roles:
        raise BackupError(
            "the manifest does not list every database file of the set "
            f"(missing {sorted(want - roles)}); a single file is never restored "
            "on its own")
    target = Path(target_dir)
    if not target.exists():
        # Holds password hashes and wrapped keys: private from the first byte.
        target.mkdir(mode=0o700, parents=True)
        os.chmod(target, 0o700)
    stamp = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    result = RestoreResult(restored={}, notes=notes)
    # The ledger is merged, never replaced, so it is not "in the way".
    existing = [target / e["name"] for e in entries if e["role"] != ERASURES
                and (target / e["name"]).exists()]
    if existing and not force:
        raise BackupError(
            "refusing to overwrite " + ", ".join(p.name for p in existing)
            + "; pass force=True to move them aside first")
    for p in existing:
        if p.name.endswith(".duckdb") and _in_use(str(p)):
            raise BackupError(f"{p} is open in another process; stop it first")
    for p in existing:
        aside = p.with_name(f"{p.name}.replaced-{stamp}")
        os.replace(p, aside)
        result.moved_aside.append(str(aside))
    # A stale .wal beside a restored file would be replayed onto it.
    for e in entries:
        if e["role"] in want:
            stale = target / (e["name"] + ".wal")
            if stale.exists():
                aside = stale.with_name(f"{stale.name}.replaced-{stamp}")
                os.replace(stale, aside)
                result.moved_aside.append(str(aside))
    for e in entries:
        if e["role"] == ERASURES:
            continue
        src = os.path.join(backup_dir, e["name"])
        tmp = target / (e["name"] + ".restoring")
        _copy_private(src, tmp)
        if sha256_file(tmp) != e["sha256"]:
            tmp.unlink()
            raise BackupError(f"{e['name']} changed while it was restored")
        os.replace(tmp, target / e["name"])
        result.restored[e["role"]] = str(target / e["name"])
    from backend.store import erasure   # registers the replay (import side effect)
    ledger = [e for e in entries if e["role"] == ERASURES]
    if ledger and cmap.ASSESSMENTS in result.restored:
        dest = erasure._ledger_path(result.restored[cmap.ASSESSMENTS])
        n, skipped = erasure.merge_ledgers(
            [dest, os.path.join(backup_dir, ledger[0]["name"])], dest)
        result.restored[ERASURES] = dest
        result.notes.append(
            f"The erasure ledger was merged ({n} erased user(s)). Erasures made "
            "after this backup are not in it: erase those people again.")
        if skipped:
            result.notes.append(
                f"{skipped} unreadable line(s) in the ledgers were skipped; the "
                f"previous ledger was kept as {dest}.premerge. Check it by hand.")
    _fsync_dir(str(target))
    if kek is not None and install_kek:
        result.kek_installed = _install_kek(install_kek)
    for hook in [*ERASURE_REPLAY_HOOKS, *([replay_hook] if replay_hook else [])]:
        out = hook(dict(result.restored))
        if isinstance(out, list):
            result.notes.extend(out)
        result.replay_hooks_run += 1
    if check and bool(manifest.get("split")) == cmap.split_enabled():
        try:
            result.reconcile = _check_restored(
                result.restored, bool(manifest.get("split")))
        except Exception as exc:   # noqa: BLE001 - the restore itself succeeded
            result.notes.append(
                f"The consistency check could not run read-only ({exc}). Start "
                "the store and run GET /admin/reconcile; note that starting it "
                "re-links assessments that lost their link.")
    elif check:
        result.notes.append(
            "The consistency check was not run: the backup is "
            f"{'split' if manifest.get('split') else 'single-file'} but "
            "PONDER_SPLIT_DB says otherwise.")
    return result


def _check_kek(manifest: dict, kek_file: str | None, install_kek: str | None,
               force: bool, notes: list[str]) -> bytes | None:
    """Read and check the KEK file BEFORE any file is touched. Returns its bytes
    (None when no file was given). Raises BackupError, in plain words, when it is
    not the key this backup was made with or the install path is not allowed or
    not writable. The key to install is staged here too (``_install_kek`` only
    renames it into place at the end). Plain-words notes go to ``notes``."""
    from backend.store import accounts
    if install_kek and not kek_file:
        raise BackupError("--install-kek needs --kek: there is no key to install")
    if install_kek and accounts.inside_data_dir(install_kek):
        raise BackupError(
            f"{install_kek} is inside PONDER_DATA_DIR. The key-encryption key "
            "must live outside the data directory, otherwise a backup of the "
            "data is a backup of the key.")
    if install_kek and os.path.exists(install_kek) and not force:
        raise BackupError(f"refusing to overwrite {os.path.abspath(install_kek)}; "
                          "pass force=True")
    if not kek_file:
        if manifest.get("kek_id"):
            notes.append(
                f"No KEK was supplied; the backup was made with KEK "
                f"{manifest['kek_id']}. Saved API keys stay unreadable until that "
                "key is installed.")
        return None
    try:
        material = Path(kek_file).read_bytes()
    except OSError as exc:
        raise BackupError(f"the KEK file could not be read: {exc}") from exc
    if not material:
        raise BackupError(f"the KEK file {kek_file} is empty")
    have, want = accounts.kek_id(material), manifest.get("kek_id")
    if want is None:
        log.warning("the manifest records no kek_id; the KEK file is not checked")
        notes.append("The manifest records no kek_id, so the KEK file was not "
                     "verified against the backup.")
    elif have != want:
        raise BackupError(
            f"this KEK file is not the key of the backup: the file has id "
            f"{have}, the backup was made with id {want}. Saved API keys "
            "cannot be read with it. Find the KEK file downloaded with that backup.")
    if install_kek:
        try:
            _stage_kek(material, install_kek)
        except OSError as exc:
            raise BackupError(f"the KEK cannot be installed at {install_kek}: {exc}") from exc
    return material


def _stage_kek(material: bytes, path: str) -> None:
    full = os.path.abspath(path)
    os.makedirs(os.path.dirname(full), mode=0o700, exist_ok=True)
    tmp = full + ".installing"
    try:
        os.unlink(tmp)          # a leftover from an interrupted install
    except FileNotFoundError:
        pass
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(material)
        fh.flush()
        os.fsync(fh.fileno())


def _install_kek(path: str) -> str:
    full = os.path.abspath(path)
    os.replace(full + ".installing", full)
    return full


def _check_restored(restored: dict[str, str], split: bool):
    """Reconcile the restored files WITHOUT opening a store on them.

    Opening a ``CausalityStore`` would run ``_seed_admin`` (which re-links every
    assessment that lost its link, so ``unlinked_assessment`` could never be
    seen), may migrate, and would write to the restored files, whose hashes
    would then no longer match the manifest. So the files are attached
    READ-ONLY to a throw-away in-memory connection and the report mode of
    ``reconcile`` runs on that. Returns ``None`` when the check cannot run
    read-only (for instance a backup older than this code's schema); the caller
    adds a note."""
    import duckdb

    from backend.store.reconcile import reconcile_after_restore

    class _View:
        def __init__(self, con, path_sql):
            self._con, self._sql = con, path_sql

        @property
        def conn(self):
            cur = self._con.cursor()
            if self._sql:
                cur.execute(self._sql)
            return cur

    con = duckdb.connect(":memory:")
    try:
        names = []
        for i, role in enumerate(cmap.ALL_DBS if split else [cmap.ASSESSMENTS]):
            alias = f"restored_{i}"
            path = restored[role].replace("'", "''")
            con.execute(f"ATTACH '{path}' AS {alias} (READ_ONLY)")
            names.append(f'"{alias}".main')
        path_sql = "SET search_path = '" + ",".join(names) + "'"
        return reconcile_after_restore(_View(con, path_sql))
    finally:
        con.close()
