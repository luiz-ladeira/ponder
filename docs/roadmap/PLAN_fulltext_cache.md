# Full-text articles: session-only, licence-gated, outside the databases

Status: plan, revised 2026-12-15 after three expert reviews (data stewardship, security, architecture) of
the first version. It is based on a read-only survey of the code. Owner requirements come first, then the
findings, the design, the rollout and the decisions that still need an answer. Linked from
[Roadmap_Ponder.md](Roadmap_Ponder.md). Related: [PLAN_database_separation.md](PLAN_database_separation.md).

## Owner requirements (2026-12-15)

1. The cache of retrieved full-text articles stays out of the assessments database.
2. Cached records carry their licence.
3. Full text is cached only when the licence is a known open one.
4. The cache lasts only for a session, for reassessments. When the session closes, the cache is cleaned.
   This is mandatory.
5. For everything else Ponder keeps derived data instead of the article: identifiers (DOI, PMID), the
   evidence quotes it cites, short snippets, annotations and its own structured assessments. Full text is
   re-fetched when needed.
6. Non-open-access text is never cached and never downloaded.
7. Full text stays out of export bundles.

## What the code does today

| Requirement | Today | Evidence |
|---|---|---|
| 1 | `pmcid_cache` (whole JATS XML, key `(pmcid, jats_sha256)`) is a table in the assessments file. Every whole-file backup copies it, and the split code built for step 4 copies it into the new assessments file and into the pre-split backups. | `store/db.py:88-94`, `store/catalogue_map.py:65`, `store/backup_set.py`, `store/split_db.py` |
| 2 | No licence column. `ArticleMetadata` has no licence field. The JATS `<license>` block is never parsed. | `store/db.py:88-94`, `retrieval/epmc.py:166-180, 536-567` |
| 3 | Any HTTP 200 body is cached. | `retrieval/epmc.py:476-480` |
| 4 | The cache is permanent and shared by all users. Nothing deletes from it. Replay depends on that. | `store/db.py:2388-2437`, `retrieval/epmc.py:33-43` |
| 6 | The only control is the search clause `OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y`. The retry-unread route fetches caller-named PMCIDs with no check and no format validation. `_parse_metadata` can pass a non-PMC id as a PMCID. Preprints are admitted when selected. `EPMC_API_BASE` accepts any URL. | `retrieval/epmc.py:67, 70, 335, 537`, `api/app.py:1287-1358` |
| 7 | No export writes JATS. Exports and several database-backed routes do carry full `verbatim_quote` strings with no length cap, and the licence of the source paper is not printed or stored with the quote. | `synthesis/xml_builder.py:459`, `aopwiki_xml.py:444`, `aop_tables.py:218`, `api/app.py:1129, 3013, 3049` |

Facts that shape the design:

- Exactly one function downloads article text: `EpmcClient._fetch_fulltext_xml` (Europe PMC
  `fullTextXML`). Six call sites and one user-controlled route reach it. It is wrapped in `tenacity`
  retries and returns only after a cache lookup.
- Full text is already held in memory for the life of one job (`PassageStore`). The database copy is an
  optimisation and a replay aid.
- Reassessment (`POST /evaluation/{id}/reassess`) fetches nothing. It re-derives ratings from stored
  statements. The cache matters for a new run, for repeated fetches inside one AOP job (essentiality,
  subject extraction and the KER runs fetch the same papers) and for re-grounding.
- No UI view and no API route serves stored full text. After a run, nothing re-checks a stored quote
  against text. The corpus manifest and `corpus_digest` hold hashes only.
- A login session lasts 14 days, has no idle timeout, survives restarts and ends lazily (on the next
  request that presents the token). A run does not depend on the session row and outlives logout. Jobs
  record `owner_id` but not the session.
- The server is one process serving many users. `asyncio.to_thread` copies context variables, the
  `concurrent.futures` pools in the assessor and the topic and verdict engines do not.

## Design

### 1. Licence gate (before any download)

New module `backend/retrieval/licence.py`:

- A closed enum `{CC0, PD, CC_BY, CC_BY_SA, CC_BY_NC, CC_BY_NC_SA, CC_BY_ND, CC_BY_NC_ND, OTHER_OA,
  UNKNOWN}` that also keeps the licence version (`4.0`, `3.0`, `2.5`, `IGO`) and the licence URL. The
  normaliser matches parsed tokens, never prefixes, so `cc by-nc` never reads as `cc by`.
- Four signals, in order of trust: the Europe PMC `license` string from the `resultType=core` search
  result Ponder already requests, a Creative Commons URL, the JATS `<ali:license_ref>`, and the JATS
  `<license>` and `<license-p>` text. The default is `UNKNOWN`.
- `ALLOWED_FOR_FULLTEXT` (may be downloaded and cached; CC0, PD, CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA) and `ALLOWED_FOR_VERBATIM_RELEASE` (a quote
  may leave in an export at full length). Two constants, because caching in memory is a smaller use than
  redistribution (decision D1).
- `valid_pmcid()`: `^PMC[1-9][0-9]{0,9}$` after trimming and upper-casing. Called in
  `fetch_fulltext_xml`, `_parse_metadata`, `fetch_metadata_for_pmcids`, the retry-unread route (422 on a
  bad id) and the cache keys. The URL is built with `urllib.parse.quote(pmcid, safe='')`. A hit with no
  real `pmcid` is skipped instead of using `h['id']`.
- `ArticleMetadata` gains `licence`, `licence_url`, `licence_source` (`search_result`, `jats`,
  `batch_lookup`) and `is_open_access`.

Where the gate sits:

1. `partition_by_licence(candidates)` runs before every walker (the callers in `app.py`,
   `orchestrator.py`, `essentiality.py`, `subject_extractor.py`) and returns allowed and refused papers.
   Refused papers are recorded and never reach the network. They take no walk slot and add nothing to
   `consecutive_unrenderable`, so a run of refused papers cannot end the run. Essentiality and subject
   extraction report them as excluded for licence, not as "no data".
2. Bare PMCIDs (retry-unread, reused statements) are resolved first with one batched, throttled metadata
   call. A PMCID missing from the answer, a failed call or a partial answer counts as `UNKNOWN`. Retry-
   unread also checks that each named PMCID belongs to the evaluation's own corpus and caps the list
   length.
3. A defensive check sits inside the public `fetch_fulltext_xml`, outside the `tenacity` retry, reading a
   licence map the client holds (`register_licences(...)`). `PONDER_REPLAY` and a pinned digest go
   through the same check. A pinned digest never authorises a download by itself.
4. After the download, the JATS licence is read only from `front/article-meta/permissions`, and every
   licence element found must be allowed. One restrictive element, a missing licence or a parse failure
   discards the body (no cache, no chunking). A mismatch with the metadata is logged as a metadata
   defect with the PMCID. This is defence in depth. The pre-download decision rests on the search result
   or the batch lookup.
5. The download is streamed with a hard byte cap (default 20 MB) and parsed with an XML parser that
   refuses entity expansion. `EPMC_API_BASE` must be `https` and on an allowlist unless
   `PONDER_DEV_EPMC_BASE=1` is set, which logs a warning.
6. If Europe PMC's `LICENSE:` search field works as expected (verify live), the allowed set is added to
   the search query and recorded in `RetrievalSpec.oa_filter`, so the ranked pool does not fill with
   papers that will be refused.

Bookkeeping:

- `corpus_manifest` gains `licence`, `licence_url` and `licence_source`, and the new `fulltext_status`
  values `not_open_licence` and `licence_unknown`. Both statuses go into `FAILURE_KINDS`, are treated
  like `not_requested` in `compute_completeness` and in the retry-unread target filter, and get their own
  line in the completeness sentence. A refused paper is not retried on every retry.
- A paper refused for licence yields no new quotes, so evidence coverage falls. A census script
  (`scripts/licence_census.py`, metadata lookups only, no download) reports, for the PMCIDs in recent
  manifests, how many papers each licence class holds. It is run before decision D1 is final.

### 2. Session cache (outside every database)

New module `backend/retrieval/fulltext_cache.py`, memory only. No file, no table, so no backup, copy or
export can hold text, and a restart empties it. "No Ponder-written file" is the guarantee. Swap and core
dumps are a deployment matter (`ulimits core: 0`, encrypted or no swap, to confirm for the container), and
Python gives no guaranteed zeroisation, so a purge means dropping every reference.

- A workspace per login session, found by session digest only, never by user id. Two sessions of one user
  have two workspaces. Text is never shared between users. Auth-disabled mode uses the fixed key `local`
  with the same expiry rules.
- An entry is `(pmcid, jats_sha256) -> (xml, licence, licence_url, source, fetched_at)`. A write with a
  licence outside `ALLOWED_FOR_FULLTEXT` raises.
- Limits: a per-user cap across that user's sessions (default 256 MB), a per-session cap, a process total
  taken from the container memory limit (default 25 percent), a maximum number of sessions and workspaces
  per user, and an absolute maximum workspace age of 8 hours independent of access. Size is measured as
  `sys.getsizeof` or four bytes per character, not the encoded length. Eviction happens inside the
  offending user's own workspaces first. One user's writes never evict another user's entries. When the
  budget is full the write is refused and the job continues, because the job holds its own text.
- Jobs reference their workspace object directly, so there are no leases. Clearing a workspace clears it
  in place. A running job keeps only its own `PassageStore` working set, which ends with the job, and a
  later lookup misses and fetches again under the gate. A workspace in the `closed` state refuses new
  writes, so a late fetch cannot repopulate it after the purge.
- Each job record is stamped with the `session_digest` at creation (like `owner_id`, kept out of the
  public job fields). Logout clears the workspace and does not cancel jobs, because a run that outlives
  its session works from its own memory and saves derived data only (decision D5). Admin revocation,
  account disabling and a password reset by an administrator are security actions. They clear the user's
  workspaces and cancel only that user's jobs.
- One choke point. `close_session` and a new `revoke_user_sessions(user_id)` are the only code that
  deletes from `sessions`. They notify a callback registered by the API layer
  (`store.on_session_ended`), so the store layer does not import the retrieval layer. The notification
  fires before the delete and is idempotent. An AST test fails on any `DELETE FROM sessions` outside
  `store/accounts.py` and `store/db.py`. Call sites to move: the five in `admin.py` (reject, disable,
  password reset, role change, account removal), `set_email` in `db.py`, lazy expiry in `get_session`,
  the tombstone deletion added by step 5, and any session rows moved by a split or restore.
- A sweeper task started at startup runs every few minutes and is driven by the list of workspaces. For
  each it checks the session row with one query and purges it when the row is missing or expired, when
  the idle limit passed (default 60 minutes, decision D4) or when the maximum age passed. The loop
  catches and logs exceptions and continues, and its last-run time is shown on the admin health route.
  Startup refuses to run with the cache on if more than one worker is configured, because a purge in one
  process cannot empty another process's memory.
- `EpmcClient(cache=...)` takes an optional cache. `None` means no caching, so scripts and the CLI need no
  scope. The gate does not depend on the cache. The full-text walkers receive the cache handle explicitly,
  because the `concurrent.futures` pools do not inherit context variables.
- `CausalityStore.cache_jats`, `get_cached_jats` and `list_jats_revisions` are removed.

### 3. Remove `pmcid_cache` from the databases (before the split goes live)

- `catalogue_map.DROPPED_TABLES = {'pmcid_cache', 'pmcid_cache_migrated'}`. `split_base_ddl` omits them,
  `split_db` skips them without copying or refusing, and the static "no unmapped table" test allows
  them only inside migration 2's history.
- A numbered migration drops the table, registered `dbs=(assessments,)`. For a single-file install the
  database is then rebuilt into a fresh file (the split staging path or `COPY FROM DATABASE`), checkpointed
  and swapped in, because DuckDB frees dropped blocks without overwriting them (verify live). A test
  greps the rebuilt file for `<article`.
- Split installs skip the copy, so the new files are clean from the start.
- Old copies that still hold the table: `causality.duckdb.before-aop189-*`,
  `causality.duckdb.pre-migration-v*`, `causality.duckdb.bak-1.5.6`, the retained
  `*.pre-split-*` file and the pre-split backup directories, and `test_runs/db/*.duckdb`. The live
  migration scrubs each one (copy, drop `pmcid_cache`, rebuild, replace) after the owner confirms. The
  `legacy` archive is written without the table.

### 4. Derived data that stays

| Kept | Where |
|---|---|
| PMCID, PMID, DOI, title, journal, year, APA 7 reference, licence string | `articles_metadata` in the assessment payload |
| Licence, licence URL, licence source, licence check time | `corpus_manifest`, and `source_licence`, `source_licence_url`, `licence_checked_at` on each grounded statement and bank row |
| `jats_sha256`, `paragraph_count`, `fulltext_status` | `corpus_manifest`, `corpus_digest` (hashes only) |
| Cited evidence quote, offsets, section path | grounded statements (statements file) |
| Verification triple per quote: SHA-256 of the normalised quote, SHA-256 of the normalised sentence or paragraph around it, offsets | grounded statements |
| Annotations and structured assessments | assessment payloads |

No abstract, no snippet of an abstract and no summary derived from full text is kept for a paper outside
`ALLOWED_FOR_FULLTEXT`. Claims are Ponder's own wording. The quote is the only third-party text carried.
Existing rows are backfilled with `UNKNOWN` and resolved by the batch lookup, and an `UNKNOWN` quote behaves
as the most restrictive tier in every release surface.

### 5. Quotes in exports and public surfaces (decision D3)

- The stored quote stays as grounded, because span identity depends on its sentence boundaries.
- One function, `quote_for_release(statement)`, is the only way a quote leaves on a release surface. It
  returns the full stored quote when the paper's licence is in `ALLOWED_FOR_VERBATIM_RELEASE`, and
  otherwise a quote cut at a sentence boundary to `EXPORT_QUOTE_MAX_CHARS` (default 240) or no quote at all
  with the offsets and the identifiers kept. It uses its own constant, not the prompt window
  `QUOTE_WINDOW_CHARS`, and the cap is recorded in the run fingerprint as the prompt window already is.
- Release surfaces: `xml_builder.py`, `aopwiki_xml.py`, `aop_tables.py`, the Markdown and HTML reports, the
  statement bank projection used outside a project, `ponder_snapshots` (applied when a snapshot is frozen),
  the filtered release export and any public route. A route-inventory test fails when a route returns a
  statement field without it.
- Authenticated members of the owning project see the stored quote with a licence badge in the working
  views (`GET /evaluation/{id}`, `/statements`, `/xml`, `/session-log`, the statement bank inside a
  project). These are working copies of the member's own assessment. This is a decision for the owner
  (D3) because the steward would prefer the same function on every route.
- Every printed reference carries its licence through one shared module, `for_source_paper(pmcid)`, built
  next to `export/licence.py` and driven by the enum in `retrieval/licence.py`. A mixed-licence export
  carries a file-level header that lists each licence present. A reference with an unknown licence prints
  "licence not established, do not redistribute the quote". The BY-SA notice is carried when a BY-SA quote
  is released.

### 6. Replay and verification

- A reader of a deposit re-verifies a quote with the `VERIFY.md` and script that ship with it
  (`scripts/verify_corpus.py`, refetch only). The script names the endpoint, applies the licence gate,
  normalises whitespace and Unicode (NFC), and reports `match`, `quote_found_digest_changed` (the quote hash
  is found at other offsets), `not_found` or `not_open_licence`. It reads no cache and never downloads a
  paper that fails the gate.
- `PONDER_REPLAY` and `pinned_sha` mean re-fetch under the gate and compare the digest. A changed digest or
  a refused paper gives a named state (`digest_changed`, `not_open_licence`) instead of `ReplayCacheMiss`.
- `eval/frozen.py` and `scripts/mint_eval_fixture.py` keep coordinates and digests only, and their
  docstrings are corrected. Existing minted fixtures are scanned for JATS markup.
- `scripts/verify_corpus.py --refetch` calls a method that does not exist (`fetch_fulltext` instead of
  `fetch_fulltext_xml`). Fixed here.
- `test_runs/warm_cache.py` and the template copy in `test_runs/run_batch.py` are retired. For the
  reproducibility study the replicates run in one process that shares one cache, or re-fetch per replicate
  and report `digest_changed` (owner choice).

### 7. Other places that hold article text

- `/tmp/grounding_logs/*.json` hold snippets of 150 to 300 characters and are never cleaned. They are
  written only when `PONDER_GROUNDING_DEBUG` is set, to a mode 0700 directory on tmpfs, and hold a hash and
  a length by default. The directory is deleted at startup and at session close.
- Parser exceptions can embed a fragment of the document. Logs and job errors report the exception class
  and the PMCID only. A test fails when a `log.*` call receives `r.text`, `xml_text` or a passage.
- The user-facing text that describes Europe PMC as "CC BY 4.0 (API usage per EBI terms)" (`api/app.py`
  near 2123) is replaced by a statement that each article carries its own licence, with a link to the
  Europe PMC terms and an access date (verify live). The privacy notice, terms of service and
  `docs/EXPORTS.md` describe the cache lifetime as owner policy and data minimisation. They do not present
  it as a copyright safeguard.

### 8. Guards

- An export guard test builds every bundle type and asserts no JATS markup and no quote above the cap
  unless its licence allows it. The same check runs at `attach_bundle_files` and `zip_bytes` and in the two
  page builders that zip on their own.
- A scan of the deposit tree, `tests/` and `eval/` fixtures for `<article` and `<body`.
- A test that no database column holds article body text.
- One test per way a session ends (logout, lazy expiry, sweeper, admin revocation, disabled account, role
  change, password reset, email change, account removal) that the workspace is empty afterwards.
- A test that nothing is written under any Ponder-controlled directory by the cache.
- Gate tests: no request reaches `fullTextXML` for an unknown, restricted or malformed id; retry-unread with
  a restricted PMCID, a hostile id (`PMC1/../x`, `X?format=`, percent-escapes) and a PMCID outside the
  evaluation's corpus makes no request; a body with two licence elements (one restrictive) is discarded;
  a spoofed `EPMC_API_BASE` is refused; a replay with a pinned digest still goes through the gate; each of
  the six call sites has its own test.

## Rollout (items 7a to 7c of the roadmap, 7a and 7b before the live split)

7a. Licence module, PMCID validator, metadata fields, `partition_by_licence`, the defensive check, byte cap,
    `EPMC_API_BASE` rule, completeness handling, retry-unread checks. Manifest columns and statuses by
    migration registered `dbs=(assessments,)`. Census script.
7b. Memory session cache, one purge choke point with the callback, job stamping, sweeper, removal of the
    three store methods, `DROPPED_TABLES`, the drop migration and rebuild, and scrubbing of old copies.
    Lands before split step 6 and before the live split, so the split never writes unlicensed text.
7c. `source_licence` and the verification triple on statements and bank rows (backfill `UNKNOWN`),
    `quote_for_release` and the route inventory, per-reference licence, replay and verifier rework,
    `VERIFY.md`, guard tests and notices. Lands before any deposit or public release.

## Decisions needed

| # | Decision | Default in this plan |
|---|---|---|
| D1 | Which licences count as known open | Owner answer 2026-12-15: no commercial Ponder instance is planned, so non-commercial licences are acceptable for caching. May be cached: CC0, PD, CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA. May be released as a full quote: CC0, PD, CC BY. Quotes from BY-SA and the NC licences are cut at the cap in exports, because a deposit can be reused commercially by others and a BY-SA quote may bring share-alike. The no-derivatives licences (CC BY-ND, CC BY-NC-ND) stay held until counsel answers whether quoting and chunking is a derivative. The architect would allow CC BY-ND for caching. Run the census first. This settles `docs/licensing_decisions_2026-12-16.md` B4 as B4-i plus B4-iv. |
| D2 | An article flagged open access whose licence cannot be read | Treated as not open and not downloaded. A per-run opt-in to read such articles in memory is rejected, because it downloads text not shown to be open. |
| D3 | Stored quotes | Kept as grounded. `quote_for_release` applies on every release surface. Members of the owning project see the stored quote with a licence badge in working views. |
| D4 | Idle limit | 60 minutes of no access, with an 8-hour absolute maximum. Session length stays at 14 days. |
| D5 | Logout while a run is in progress | The workspace is cleared in place and the run continues from its own memory. Admin revocation and account disabling cancel that user's jobs. |
| D6 | Scope of the cache | Per login session, as required. A per-job cache would be simpler, and today's only real reuse is inside one AOP job. The session scope is kept because the owner asked for reassessments within a session. |

## Tests

New: licence normaliser table (every Europe PMC string seen, URLs, JATS elements, `cc-by-nc-sa`, `CC BY-NC`,
`/licenses/by-nc/4.0`, garbage), gate and walker behaviour, hostile ids, spoofed base URL, byte cap,
completeness and retry-unread filters, session purge on each way a session ends, job stamping, sweeper
heartbeat, caps and eviction, closed-workspace refusal, no file written, rebuilt file free of `<article`,
`quote_for_release` by licence, route inventory, export guard. Changed: `tests/unit/test_jats_cache.py`,
`test_store_concurrency.py` (uses `cache_jats` as its workload; move it to `save_corpus_manifest`),
`test_run_provenance.py`, `test_verify_corpus.py`, `test_split_migration.py` and `test_split_attach.py`
(list `pmcid_cache`), deploy-safety tests that list tables, replay tests.

## Not part of this plan

- The reassess route does not copy the user's API key into the job as `/evaluate` does, so it may fall back
  to the installation key. This is a separate defect found during the survey.
- Counsel's answers on quotation and share-alike (`docs/licensing_decisions_2026-12-16.md` B4-iii and C4).
- Europe PMC behaviour and licence vocabularies that need a live check: the `license` field values, whether
  `LICENSE:` works as a search clause, what `fullTextXML` returns for a non-open record, and Europe PMC's
  terms for metadata and abstracts.
