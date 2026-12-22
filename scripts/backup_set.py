"""Backup, verify and restore the database set from the command line.

    python scripts/backup_set.py verify  <backup-dir>
    python scripts/backup_set.py restore <backup-dir> <target-dir> [--force]
                                 [--kek <kek-file> [--install-kek <path>]]

Creating a backup needs the running store's write gate, so it is a function of
the server process (``backend.store.backup_set.backup_set``), not a script that
opens the files from outside. ``verify`` checks every hash in the manifest;
``restore`` verifies first, restores the WHOLE set (never one file), then runs
the registered erasure-replay hooks and the consistency check. Stop the server
before restoring.

The backup holds the erasure ledger; restore merges it with any ledger already
at the target and replays it. Erasures made after the backup are lost with the
volume: erase those people again.

The KEK is not in the backup (download it from platform health / maintenance).
With --kek the file is checked against the backup's kek_id and the restore is
refused on a mismatch; --install-kek writes it to a path outside the data dir.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.store import backup_set as bs  # noqa: E402


def _opt(argv: list[str], flag: str) -> str | None:
    if flag not in argv:
        return None
    i = argv.index(flag)
    if i + 1 >= len(argv):
        raise SystemExit(f"{flag} needs a value")
    return argv[i + 1]


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "verify":
        m = bs.verify_backup(argv[2])
        print(f"ok: {len(m['files'])} file(s) match their hashes "
              f"({m.get('created_at')})")
        return 0
    if len(argv) >= 4 and argv[1] == "restore":
        try:
            out = bs.restore_set(argv[2], argv[3], force="--force" in argv,
                                 kek_file=_opt(argv, "--kek"),
                                 install_kek=_opt(argv, "--install-kek"))
        except bs.BackupError as exc:
            print("REFUSED:", exc)
            return 1
        if out.kek_installed:
            print(f"installed the KEK: {out.kek_installed}")
        for role, path in sorted(out.restored.items()):
            print(f"restored {role}: {path}")
        for p in out.moved_aside:
            print(f"moved aside: {p}")
        for note in out.notes:
            print("NOTE:", note)
        if out.reconcile is not None:
            print("consistency:", out.reconcile.counts or "consistent")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
