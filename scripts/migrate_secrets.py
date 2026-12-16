"""Move every clear-text or legacy secret to the v2 envelope (NS-07).

What it touches:

* ``users.api_key_encrypted`` — values written by the pre-v2 keystream scheme;
* ``sessions.api_key_ephemeral`` — values written in the CLEAR;
* ``sessions.token`` and ``stream_tickets.ticket`` — bearer values written in
  the clear, replaced by their SHA-256 digests;
* ``data/settings.json`` — provider keys written in the clear.

Idempotent by construction: each row is examined and skipped when it is already
in the target form, so a second run reports zero changes. Run it on a copy of
the data directory first; a session row whose token is replaced by its digest
cannot be turned back into the token, which is the point and also the risk.

    python scripts/migrate_secrets.py             # report only
    python scripts/migrate_secrets.py --apply
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.store import accounts as acc           # noqa: E402
from backend.store.db import CausalityStore         # noqa: E402


def _looks_hex(value: str) -> bool:
    try:
        bytes.fromhex(value)
        return len(value) >= 32
    except ValueError:
        return False


def migrate_user_keys(store, apply: bool) -> dict:
    """Bring every saved key to v2 AND into the secrets store.

    The store is written (fsynced) first, the column nulled after, only where
    it still holds what was moved. Entries already in the store count as
    ``already``; the store wins over a column copy of the same user."""
    out = {"already": 0, "from_legacy": 0, "from_clear": 0, "unreadable": 0}
    in_store = store.secrets.items()
    moved: dict[str, str] = {}      # uid -> value for the store
    nulls: dict[str, str] = {}      # uid -> the column value to clear
    rows = store.conn.execute(
        "SELECT id, api_key_encrypted FROM users "
        "WHERE api_key_encrypted IS NOT NULL").fetchall()
    for uid, blob in rows:
        blob = str(blob)
        if acc.is_encrypted(blob):
            out["already"] += 1
            moved[uid] = blob
            nulls[uid] = blob
            continue
        try:
            plain = acc.legacy_decrypt(blob) if _looks_hex(blob) else blob
            kind = "from_legacy" if _looks_hex(blob) else "from_clear"
        except acc.SecretUnreadable:
            out["unreadable"] += 1
            continue
        moved[uid] = acc.encrypt_secret(plain, aad=uid)
        nulls[uid] = blob
        out[kind] += 1
    out["already"] += len([u for u in in_store if u not in {r[0] for r in rows}])
    if apply and moved:
        store.secrets.add_missing(moved)
        for uid, blob in nulls.items():
            store.conn.execute(
                "UPDATE users SET api_key_encrypted=NULL "
                "WHERE id=? AND api_key_encrypted=?", [uid, blob])
    return out


def migrate_sessions(store, apply: bool) -> dict:
    """Digest the token and encrypt the per-session key, in one pass.

    Order matters: the key is bound to the DIGEST, so the new ciphertext has to
    be computed from the digest the row is about to carry, not the one it has.
    """
    out = {"tokens_digested": 0, "tokens_already": 0, "keys_encrypted": 0,
           "keys_already": 0}
    rows = store.conn.execute(
        "SELECT token, api_key_ephemeral FROM sessions").fetchall()
    for token, key in rows:
        token = str(token)
        already = len(token) == 64 and _looks_hex(token)
        digest = token if already else acc.token_digest(token)
        out["tokens_already" if already else "tokens_digested"] += 1
        new_key = None
        if key:
            if acc.is_encrypted(str(key)):
                out["keys_already"] += 1
            else:
                new_key = acc.encrypt_secret(str(key), aad="session:" + digest)
                out["keys_encrypted"] += 1
        if apply and (not already or new_key is not None):
            store.conn.execute(
                "UPDATE sessions SET token=?, api_key_ephemeral=? WHERE token=?",
                [digest, new_key if new_key is not None else key, token])
    return out


def migrate_tickets(store, apply: bool) -> dict:
    out = {"digested": 0, "already": 0}
    for (ticket,) in store.conn.execute(
            "SELECT ticket FROM stream_tickets").fetchall():
        ticket = str(ticket)
        if len(ticket) == 64 and _looks_hex(ticket):
            out["already"] += 1
            continue
        if apply:
            store.conn.execute(
                "UPDATE stream_tickets SET ticket=? WHERE ticket=?",
                [acc.token_digest(ticket), ticket])
        out["digested"] += 1
    return out


def migrate_settings(apply: bool) -> dict:
    from backend.api import settings_mgr as sm
    out = {"encrypted": 0, "already": 0}
    if not sm._SETTINGS_PATH.exists():
        return out
    data = json.loads(sm._SETTINGS_PATH.read_text())
    changed = False
    for key in sm.SECRET_SETTINGS:
        value = data.get(key)
        if not isinstance(value, str) or not value:
            continue
        if value.startswith(sm._ENC_PREFIX):
            out["already"] += 1
            continue
        data[key] = sm._ENC_PREFIX + acc.encrypt_secret(
            value, aad="setting:" + key)
        out["encrypted"] += 1
        changed = True
    if apply and changed:
        sm._write_private(sm._SETTINGS_PATH, json.dumps(data, indent=2))
    elif apply:
        # Still tighten the mode even when nothing needed re-wrapping.
        acc.harden_file(str(sm._SETTINGS_PATH))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    store = CausalityStore()
    report = {
        "users": migrate_user_keys(store, args.apply),
        "sessions": migrate_sessions(store, args.apply),
        "tickets": migrate_tickets(store, args.apply),
        "settings": migrate_settings(args.apply),
    }
    if args.apply:
        moved = acc.harden_data_dir()
        report["modes_tightened"] = moved
    print(json.dumps(report, indent=2))
    if not args.apply:
        print("\nNothing was written. Re-run with --apply, on a copy first.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
