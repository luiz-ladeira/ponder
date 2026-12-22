# Plan: backup, download and restore

Decided by the owner on 2026-12-22. Closes audit item O-01 (no backup, export or restore path;
see [ROADMAP_2026-12-01.md](ROADMAP_2026-12-01.md)) once the restore rehearsal is done and recorded.
Runbook: [../BACKUP_RESTORE.md](../BACKUP_RESTORE.md).

## Problem

`backend.store.backup_set` can write and verify a backup, and `scripts/backup_set.py` can restore one.
But the backup only runs when an admin calls `POST /admin/backup`, it sits in the same volume as the
data, and nobody ever proved a restore works. If the volume or the server dies, data and backups die
together.

## Gaps found

1. Nothing schedules a backup. It runs only if an admin calls it.
2. `backups/` lives inside the `ponder-data` volume. Losing the volume loses the backups.
3. No copy leaves the server, and no copy is encrypted. The databases are in clear text, so any
   external copy must be encrypted.
4. The key-encryption key (KEK) has no backup. Without it the saved API keys are unreadable. The rest
   of the database does not depend on it.
5. The erasure ledger (`<main db>.erasures`) was left out of the set on purpose. If the volume is lost,
   the ledger is lost, and a restore brings back people who were erased (LGPD/GDPR).
6. No retention rule is enforced. `PRIVACY_NOTICE.md` proposed 90 days.
7. No restore rehearsal was ever done (audit O-01).
8. Nobody is told when a backup fails.

## Decisions

- **Manual trigger for now.** No scheduler. The maintenance panel has a "Back up now" button, a backup
  history ("agenda") and the line "Next backup: none, manual".
- **Retention 90 days** (`BACKUP_RETENTION_DAYS = 90`). After each successful backup, directories older
  than 90 days are pruned. The newest valid backup is never pruned. Each prune is recorded.
- **All databases in the set.** The three DuckDB files, any `.wal`, the secrets file, and the erasure
  ledger as a new manifest role `erasures`. The whole set must restore.
- **The KEK is a separate file, not in the backup.** A backup holds the secrets file (ciphertext of the
  API keys). Putting the KEK in the same directory or zip would put key and ciphertext together and
  defeat encryption at rest, while backup encryption does not exist yet. So an admin exports the KEK
  with its own action (`ponder-kek-<kid>.key`) and keeps it somewhere else. The manifest records the
  `kek_id` (a public id, never the key). Restore takes the KEK file, compares its `kek_id` with the
  manifest, says plainly if they differ, and can install it to a path outside the data dir (same rule as
  `kek_file_path` in `backend/store/accounts.py`).
- **The ledger is merged on restore.** The restore takes the union of the ledger in the backup and any
  ledger already at the target, de-duplicated by `user_id`, writes it atomically beside the restored main
  file, and then runs the existing erasure replay. Merging, not overwriting, keeps erasures made after the
  backup whenever the old ledger still exists. The ledger holds ids and dates only, so keeping it in the
  backup adds no personal data.
- **Residual limit.** Erasures made after the last backup are lost if the volume is lost, because the
  ledger on that volume is lost too. A restore then brings those people back. Mitigation: back up soon
  after an erasure, and replay any erasure you know of by hand. Off-server copy of the ledger is on the
  roadmap.
- **Download as zip, re-authenticated.** An admin may download a backup as a zip and download the KEK.
  Both need the admin's own password in the request body. ORCID-only admins have no password and are
  refused with code `reauth_unavailable`. A wrong password gives 403 `reauth_failed` and is recorded. The
  login throttle is reused. The zip is streamed, never buffered, and the backup is verified before
  streaming.
- **History file.** Every attempt (ok or failed), prune, zip download, KEK download and failed re-auth is
  one JSON line in `<backups dir>/history.jsonl`. Append-only, fsync, mode 0600, outside the restorable
  set and never inside a backup directory. Only the actor id is stored, never name or e-mail, because
  erasure cannot reach this file. Names are resolved at display time; a tombstoned id shows "a deleted user".
- **Failure is visible.** A failed backup (exception, `BackupBusy`, or a failing post-backup verify) is
  recorded as `backup_failed` with the error text. It shows as a banner in the maintenance panel and as an
  alert in the platform status view. The backup level in the platform rollup is "bad" while the last
  attempt failed.
- **Privacy notice link** in the app footer (same on every page). The notice still has `[COUNSEL]`
  markers; have counsel confirm it before the app opens to the public.

## Implementation order

1. Backend: ledger in the set (`erasures` role), retention and prune, history file, download log, zip and
   KEK endpoints, re-auth, KEK-aware restore with ledger merge.
2. Maintenance panel: back-up button, history, downloads, failure banner, platform alert.
3. Footer link to the Privacy notice.
4. Restore rehearsal on a temporary directory, results in the runbook and in the audit checklist (O-01).
5. This plan and the roadmap entry.

## Acceptance tests

- A backup contains every database file, `.wal`, the secrets file and the ledger; `verify` passes; the
  manifest has `kek_id` and no key material appears in the directory or zip.
- Restore with the right KEK file succeeds; with a wrong one it names the mismatch; the KEK can be
  installed outside the data dir and is refused inside it.
- Ledger merge: ids in the backup ledger and in the target ledger both survive, with no duplicates, and
  the replay removes them from the restored users file.
- Retention: a directory 91 days old is pruned after a successful backup, a 89 day one is kept, the newest
  valid backup is never pruned, and a prune line is written.
- A failed backup writes `backup_failed`, returns 409 or 4xx/5xx, turns the rollup level to "bad" and
  shows the banner and the platform alert. A later success clears it.
- Downloads: wrong password gives 403 `reauth_failed` and a history line; ORCID-only admin gets
  `reauth_unavailable`; a corrupt backup is refused; a valid one streams a zip that unzips and verifies.
  Non-admins and admins below the "integrity" tier are refused.
- `history.jsonl` has mode 0600, holds no name or e-mail, and is absent from every backup directory.
- The footer link shows on every page.
- Restore rehearsal: back up, download, unzip, `verify`, `restore` with the separate KEK into a temp
  directory, `GET /admin/reconcile` clean, erasure replay confirmed. Result and date go in the runbook.

## Out of scope (roadmap)

Backup encryption, scheduler, e-mail notice of failures and schedules, off-server copy, two-person KEK
custody, recurring rehearsal. See [Roadmap_Ponder.md](Roadmap_Ponder.md).
