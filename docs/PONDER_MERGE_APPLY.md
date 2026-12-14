# Ponder merged release: how to get it onto your disk

**Built and measured 2026-12-11.** Base `c74c6b7`. Two routes, same content.

## What the tree is

`c74c6b7` plus four patches applied in this order:

1. `ponder_backend_merge.patch.txt` — seven lane reports reconciled into one tree, 253 files
2. `ponder_backend_pdf_engine.patch.txt` — OD7E-06, WeasyPrint declared and registered
3. `ponder_backend_bank_scope.patch.txt` — OD-P2-07 and the bank scoping ruling
4. `ponder_frontend_docs_merge_rebased.patch.txt` — frontend and documentation, rebased onto the three above

The fourth patch carries the two Phase 1 fixtures (`tests/fixtures/aop/two_ker_aop.xml`,
`missing_adjacency_aop.xml`) and the `test_evidence_anchors.py` change, so the two Phase 1
patches from 2026-12-10 must **not** be applied first. They are superseded.

## Measured on this exact tree

| Suite | Command | Result |
|---|---|---|
| Backend | `PYTHONPATH=$PWD python -m pytest -q` | **1652 passed, 59 skipped, 0 failed**, 635 s |
| Frontend | `npm ci && npx tsc --noEmit && npx vitest run` | **25 files, 282 tests passed**, typecheck clean |

Python 3.12.16, duckdb 2.0.0, WeasyPrint installed. 59 skips, every one naming a
missing input file: 21 need `test_runs/`, 20 need `docs/data/methods2aop/fields.tsv`,
11 need the eval fixtures, 2 need `docs/data/aop_ke_ec.tsv`, 2 need the 52 MB AOP-Wiki
snapshot, 2 are the PDF refusal path (untestable where the engine is present), 1 skips
on a clean git working tree. **21 of the 59 will run and pass in your tree**, because
you have `test_runs/`.

## Route A — git apply, keeps history

```bash
cd /home/ladeira/ponder_dev/ponder
git stash -u                       # parks the demo-run files
git checkout -b merge-2026-12-11
for p in ponder_backend_merge.patch.txt \
         ponder_backend_pdf_engine.patch.txt \
         ponder_backend_bank_scope.patch.txt \
         ponder_frontend_docs_merge_rebased.patch.txt ; do
  git apply --ignore-whitespace ~/Downloads/"$p" || { echo "STOPPED AT $p"; break; }
done
git status
cd frontend && npm ci && cd ..
```

If a line prints `STOPPED AT`, send me that line. Do not force it.

## Route B — the archive, leaves your checkout untouched

```bash
cd /home/ladeira/ponder_dev
tar xzf ~/Downloads/ponder_merged_2026-12-11.tar.gz      # creates ponder_merged/
cp ponder/.env                       ponder_merged/.env
cp ponder/data/aop-wiki-snapshot.xml ponder_merged/data/ 2>/dev/null || true
cp -r ponder/test_runs               ponder_merged/
cd ponder_merged/frontend && npm ci && cd ..
./start.sh
```

The archive has no `.git`, no `node_modules` and no virtualenv. It is 958 files, 12 MB.

## To run it

Backend on 8010, frontend on 5173, as before. The backend needs `weasyprint==70.0`
in its environment now; it is declared in `pyproject.toml`. Without it the PDF route
reports itself unavailable and the print-ready HTML path serves instead, so the
application still runs.
