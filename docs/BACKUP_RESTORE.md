# Backup and restore runbook

Rehearsed on 2026-12-22 (audit `O-01`), see the log at the end. Plan: [roadmap/PLAN_backup.md](roadmap/PLAN_backup.md).

## What a backup holds

- The three DuckDB files and any `.wal`.
- The secrets file (ciphertext of saved API keys).
- The erasure ledger (`<main db>.erasures`, ids and dates only), manifest role `erasures`.
- A manifest with file hashes and the `kek_id`. The KEK itself is not in it.

`history.jsonl` sits beside the backup directories (`<data dir>/backups/`), not inside them. It is not restored.

## Take a backup

Platform health, Maintenance, "Back up now" (administrators, "integrity" tier). Backups are manual.
Writers are blocked while it runs; if they do not drain within the timeout the backup fails with 409 and the
failure is recorded (level "bad", alert on platform health). Backups older than 90 days are pruned after a
successful backup; the newest valid one is always kept.

## Take the copies off the server

1. Maintenance, download the backup as a zip. Enter your own password. ORCID-only admins cannot (no password).
2. Maintenance, export the KEK. Enter your password. Store it apart from the zip.
3. The zip is NOT encrypted. Keep it where the databases themselves would be safe.

Both downloads are logged with the admin id and time. A wrong password is logged as `reauth_failed`.

## Restore (volume lost or data damaged)

Stop the server first. Commands run from the repository root; `<dir>` is the unzipped backup directory.

1. Stop the server. Make sure nothing else holds the database files.
2. Unzip: `unzip <name>.zip` (creates `<name>/`).
3. Verify: `python scripts/backup_set.py verify <dir>`. Any changed byte refuses; do not restore from it.
4. Restore:
   `python scripts/backup_set.py restore <dir> <target data dir> --kek <kek file> [--install-kek <path>] [--force]`
   - `<target>` is the new `PONDER_DATA_DIR` (created 0700 if missing).
   - `--force` is needed only when files exist at the target; they are moved to `<name>.replaced-<timestamp>`, never deleted.
   - `--kek` is checked against the manifest's `kek_id` BEFORE anything is copied. A wrong file is refused and nothing is written.
   - `--install-kek <path>` puts the KEK at `<path>`, which must be OUTSIDE the data directory (refused otherwise) and needs `--kek`. Then set `PONDER_KEK_FILE=<path>`. Or put the same key in `PONDER_KEK`.
   - Without `--kek` the data is restored and a NOTE says saved API keys stay unreadable until the KEK is installed.
5. Read the output. Expected: `restored` lines for assessments, statements, users, secrets and erasures, the note that
   the ledger was merged (N erased users), and `consistency: consistent`. A line about "unreadable line(s)" means the
   target held a damaged ledger; it was kept as `<ledger>.premerge`: check it by hand.
6. Point the server at the target (`PONDER_DATA_DIR`, `ASSESSMENTS_DB_PATH`, `PONDER_KEK_FILE`) and start it.
7. Check: `GET /health`, `GET /admin/reconcile` (clean), sign in as an administrator, open one assessment, and (if a KEK was supplied) run a saved-key check for one user.
8. Erase again anyone erased after the backup (see limits). Take a fresh backup.

If the KEK file does not match the manifest, restore says so (`the file has id X, the backup was made with id Y`).
Find the KEK downloaded with that backup. Everything except saved API keys and encrypted settings is readable without it.

Merge rule: the ledger in the backup is united (by user id) with any ledger already at the target, then every erasure is
replayed on the restored files. People erased since the backup STAY erased if their ledger line is still at the target.

## Measured (throwaway store, WSL2, 2026-12-22)

| Step | Seed set (5 users, 5 assessments, 12.9 MB) | Large set (287 MB) |
|---|---|---|
| Back up now (route) | 0.37 s | 4.8 s |
| Zip download (route) | 0.27 s, 48 KB zip | 18 s, 276 MB zip |
| Unzip | 0.05 s | not timed |
| `verify` | 0.65 s | not timed |
| `restore` (fresh target) | 1.3 s | not timed |
| `restore --force` over live files | 1.9 s | not timed |

Server memory while streaming the 276 MB zip: RSS 993 to 1008 MB, flat (baseline 987 MB after start). The zip is not held in memory.
The seed set compresses well (13 MB to 48 KB); the large set is random numbers, so its zip is nearly as big as the data.

## Limits

- Erasures made after the last backup are lost if the volume is lost (the ledger is on the same volume). Those people come back and must be erased again. Take a backup after each erasure if this matters.
- Downloaded zips are NOT encrypted until backup encryption lands. Treat a zip like the database.
- ORCID-only administrators (no password) cannot download a zip or the KEK. Set a password first.
- The KEK is not in the zip. Lose it and saved API keys are unrecoverable (users enter them again).
- Backups taken before an erasure still hold that person until they are destroyed or pruned (90 days).
- Restore needs the server stopped; a file open in another process is refused.

## Rehearsal log (audit O-01)

Run on a throwaway split store with a throwaway KEK kept outside the data directory; the real `data/` and KEK were not touched.
Backup, zip and KEK download through the real routes (FastAPI admin session), restore through `scripts/backup_set.py`.

| Date | Who | Steps | Result |
|---|---|---|---|
| 2026-12-22 | O-01 rehearsal (agent) | seed (users, saved key, assessments, one erasure); backup route; erase a user after it; zip and KEK download | pass: history, maintenance part, `kek_id` and `erasures` in manifest, no KEK in the set; wrong password 403 `reauth_failed` and logged; ORCID-only 403 `reauth_unavailable`; `../x` and unknown name 404 |
| 2026-12-22 | same | disaster A: empty target, unzip, verify, restore `--kek --install-kek` | pass: 3 databases, secrets and ledger back; saved key decrypts with the restored KEK; consistency clean; user erased after the backup is NOT erased (documented limit) |
| 2026-12-22 | same | disaster B: restore `--force` over live files with a newer ledger | pass: both ledger entries kept, the user erased after the backup stays erased (tombstone and saved key removed), old files moved aside |
| 2026-12-22 | same | negatives: flipped byte; wrong KEK; no KEK; `--install-kek` inside data dir; corrupt ledger line; no `--force` | pass: all refused or noted as designed, nothing copied on refusal; corrupt line counted, warned, kept as `.premerge` |
| 2026-12-22 | same | retention; failed backup (write gate held) | pass: 100-day-old backup pruned, newest valid kept; failure gives 409, `backup_failed`, `last_attempt.ok` false, level "bad", alert on platform status; next backup recovers it |
| 2026-12-22 | same | streaming 287 MB backup and 276 MB zip from a real uvicorn process | pass: RSS flat (993 to 1008 MB) |
