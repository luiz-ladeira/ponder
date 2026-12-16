# Decisions needed: quotes and licences (plan 7c review)

Prepared 2026-12-16 from four read-only reviews (route inventory, data steward, architect, AOP specialist).
Nothing below is implemented. Each topic has a recommendation, marked **Rec**.

## What is already true

- Quotes are cut (240 characters, at a sentence or word boundary) unless the paper is CC0, public domain or CC BY, in these places: the release export, the XML builder, the AOP-Wiki XML, the AOP tables and the statement bank for non-members.
- Project members see the stored quote.
- Existing statements carry the licence UNKNOWN until their papers are re-resolved, so their quotes are cut in exports.

## D1. Non-members reading a public or platform project

Today, a non-member who can read such a project gets the full stored quote from five read routes: `GET /evaluation/{id}`, `/anchors`, `/statements`, `/aop/{id}` and `POST /evaluations/{id}/review` (findings up to 500 characters). Eleven handlers in all would change, five of them JSON routes.

| Option | What it means | Consequence |
|---|---|---|
| 1. Cut for non-members (**Rec**) | A small helper on the five routes applies `quote_for_release` when the reader is outside the owning project. Members are untouched | About 15 lines. Matches the exports. Reader keeps a short quote, the PMCID and the locator |
| 2. Hide quotes from non-members | Location, licence and identifiers only | Reviewers cannot check a rating against its evidence |
| 3. A response filter for every route | One filter over all responses | Needs a rewrite: responses are JSON, XML, HTML, zip and streams, and the filter does not know which paper a quote came from |
| 4. Leave full quotes with a licence badge | No change | Contradicts the rule that only open-licence quotes leave in full |

Linked finding: `GET /aop/{id}/assessment` has the policy "approved", so any approved user can read **any** AOP, with no project check. **Rec:** change it to "read" (one line). Please confirm.

Legal note for counsel: short quotation with attribution is recognised in UK fair dealing (CDPA s.30) and EU law (InfoSoc Art. 5(3)(d)). Whether a stored, re-served quote counts, whether 240 characters is "no more than required", and whether a platform open to all approved users counts as public, are questions for a lawyer.

## D2. Can a reviewer still verify a cut quote?

The AOP specialist found that a cut quote verifies only if the locator travels with it.

- Evidence cards show PMCID, section and paragraph, but not offsets, quote hash or licence.
- The AOP-Wiki XML writes PMCID and offsets but not the section or paragraph, so the offsets point nowhere.
- AOP table cells show only the PMCID beside the cut quote. This is the weakest case.

| Option | What it adds |
|---|---|
| A. Verify-at-source line | Wherever a quote is cut, show the Europe PMC link, section, paragraph and offsets; add section and paragraph to the AOP-Wiki XML. Uses stored fields only |
| B. A plus the quote hash (**Rec**) | Also ship `quote_sha256`, backfilled for old rows from the stored quote. `scripts/verify_corpus.py` can then confirm the full quote at those offsets |
| C. Cut around the cited value | Keep the sentence that holds the value in table cells. More logic than the requirement needs |
| None | Cut quotes stay as they are |

## D3. Catalogue method quotes

Any approved user can read them in full, and rows carry no licence. In production they come from the methods2aop dataset (CC BY 4.0) and AOP-Wiki spans. The paper extractor that would write other quotes is not wired in.

| Option | Consequence |
|---|---|
| 1. Cut at the route using the source register's licence (**Rec**) | About 10 lines. Seed rows (CC BY 4.0) come back whole. Needs the licence classifier, because register strings such as "CC-BY-4.0" and "unknown" must be parsed |
| 2. Store the licence at extraction | New column, migration and stamp, for a path nothing in production runs. Defer until the extractor is wired in |
| 3. Drop the quote column | Breaks the provenance rule and the export. Rejected |
| 4. Leave as is | Safe only while all catalogue data is dataset text |

## D4. Licence disagreement and old rows

If Europe PMC search metadata says CC BY but the article text says CC BY-NC, the quote is stamped CC BY today and released in full.

| Option | Consequence |
|---|---|
| 1. Stamp the more restrictive of the two (**Rec**) | Small function `stricter(a, b)`; the paragraph carries the article's own licence; stamping happens in one place; fails closed |
| 2. Refuse the paper | One line, but usable papers are lost |
| 3. Treat a disagreement as UNKNOWN | Strictest, more code, same practical result as 1 |

Old rows (817 statements for AOP189, all UNKNOWN, so cut in exports):
- **Leave them.** They fail closed. A re-assessment re-stamps them.
- **Admin backfill action (Rec for AOP189).** Look up the metadata once and stamp the stricter licence. The licence sits in three copies (statement table, bank, and the evaluation payload), and all three must be updated.

## D5. Small items

| Item | Verdict |
|---|---|
| Cut the key `quote` as well | **Yes**, with one side effect: review findings and wiki quotes over 240 characters are cut in the release export (cuts too much, never leaks) |
| Remove the 80-character model quote from the progress log | **Yes**, safe |
| Default 'UNKNOWN' on new rows | **Skip.** Editing migration 32 does nothing on databases that already ran it. Every writer already passes UNKNOWN |
| Cut the evidence block in `/prompts` and `/session-log` | **No change.** `/prompts` shows placeholders only, `/session-log` already slices quotes to 80 characters, and the rating prompt must not change |

## Also open

- One test fails in the latest full run: `test_aop_cancellation.py::test_run_ker_assessment_stops_between_full_text_fetches` (`backend/agent/orchestrator.py:144`, AttributeError). 2283 other tests pass. It looks like a 7c regression in a test fake, and I will fix it with whichever option you pick.
- Counsel list: add the three quotation questions in D1 to `docs/licensing_decisions_2026-12-16.md`.
