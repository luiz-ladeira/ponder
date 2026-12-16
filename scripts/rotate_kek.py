"""Re-wrap every stored secret under a new key-encryption key (NS-06).

Run with BOTH keys in the environment: ``PONDER_KEK_OLD`` is the key the rows
were wrapped under, ``PONDER_KEK`` is the one they should be wrapped under
afterwards.

    PONDER_KEK_OLD=... PONDER_KEK=... python scripts/rotate_kek.py --apply

Without ``--apply`` it reports what it would do and changes nothing. Every
ciphertext carries its key id in the clear, so the report can say how many rows
are already on the new key without attempting a single decryption.

Rotation is per row and idempotent: a row already wrapped under the new key is
skipped, so an interrupted run is resumed by running it again.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.store import accounts as acc           # noqa: E402
from backend.store.db import CausalityStore         # noqa: E402

#: (table, id column, secret column, aad prefix). The aad is what the value was
#: bound to when it was written; rotation must reproduce it exactly or every
#: row fails to authenticate.
TARGETS = (
    # Saved keys now live in the secrets store (rotated below); this column is
    # scanned only so a key whose move failed is not stranded under the old KEK.
    ("users", "id", "api_key_encrypted", ""),
    ("sessions", "token", "api_key_ephemeral", "session:"),
)


def _keys() -> tuple[bytes, bytes]:
    old = (os.getenv("PONDER_KEK_OLD") or "").strip()
    new = (os.getenv("PONDER_KEK") or "").strip()
    if not old or not new:
        raise SystemExit(
            "Set PONDER_KEK_OLD to the current key and PONDER_KEK to the new "
            "one. Both are needed: the rows have to be read before they can "
            "be re-wrapped.")
    if old == new:
        raise SystemExit("PONDER_KEK_OLD and PONDER_KEK are the same value; "
                         "there is nothing to rotate.")
    return old.encode("utf-8"), new.encode("utf-8")


def _rotate_secrets_store(store, old: bytes, new: bytes, new_kid: str,
                          apply: bool, report: dict) -> None:
    """Re-wrap the secrets-store entries (aad = the user id).

    Computed first, then applied in ONE atomic write of the file, and each
    entry only if it still holds the value that was read, so a concurrent save
    is not undone. An unreadable entry is kept exactly as it is."""
    changes: dict[str, tuple[str, str]] = {}
    for uid, blob in store.secrets.items().items():
        if not blob:
            report["empty"] += 1
            continue
        kid = blob.split(":")[1] if blob.startswith("v2:") else None
        if kid == new_kid:
            report["already_new"] += 1
            continue
        try:
            plain = acc.decrypt_secret(blob, aad=uid, material=old)
        except acc.SecretUnreadable as exc:
            print(f"  unreadable secrets-store entry for user {uid}: {exc}")
            report["unreadable"] += 1
            continue
        changes[uid] = (blob, acc.encrypt_secret(plain, aad=uid, material=new))
        report["rewrapped"] += 1
    if apply and changes:
        def _swap(entries: dict[str, str]) -> None:
            for uid, (before, after) in changes.items():
                if entries.get(uid) == before:
                    entries[uid] = after
        store.secrets.update(_swap)


def rotate(store, old: bytes, new: bytes, apply: bool) -> dict:
    report = {"rewrapped": 0, "already_new": 0, "unreadable": 0, "empty": 0}
    old_kid, new_kid = acc.kek_id(old), acc.kek_id(new)
    for table, id_col, col, prefix in TARGETS:
        rows = store.conn.execute(
            f"SELECT {id_col}, {col} FROM {table} WHERE {col} IS NOT NULL"
        ).fetchall()
        for row_id, blob in rows:
            if not blob:
                report["empty"] += 1
                continue
            kid = str(blob).split(":")[1] if str(blob).startswith("v2:") else None
            if kid == new_kid:
                report["already_new"] += 1
                continue
            aad = prefix + str(row_id)
            try:
                plain = acc.decrypt_secret(str(blob), aad=aad, material=old)
            except acc.SecretUnreadable as exc:
                # Named, never printed with its value, and never deleted: an
                # unreadable row is a key the operator may still be able to
                # recover with the right old key.
                print(f"  unreadable {table}.{id_col}={row_id}: {exc}")
                report["unreadable"] += 1
                continue
            if apply:
                store.conn.execute(
                    f"UPDATE {table} SET {col}=? WHERE {id_col}=?",
                    [acc.encrypt_secret(plain, aad=aad, material=new), row_id])
            report["rewrapped"] += 1
    _rotate_secrets_store(store, old, new, new_kid, apply, report)
    report["from_key"] = old_kid
    report["to_key"] = new_kid
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true",
                    help="write the re-wrapped values; otherwise report only")
    args = ap.parse_args()
    old, new = _keys()
    store = CausalityStore()
    report = rotate(store, old, new, args.apply)
    print(f"key {report['from_key']} -> {report['to_key']}: "
          f"{report['rewrapped']} re-wrapped, "
          f"{report['already_new']} already on the new key, "
          f"{report['unreadable']} unreadable")
    if not args.apply:
        print("Nothing was written. Re-run with --apply.")
    return 1 if report["unreadable"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
