# Ponder

AI-assisted drafting and review of weight-of-evidence assessments for Adverse Outcome
Pathways (AOPs) and their Key Event Relationships (KERs), grounded in verbatim quotes from
open-access literature.

> **Status: pre-release research software, in development.** Ponder is an **independent
> third-party tool**. It is not part of AOP-Wiki, the AOP Knowledge Base or the OECD, and
> nothing it produces has authoritative status. AI-generated drafts need expert review, and
> exports are proposals for human submission. Full documentation will be written before the
> first release. Until then, the plan of work is
> [`docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`](docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md).
> See [`SECURITY.md`](SECURITY.md) before exposing an instance on a network.

## Quick start

Linux, or Windows through WSL2 (Ubuntu) with the checkout on the Linux filesystem.
Requires Python 3.12, Node 20+ and [`uv`](https://docs.astral.sh/uv/).

```bash
uv venv --python 3.12 .venv
uv pip install -e ".[dev]"

cp .env.example .env          # never commit .env
# In .env set ANTHROPIC_API_KEY, and AOPWIKI_DUMP_PATH to a decompressed AOP-Wiki
# quarterly XML export (https://aopwiki.org/downloads).

set -a; . ./.env; set +a      # the backend does not read .env by itself yet
./start.sh                    # backend on :8010, frontend on :5173
```

Open http://localhost:5173. On the first start, a seed administrator is created from
`PONDER_ADMIN_EMAIL` and `PONDER_ADMIN_PASSWORD` in `.env`.

**LLM provider:** Anthropic Claude is the only provider this version runs. Google Gemini
and OpenAI adapters are planned for after the first release (the NL- tasks in the plan).

## Repository layout

```
backend/    FastAPI app, assessment engine, PonderDB (DuckDB) store
frontend/   React + Vite + TypeScript interface
schema/     AOP-Wiki XML schema
scripts/    maintenance scripts
tests/      unit and integration tests
docs/       plan, audits, roadmap, architecture, methodology
design/     design prototypes and brand assets (not used by the app)
```

## Data files, backup, restore and erasure replay

By default Ponder keeps its data in three DuckDB files beside `DB_PATH` (for example
`assessments.duckdb`, `statements.duckdb`, `users.duckdb`), plus the saved-keys
file `<name>.secrets` and the erasure ledger `<name>.erasures`. The assessments and statements
files are shareable only through the filtered release export (`POST /admin/release`, written to
`<data dir>/releases/<stamp>/`); the users file and everything else never leave the instance.

- **Backup:** Platform health, Maintenance, "Back up now" (or `POST /admin/backup`, administrators). Manual only.
  The set holds all three DuckDB files, any `.wal`, the secrets file and the erasure ledger. Backups older
  than 90 days are pruned after each successful backup; the newest valid one is kept. A failed backup shows
  a banner there and an alert in the platform status. History is in `backups/history.jsonl` (not restored).
- **Download:** administrators can download a backup as a zip and the KEK as a separate file, each after
  re-entering their own password (ORCID-only admins cannot). Each download is logged with the admin id.
  The zip is not encrypted; a downloaded copy is outside the server's control.
- **KEK:** it is not in the backup, so key and ciphertext never travel together. Export it with its own
  button and keep it apart. The manifest records its `kek_id`.
- **Verify and restore:** `python scripts/backup_set.py verify <dir>` and `restore <dir> <target> [--force]`,
  with the server stopped, plus the KEK file option (see `docs/BACKUP_RESTORE.md` for exact flags). Restore
  checks the KEK id against the manifest, merges the backup's erasure ledger with any ledger at the target,
  then replays erasures. Erasures made after the last backup are lost if the volume is lost.
  Runbook: [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md). Plan: [docs/roadmap/PLAN_backup.md](docs/roadmap/PLAN_backup.md).
- **Check:** `GET /admin/reconcile` (administrators) after a split or a restore.
- **Escape hatch:** `PONDER_SPLIT_DB=0` selects the old single file for one release. It is refused once the split has run.
- **Upgrading a legacy single file:** stop; copy `data/`; start once with `PONDER_SPLIT_DB=0`; stop; rehearse
  `scripts/validate_split.py` on a copy; start with the flag unset (the split runs); check `/admin/reconcile`.
  Keep the pre-split copies only as long as needed: they hold every personal datum.
- **Full text:** no file holds article text. Open-licence articles are cached in process memory for one login
  session and cleared at logout, expiry or restart. Because that cache is in-process memory, the dev version
  must run a single worker (`--workers 2` would leave text in a worker a logout cannot reach).
  Each statement stores the licence of its source paper. A quote leaves in an export at full length only for
  CC0, public domain and CC BY; for any other or unknown licence it is cut at a sentence boundary to 240
  characters.

## Licence and citation

Ponder is all rights reserved. No `LICENSE` file is committed and no licence identifier is
set anywhere in the repository. Content derived from AOP-Wiki is CC BY-SA 4.0 and must be
attributed to AOP-Wiki.

## Terms of use

Draft Terms of Service, a privacy notice and a sub-processor register are in
[`docs/legal/`](docs/legal/). **They are drafts, they are not in force, and no lawyer has
read them.** They must be reviewed by counsel and accepted at sign-up before any person
other than the owner can reach an instance.
