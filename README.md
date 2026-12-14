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

## Licence and citation

Ponder is all rights reserved. No `LICENSE` file is committed and no licence identifier is
set anywhere in the repository. Content derived from AOP-Wiki is CC BY-SA 4.0 and must be
attributed to AOP-Wiki.

## Terms of use

Draft Terms of Service, a privacy notice and a sub-processor register are in
[`docs/legal/`](docs/legal/). **They are drafts, they are not in force, and no lawyer has
read them.** They must be reviewed by counsel and accepted at sign-up before any person
other than the owner can reach an instance.
