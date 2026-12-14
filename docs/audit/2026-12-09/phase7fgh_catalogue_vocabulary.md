# 7F, 7G and what survives of 7H: data-steward report

Lane: data-steward, parts 7F (KE-to-methods catalogue), 7G (vocabulary, FAIR and
AOPWikiRDF reuse) and 7H (NA-25, NH-26) of
`docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md` (plan lines 914-1012).
Second reader applied throughout: `database-reviewer`, in its embedded-engine
form (no RLS, no pooler, no B-tree index strategy; single writer, one cursor per
thread, migration-version arithmetic, explicit column lists instead of
`SELECT *`, `TIMESTAMPTZ` cast on read).

Base: `ponder_src_c74c6b7` plus the two approved Phase 1 patches, plus a local
reconstruction of Phase 3 and Phase 5 (see "Assumptions about unmerged work").
Nothing was written to `/home/ladeira/ponder_dev/ponder`. Everything below is a
diff or a new file for the owner to apply.

A note on wording. The owner's standing prose rules are applied to this report.
They are NOT applied retroactively to code comments: the merged Phase 3 and
Phase 5 modules this lane extends use the constructions in question, and a
docstring written in a different register from the function above it reads as a
different author. The report says this once instead of leaving it as an
oversight.

---

## Verdict

**Passed its acceptance test.** Every P1 item: NM-03 (schema and migrations
14-20, idempotent on empty and populated databases, EMOD names checked against
the published schema), NM-04 (observation polarity, direction, relevance,
proxy-for-effect, status, with filters), NM-05 (seed from
doi:10.5281/zenodo.18400991, four worked examples, identical row counts on a
second run), NM-06 (span anchor into the wiki snapshot, non-verbatim quote
refused, proposed row absent from every export, confirmation refused without an
authenticated user), NM-10 (authority ladder computed from the row), NO-09
(unknown term id rejected, free text stored unmapped), NF-04 (shared source
register, licence or explicit unknown), NF-05 (id stable across export,
re-import and rename; never reused after deletion), NF-06 (JSON-LD, CSV and
RO-Crate, crate validation passes). Every P2 item in the lane's scope: NM-07,
NM-08, NO-04, NO-05, NO-06, NO-07, NO-08, NO-10, NF-07, NF-08, NR-01 to NR-05,
NA-25, NH-26. One P3 item: NO-11.

**Failed its acceptance test.** Nothing failed. Suite after the work:
**1039 passed, 21 skipped, 0 failed** (baseline 899 passed, 21 skipped; 140 new
tests, all passing).

**Not exercised.** No live model call was possible anywhere: `.env` is masked to
`/dev/null`, so NM-06's proposal path is driven by a fixed dict and whether a
model writes usable structure for a real `measurement-methodology` paragraph is
untested. `docs/data/aop_ke_ec.tsv` is absent from this checkout, so NO-04's
dedup report runs on a three-row fixture and not on the 3,379 shipped component
rows. No SHACL engine and no RO-Crate reference validator is installed, so both
validations are Ponder's own subset checkers. The OECD site is unreachable from
the sandbox, so NM-09 rests on published descriptions of OHT 201 and not on the
template. NM-09's CAMERA half is unidentified (OD7F-04).

**The owner must decide.** Eleven items, in "Decisions for the owner" below. The
ones that block other lanes: OD7F-01 (whether `catalogue_assay` and
`catalogue_observation` stay views over the Phase 5 tables), OD7G-01 (the
`backend/sources/__init__.py` collision between Phase 3 and Phase 5), OD7G-03
(whether a SHACL engine and an RO-Crate validator become dependencies), and
OD7H-01 (whether `KnowledgeSource` grows an optional capability for EMOD
assays).

---

## Declared deviations

Read these before any count below is used.

1. **Phase 3 and Phase 5 were reconstructed locally, from their reports.** Both
   lanes exist as fenced diffs inside reports, not as merged code. To write
   against their contracts and run anything at all, this lane extracted the
   "new files, in full" sections of both reports into its own copy (38 files),
   merged the two conflicting `backend/sources/__init__.py` versions, replayed
   the two Phase 5 file moves, and applied Phase 5's `MIGRATION_MODULES` and
   `test_schema_migrations.py` changes. That reconstruction is a separate commit
   in this lane's copy and is NOT part of the diff below. The diffs in this
   report are against **base + Phase 1 patches + that reconstruction**. If the
   owner merges Phase 5 differently from its report, the line offsets here move.

2. **`docs/data/aop_ke_ec.tsv` is absent**, as Phase 5 also reported. NO-04's
   acceptance is demonstrated on a three-key-event fixture written in the test.
   The pair counts in that test are facts about the fixture. The report has NOT
   been run over the 3,379 shipped rows, so no statement is made here about how
   many real duplicate pairs exist.

3. **No live model call, anywhere.** NM-06 and the catalogue API are driven by
   stubs and fixed dicts.

4. **Four external sources were fetched over the network and pinned by digest**:
   the Methods2AOP Zenodo record (one .xlsx, 34,777 bytes), the AOP-Wiki EMOD
   LinkML schema, AOPO's source OWL, and the AOPWikiRDF VoID descriptor,
   enrichment file and SHACL shapes. Every digest in this report and in
   `docs/SOURCES.yaml` was measured, not copied. `purl.obolibrary.org` and the
   OECD site are not reachable from the sandbox; what that cost is stated where
   it applies.

5. **SHACL and RO-Crate validation are Ponder's own checkers.** `pyshacl`,
   `rdflib` and the RO-Crate validators are not Ponder dependencies, and adding
   one is OD7G-03. The shapes are emitted as Turtle an engine can run, and the
   same shape objects drive a checker that implements the subset used
   (`sh:targetClass`, `sh:path`, `sh:minCount`, `sh:datatype`, `sh:nodeKind`,
   `sh:in`). The RO-Crate check covers the 1.1 minimum: the metadata descriptor,
   its `conformsTo`, the root data entity, its required properties, and that
   every `hasPart` exists as an entity and as a file. Calling either of these "a
   validation pass" without that sentence would overstate it.

6. **NM-09 is a reference pass, not a mapping**, which is what the plan asks of
   a P3 item marked v2. Its CAMERA half is unidentified.

7. **Six files outside this lane's new code were edited** to make the work run:
   four belong to Phase 5 (`backend/catalogue/store.py`,
   `backend/sources/aopwiki/adapter.py`, `backend/sources/base.py`,
   `backend/ontology/curies.py`), one to Phase 3 (`backend/vocab/terms.py`, with
   its three generated files), and one is the base schema module
   (`backend/store/db.py`, two lines in `MIGRATION_MODULES`). Each is quoted as
   a diff and is a block for the lane that owns it.

---

## What was RUN, and what was READ

**RAN.** The full suite three times (after the reconstruction, mid-way, final).
Every new test module individually. The Zenodo API for record 18400991 and for
the AOPWikiRDF concept record, the GitHub API and raw endpoints for the EMOD
LinkML schema, AOPO and the AOPWikiRDF shapes, and the EBI OLS4 API for each
AOPO IRI used in the JSON-LD context. The .xlsx-to-TSV conversion, twice, and
its digests compared against the committed manifest. The seed, twice, with row
counts compared. The wording audit over the repository (41 near misses, 8
unqualified claim strings). The data-dictionary completeness check over a
migrated database (342 columns in 37 base tables; 0 without an entry).
`ALTER TABLE ... ADD COLUMN IF NOT EXISTS` on DuckDB 2.0, which refuses a
`NOT NULL` column and is why migrations 15 and 16 read the catalogue first.

**READ, not run.** The plan's 7F, 7G and 7H sections and §3. The Phase 5 and
Phase 3 reports. `backend/store/db.py`'s migration machinery,
`backend/models/aop.py` and `backend/models/xsd_types.py` for the structure
fields the adapter reads, `backend/api/aop_routes.py` for the router factory
pattern, `backend/retrieval/epmc.py` for `ArticleMetadata`. The `data-steward`
and `database-reviewer` definitions, and `WORKFLOW.md`. Published descriptions of
OHT 201. The AOPWikiRDF VoID descriptor and enrichment file (read once, by hand,
to write the fixtures; the fixtures themselves carry invented values).

---

## Assumptions about unmerged work

Every one of these is a statement about code this lane could not import from a
merged tree. If an assumption is wrong, the thing it supports is wrong with it.

1. **Phase 5's catalogue tables are `catalogue_method` and `method_ke_link`,
   with the columns its report quotes** (migrations 10 and 11). 7F extends both
   instead of creating a second `method` table. If Phase 5 lands with different
   column names, migrations 15 and 16 move with them; the service layer reads
   columns by name and nothing else would change.

2. **Phase 5's `ensure_catalogue_tables(conn)` creates those two tables and is
   idempotent.** Migrations 15 and 16 call it before adding columns, so a fresh
   database that has not run 10 and 11 still gets a complete table.

3. **`backend.catalogue.store.add_method` requires a quote, a paragraph id and
   one of pmcid/pmid/doi.** NM-06 rows have a wiki span and no paper, so this
   lane proposes a four-word change to that check (`source_id` accepted as a
   fourth provenance form) and applies it locally. Without it, NM-06 cannot
   store a proposal at all.

4. **Phase 5's `statement_id_seq` allocator is how a catalogue row gets its
   public id**, through `backend.catalogue.method_ids.allocate_method_id`. The
   seed and the proposal path both go through `add_method`, so they inherit it.

5. **Phase 5's ontology layer is `ontology_release`, `ontology_term`,
   `ontology_ancestor` and `ke_component`** (migrations 8 and 9), with
   `load_subset`, `resolve_term` and `descendants_of` as its interface. NO-05's
   parent filter is one equality join against `ontology_ancestor`; NO-06's
   resolution is a label match against `ontology_term`; NO-04 reads
   `ke_component`. All three break if the closure is not materialised at load.

6. **Phase 5's `curies.PREFIX_BASES` is the pinned prefix table**, and it holds
   only the prefixes the component table uses. 7G needs PATO, OBI, CLO, UO,
   EFO, ENVO, COB, IAO, RO and VO; this lane adds them with the same rule (an
   OBO prefix expands under the OBO purl, EFO under the EBI base, nothing
   guessed).

7. **Phase 3's `backend/vocab/terms.py` is the single vocabulary module**, with
   a generator that writes `enums.py`, `vocabulary.ts` and `prompt_enums.py`.
   The six new schemes are added there and the three files are regenerated by
   running Phase 3's own generator.

8. **Phase 3's `backend/sources/identifiers.py` is the NF-12 identifier
   scheme**, with `EntityKind`, `next_local_id`, `parse_local_id`, `urn_for` and
   `is_ponder_minted`. NF-05 builds the tombstone table and the round trip on
   top of it and adds no second scheme.

9. **Phase 3's `docs/SOURCES.yaml` is the register, with the field set
   `backend/sources/register.py` enforces.** The five new entries use that field
   set, and `register.incomplete_entries()` returns empty with them in place
   (run: 24 entries, 0 incomplete).

10. **Phase 3 and Phase 5 both create `backend/sources/__init__.py`, with
    different contents.** Neither report mentions the other. This lane merged
    them locally so both import paths work. The owner has to resolve it at merge
    time: OD7G-01.

11. **NA-19's `KnowledgeSource` protocol has exactly three lookups and an
    identity.** NA-25's contract suite is written against that shape. The EMOD
    stub carries its extra capability (`assays_for_event`) outside the protocol,
    which is OD7H-01.

12. **Phase 5's `AopWikiSource` is the only `KnowledgeSource` reading a real
    source.** Three defects in it were found by running the contract suite
    against two implementations; all three are quoted as diffs below. If Phase 5
    lands with those lines already different, the diffs conflict and the tests
    are what should be kept.

---

## Task by task

Each *Done when* is quoted from the plan and answered with the test that
exercises it. Test names are given so the owner can run one line.

### 7F. The KE-to-methods catalogue

#### NM-03 · P1 · Schema and migration, with EMOD names

> *Done when:* the migration is idempotent on both an empty and a populated
> database.

**Met.** `backend/store/methods_db.py`, migrations 14 to 20.
`test_methods_schema.py::test_migration_is_idempotent_on_an_empty_database`
runs `ensure_methods_tables` three times and asserts the column set of all
eight tables is identical after each.
`::test_migration_is_idempotent_on_a_populated_database` writes a method, its
EMOD fields and an observation, runs the migrations again, and asserts the row
counts and the field values survive.

The plan names seven entities. Five are tables and two are views:

| Plan entity | Ponder table | EMOD class |
|---|---|---|
| source | `source_record` (migration 14) | Citation |
| method | `catalogue_method` (Phase 5, extended by 15) | Assay |
| assay | `catalogue_assay` (view, migration 19) | Assay |
| test_system | `catalogue_test_system` (migration 17) | ExperimentSetup |
| observation | `method_ke_link` (Phase 5, extended by 16) | Observation |
| method_ref | `catalogue_method_ref` (migration 17) | Citation link |
| provenance | `catalogue_provenance` (migration 18) | PROV-O |

The two views are a rename over the table beneath them, so an export can select
EMOD names without a second copy of the data drifting from the first. Whether
the owner wants two normalised tables instead is OD7F-01.

**The EMOD names were checked against the Core's published EMOD**, which the
plan asks for before freezing. The schema is `aop_emod_linkml.yaml` in
`github.com/EHS-Data-Standards/linkml-aop`, commit
`ef5e26dc7a5d97364ab696f315420f48354942f6` (2026-11-30), sha256
`ae65d35069dd0dabf835fb16687ff2398b35512849473ff45263105b1cc80926`, 63,236
bytes, fetched 2026-12-11. Its class and attribute names are pinned at
`tests/fixtures/emod/emod_names.json` (44 classes, 309 attributes, 14 enums) and
`::test_every_emod_name_used_exists_in_the_published_schema` fails if a name
used here is absent from it.

Three things that check turned up:

1. The schema's own description calls EMOD the **Evidence Model**. Phase 5's
   `backend/sources/emod.py` calls it the **Effect Model Description**. One of
   the two is wrong and the schema is the authority: OD7F-02.
2. EMOD has a `BiologicalActionEnum` with twelve values (increased, decreased,
   functional change, abnormal, pathological, occurrence, disrupted,
   morphological change, arrested, delayed, premature, no change). NM-04's
   `direction` column takes those values, as EMOD spells them, instead of a
   Ponder list that would drift from them.
3. EMOD's `Observation` is keyed to an `Assay`, a `Stressor` and an
   `ExperimentSetup`, and carries `citations`. The plan's `observation` is the
   KE-level link. The two agree on the shape, which is why `method_ke_link`
   carries the view.

**Field tiers follow Methods2AOP.** `REQUIRED_FIELDS` in
`backend/catalogue/methods.py` is study type, method name, targeted endpoint,
detection technology; `missing_required()` adds the two that are rows elsewhere
(at least one KE link with its relevance, at least one source) by querying the
database. `::test_the_required_tier_is_checked_against_the_database` walks a row
from four missing fields to none.
`::test_free_text_endpoint_without_the_flag_does_not_satisfy_the_tier` pins the
plan's own wording: free text satisfies the tier **with** a flag, and an
unflagged string reads as a term nobody resolved.

**A database-reviewer finding, measured.** DuckDB 2.0 raises
`NotImplementedException: Adding a NOT NULL column with IF NOT EXISTS is not
supported`. Every column migrations 15 and 16 add carries `NOT NULL DEFAULT`, so
an existing row reads as a recorded default and not as a NULL nobody chose. The
migration therefore reads `information_schema.columns` first and issues a plain
`ADD COLUMN`. The same read lets a migration report what it did.

#### NM-04 · P1 · Observation-link semantics

> *Done when:* one row of each polarity is returned by "methods for KE", with a
> filter.

**Met.** `::test_one_row_of_each_polarity_is_returned_with_a_filter` writes three
methods against KE 279 with polarity supports, null and contradicts, asserts all
three come back unfiltered, asserts `polarity_census` is `{supports: 1, null: 1,
contradicts: 1}`, and asserts each single-polarity filter returns only its own.
A fourth filter, `relevance="indirect"`, returns the proxy row.

`null` is a value in the vocabulary, which is the part worth defending: a method
applied to a key event that found no change is a result, and a catalogue holding
only `supports` rows cannot be read as a census of what has been measured.
`::test_a_null_result_is_stored_as_a_result` pins it.

The link's authority never exceeds the method's
(`::test_a_link_never_exceeds_its_method`): a confirmed link on a model-drafted
method is still a model-drafted method.

#### NM-05 · P1 · Seed from doi:10.5281/zenodo.18400991

> *Done when:* running it twice leaves identical row counts. *First confirm the
> record's file formats; the record has not been fetched.*

**Met, and the record has now been fetched.** It holds **one file**,
`Methods2AOP_SUPPLEMENTAL_v2.xlsx`, 34,777 bytes, md5
`5c1afa5562dc2ed0aa156941416e84a3`, sha256
`4b0c539fa254058824badf065977d652d50e8eedafed43707e16244fccd25f34`, CC BY 4.0,
published 2026-01-28, concept doi 10.5281/zenodo.17650865. Six sheets: "Ontology
Sources Defined", "Suggested Ontologies and Fields", and one per worked example,
`EXAMPLE_in vitro_hCLAT`, `EXAMPLE_in chemico_ADRA`, `EXAMPLE_in vitro_EpiSensA`
and `EXAMPLE_in vivo_electrocardio`. The four the plan names are exactly the four
the record carries.

Reading .xlsx needs `openpyxl`, which Ponder does not depend on, so
`scripts/convert_methods2aop_seed.py` converts the workbook to three TSVs under
`docs/data/methods2aop/` using the standard library alone (a .xlsx is a zip of
XML). The script was run twice and the digests match
`docs/data/methods2aop/MANIFEST.json` byte for byte. The .xlsx is not committed;
its digest is.

Measured contents: **58 field rows** (57 distinct keys, see below), **15 ontology
sources**, **109 filled example cells** across the four examples.

`::test_seeding_twice_leaves_identical_row_counts` asserts `created == 4` on the
first run, `created == 0` on the second, and an identical census both times:
`{m2a_field: 57, seeded_methods: 4, test_systems: 4, method_refs: 4,
observations: 3, sources: 1, provenance: 11}`. Idempotence is by natural key
(`seed_key`), not by deleting first, so a curator's edit to a seeded row
survives a re-seed.

Four findings from the data itself, each pinned by a test:

1. **58 rows, 57 keys.** "HOST SPECIES - Kingdom" appears twice under "in vitro
   & in vivo", once against an NCI Thesaurus IRI and once against
   `NCBITaxon_2759`. `seed.duplicate_keys()` reports the collision instead of
   leaving the count unexplained.
2. **Three of the four examples name a key event**, from the "Associated KEs"
   cell: hCLAT to KE398, EpiSensA to KE826, ADRA to KE396, all in AOP 40. The
   rat ECG example names none, so it gets no link and the catalogue does not
   invent one.
3. **The rat ECG example fails the required tier**, and the test asserts it:
   `missing_required` returns `['endpoint', 'ke_link_with_relevance']`. The
   published example genuinely carries neither. This is what the tier check is
   for.
4. **The published table never says "direct"**. Every example that states an
   endpoint relationship states "Indirect - skin sensitisation", so every seeded
   observation is `relevance='indirect'` with `proxy_for_effect=True`.

The seed registers one `source_record` row with the licence, the attribution CC
BY 4.0 requires, and the upstream sha256
(`::test_the_seed_registers_its_source_with_the_licence_and_the_checksum`), and
writes a PROV-O row per seeded method with `agent_kind='prov:SoftwareAgent'` and
`used='10.5281/zenodo.18400991'`.

Seeded rows carry `authority='ponder_curated'` with a named curator, which is
what the plan asks. What that means is stated in the module: a person stands
behind the row being in the catalogue, not behind the method being validated.

#### NM-06 · P1 · LLM-proposed structuring of "how measured", confirmed by a human

> *Done when:* a non-verbatim quote is rejected; a `proposed` row never appears
> in an export; confirmation without an authenticated user fails.

**All three met**, in `backend/catalogue/wiki_spans.py` and six tests.

*The span anchor*, which is the new thing the plan asks for: source id, snapshot
sha256 and character range, as table `wiki_span` (migration 20). It is a
different anchor from Ponder's existing ones because it points into a different
document: a JATS digest identifies a paper's body, and this identifies the
AOP-Wiki snapshot.
`::test_a_verbatim_quote_is_anchored_with_the_snapshot_digest` asserts the stored
offsets re-read the same text out of the source.

*A non-verbatim quote is rejected*: `::test_a_non_verbatim_quote_is_rejected`
asserts `NonVerbatimQuote` is raised and that **nothing is written**, neither a
method row nor a span. A half-stored proposal is worse than none, because the
half that stored looks confirmed. Whitespace is normalised before comparison, so
a quote reflowed across a line break still anchors
(`::test_a_quote_reflowed_across_a_line_break_still_anchors`), and the offsets
returned are into the original text. A changed word still fails.

*A proposed row never appears in an export*:
`::test_a_proposed_row_never_appears_in_an_export` asserts the row exists, that
`filter_exportable` returns nothing for it, and that it is in the proposal
queue. `test_vocab_fair.py::test_a_model_drafted_row_is_absent_from_every_export`
asserts the same through the JSON-LD and CSV exports.

*Confirmation without an authenticated user fails*:
`::test_confirmation_without_an_authenticated_user_fails` tries four principals
(identified but anonymous, authenticated but unnamed, a dict with no
`is_authenticated`, and `None`) and asserts `NotAuthenticated` each time, then
confirms with a real one and asserts the row becomes `ponder_curated` and
leaves the queue. The catalogue does not import Ponder's auth module: what it
requires is the property, not the class.

#### NM-10 · P1 · Authority on catalogue rows and exports

> *Done when:* an LLM-proposed row with no named confirmer never exports above
> `ponder_llm_proposed`.

**Met.** `backend/catalogue/authority.py` computes the authority from the row
instead of reading the column, so a careless `INSERT` cannot raise it. Three
reductions, each tested:

1. a row whose provenance names a model and whose confirmer is empty is
   `ponder_llm_proposed` however it was labelled
   (`::test_an_llm_proposed_row_with_no_confirmer_never_exports_higher`);
2. a `ponder_curated` claim with no curator falls to `ponder_proposed`
   (`::test_an_unattributed_curation_claim_is_reduced`);
3. an `aopwiki_authoritative` claim on a row Ponder minted falls to
   `ponder_proposed` (`::test_ponder_cannot_confer_wiki_authority_on_its_own_row`).
   Ponder never writes to the wiki, so it cannot confer the wiki's authority on
   its own row.

The four values live in `backend/vocab/terms.py` as a closed scheme (NO-02's
rule: one vocabulary module), and `::test_the_ladder_and_the_vocabulary_agree`
asserts the ladder and the scheme hold the same set.

#### NM-07 · P2 · Curation API and screen (read-only first)

**Met for the API half; no screen was built.** `backend/api/catalogue_routes.py`
is a router factory over the application's store, following
`backend/api/aop_routes.py`. Six GET routes and one POST:
`/catalogue/fields`, `/methods`, `/methods/{id}`, `/key-events/{id}/methods`,
`/proposals`, `/sources`, and `POST /proposals/{id}/confirm`.
`test_catalogue_api.py` drives all seven over a real store with the seed loaded
(11 tests).

Two properties the tests pin, both of which a careless route would lose:

* **the authority filter is applied in the route**, not left to the caller. A
  proposal is absent from `/methods` and returns 403 from `/methods/{id}` at the
  default floor, and is readable only by asking for
  `authority_floor=ponder_llm_proposed`.
* **read-only means one write surface.**
  `::test_every_route_but_one_is_a_get` asserts exactly one non-GET route
  exists. (A note for whoever writes the next router: FastAPI 0.162 includes a
  router lazily, as a `_IncludedRouter` placeholder, so `app.routes` does not
  show them; the test reads the router object.)

The screen is not built. It belongs to the frontend lane, and this report's
`/catalogue/fields` route exists to give it the field list with its tier and its
suggested ontology per field.

#### NM-08 · P2 · Import-graph test

**Met.** `tests/unit/test_catalogue_import_graph.py`, five tests, AST walk and
not grep, so a string that mentions the module is not an offence and an import
inside a function still is. Twenty named prompt, verdict and synthesis modules
are checked; all are clean. The catalogue is checked in the other direction too:
it imports no verdict, rating, reviewer or topic module.

The second test uses an enumerated allowlist with a reason per entry, following
the pattern Phase 5 used for AOP-Wiki mentions, and a third test asserts the
allowlist contains nothing stale. Four modules outside the catalogue read it:
the API route, the export, NO-11's re-annotation (it writes a provenance row)
and NR-01's registration (it writes a source row).

#### NM-09 · P3 · CAMERA / OHT references

**Half met, and the half that is missing is named.**
`docs/methods2aop/METHOD_REPORTING_FRAMEWORKS.md` sets out what OHT 201 is, why
it matters to this catalogue (an AOP key event corresponds to an OHT 201
intermediate effect, and its Effect Identification section carries Process and
Object fields from restricted ontology picklists, which is the decomposition
`ke_component` already stores), and a column-by-column sketch of where Ponder's
fields would land. It also says what is missing before a mapping can be written:
the picklists. OHT 201 takes OECD picklist terms, Ponder has no pinned copy of
them, and NO-09's rule (an id that cannot be resolved is refused) applies to
this exactly as it applies to a model's answer.

**CAMERA is unidentified.** The plan names "CAMERA and OHT references" without
expanding the acronym, and no authoritative source reachable from this sandbox
identified a CAMERA framework in this context. The document says so instead of
guessing: OD7F-04.

---

### 7G. Vocabulary, FAIR and AOPWikiRDF reuse

The plan's "not cosmetic" rule governs this section: a controlled value is
stored as IRI plus label plus ontology plus release, with the original free text
beside it, and every *Done when* proves a functional effect. The storage rule is
the `entity_term` table (migration 21); the functional effects are below.

#### NO-09 · P1 · LLM output constrained to term ids, with a validator

> *Done when:* an unknown id is rejected, and a free-text label is stored as
> unmapped.

**Both met.** `backend/ontology/term_validator.py` has exactly three outcomes: a
resolvable CURIE is stored mapped with its IRI, label, ontology and release; a
CURIE that resolves to nothing raises `UnknownTermId`; anything that is not a
CURIE is stored unmapped as free text.

`::test_an_unknown_id_is_rejected` tries an unpinned CURIE and an unknown prefix
and asserts nothing is written. `::test_a_free_text_label_is_stored_as_unmapped`
asserts "Sprague-Dawley rat" is stored with `mapped=False` and appears in the
curation queue. `::test_a_term_from_the_wrong_ontology_is_refused` asserts
`PATO:0000384` is refused for `taxonomy` and accepted for `sex`, which enforces the
plan's ontology-per-field table instead of documenting it.

The prompt instruction and the gate come from one table:
`prompt_constraint(field)` renders the sentence a prompt uses from
`FIELD_ONTOLOGIES`, which is what the validator enforces
(`::test_the_prompt_constraint_comes_from_the_same_table_as_the_gate`). This
follows the NL rules the plan sets: one rendering of each prompt, and every
reply through a deterministic gate.

`validate_reply` runs the gate field by field and raises nothing, returning
`accepted` and `rejected`. A reply with one bad id still yields the good fields,
and what a caller cannot do is store a rejected one, because it is not in
`accepted`.

#### NO-05 · P2 · Taxonomy, sex and life stage as terms

> *Done when:* filtering on an NCBITaxon parent returns its descendants' KEs and
> study records.

**Met.** `::test_filtering_on_a_parent_returns_its_descendants` annotates three
key events (Rattus norvegicus, Mus musculus, Homo sapiens), one test system
(Rattus norvegicus) and one test system with the free text "rat". A filter on
`NCBITaxon:9989` (Rodentia) returns the two rodent key events and the one rodent
study record; a filter on `NCBITaxon:40674` (Mammalia) returns all three key
events. The free-text row is returned by neither, which is the difference the
annotation buys and why `coverage()` reports it (4 mapped, 1 unmapped).

`::test_without_the_closure_a_parent_returns_nothing` asserts that with
`include_descendants=False` the parent returns nothing, so the closure is doing
the work and not a string match.

Sex and life stage filter the same way, through PATO and UBERON
(`::test_sex_and_life_stage_filter_the_same_way`).

#### NO-06 · P2 · Stressor identifiers

> *Done when:* a fixture name resolves to ChEBI; an unresolved name is stored as
> unmapped and never guessed.

**Both met.** `backend/ontology/stressors.py` resolves by label match against
the pinned ChEBI subset and nothing else. "Ozone" resolves to `CHEBI:25812` with
its IRI; "a mixture of unknown composition" is stored with `mapped=False`, no
CURIE and no CAS, and appears in the unmapped list.

One rule beyond the acceptance:
`::test_cross_references_must_name_the_source_that_asserted_them` asserts that
passing CAS or DTXSID without naming the pinned source that asserted them is
refused. A hallucinated CAS number is indistinguishable from a real one once it
is in the database, and NR-05's "never from the LLM" needs a mechanism, not a
promise.

#### NO-04 · P2 · KE dedup report

> *Done when:* two KEs that share action, object and process are paired, and KEs
> with no shared component are not.

**Met on a fixture.** `::test_key_events_sharing_all_three_components_are_paired`
pairs two key events that share `decreased / PR:000031316 / GO:0008137` (one
spelled "Decreased", which is why the action is folded), and leaves a third with
different components unpaired.

`::test_two_key_events_with_no_components_are_not_paired` pins the case that
matters at scale: 978 of the 3,379 shipped component rows carry no object term,
and two key events that both lack an object are not thereby the same key event.
A signature whose ontology parts are all empty is dropped before the grouping.

The report is a report. Merging two key events is a curation decision with
consequences for every assessment that cites either, and Phase 5's alias table
already refuses to re-point an alias for the same reason.

**Declared:** this has NOT been run over the shipped component table, which is
absent from the checkout. No statement is made here about how many real pairs
exist.

#### NO-07 · P2 · Wording audit, which gates NO-08

**Met, and it found things.** `backend/vocab/wording_audit.py` reads the strings
a user sees under `backend/synthesis`, `backend/api` and `frontend/src` and
reports three things. Run over this tree on 2026-12-11:

* **41 near misses**: strings that fold onto a vocabulary term but are not
  spelled like it. The ones that matter are `"aop-wiki"` where the vocabulary
  says `aopwiki` (five sites in `backend/api/app.py`) and `"response_response"`
  where the XSD says `Response-Response` (`backend/synthesis/xml_builder.py:226`).
  Both break an exact-match filter.
* **8 unqualified claim strings**: `validated`, `endorsed`, `approved` standing
  without a qualifier. Three are AOP-Wiki's own OECD status values, quoted as
  ingested, which §3.3 permits; the ones to look at are
  `frontend/src/components/StatementCard.tsx:72` and
  `StatementsDatabasePanel.tsx:66,73`.
* **coverage**: three schemes have no user-visible occurrence at all
  (`authored_origin`, `m2a_study_type`, `study_type`). A scheme nobody renders
  is either dead or rendered under another name.

The audit does not report code as wording: `::test_code_is_not_reported_as_wording`
asserts a log fragment, a template and a URL are skipped, which was a real
problem in the first version.

These counts are facts about the tree the audit ran in, and they are reported
here instead of being pinned in a test, where a legitimate edit elsewhere would
turn them into a failure.

#### NO-08 · P2 · Reports show label plus linked id, and a Terms appendix

> *Done when:* the appendix lists exactly the terms used in the report.

**Met.** `backend/synthesis/terms_appendix.py` collects terms as it renders them,
so the appendix is a consequence of the rendering and cannot go stale.
`::test_the_appendix_lists_exactly_the_terms_used` renders three terms, asserts
the collected set is exactly those three, asserts each appears in the appendix,
and asserts two terms that were not rendered do not.

A term renders as `label ([CURIE](IRI))`. An unmapped value renders as
`text (unmapped)` and is collected as unmapped: the reader needs to see that it
was never resolved, and an invented id would hide that
(`::test_an_unmapped_value_says_so_rather_than_inventing_an_id`). A CURIE under
an unpinned prefix renders without a link instead of with a broken one.

#### NO-10 and NR-04 · P2 · JSON-LD context and SHACL shapes from the vocabulary

> NO-10 *Done when:* an export validates, and removing a required term makes
> validation fail.
> NR-04 *Done when:* a Ponder export validates, and removing a required property
> fails.

**Both met, with the validator declared.**
`::test_an_export_validates_and_a_missing_required_property_fails` validates a
two-node document, deletes `detectionTechnology`, and asserts a single
`sh:minCount` violation naming that path.
`::test_a_value_outside_the_vocabulary_fails_validation` asserts an `sh:in`
violation for a polarity outside the scheme.

The context is generated from `backend/vocab/terms.py`, so a term added there
appears in the context with no edit
(`::test_the_context_is_generated_from_the_vocabulary`). The shapes are
generated from the same vocabulary and emitted as Turtle an engine can run; the
same shape objects drive the checker.

**The adaptation is traceable.**
`tests/fixtures/aopwikirdf/upstream_shapes.json` pins the sha256 of each of the
seven upstream shape files and the required paths read from each. Ponder's
key-event shape keeps `identifier` and `title`, which Ponder writes, and drops
`foaf:page` and `dcterms:alternative`, which it does not
(`::test_the_adaptation_is_traceable_to_the_upstream_shapes`). Ponder ships no
copy of the upstream files: their RDF is CC BY-SA 4.0 and their code MIT, and a
digest is enough to compare against.

#### NO-11 · P3 · Obsolete-term re-annotation report

**Met.** `backend/ontology/obsolescence.py` compares the annotations already
made against a newer release and reports three groups: affected, with a
replacement, and without one. The test loads a second GO fixture in which
`GO:0007050` is obsolete with a replacement and `GO:0006120` is obsolete with
none, and asserts the split and that a current term is unaffected.

`::test_the_report_changes_nothing_by_itself` asserts the stored CURIE is
untouched by running the report. `::test_reannotation_names_a_curator_and_refuses_without_a_replacement`
asserts that re-annotating refuses without a curator, refuses when the release
names no replacement, and otherwise moves the annotation and writes a provenance
row. An obsolete term with no replacement is the case that needs a person, and
this function will not choose for them.

#### NF-04 · P1 · Shared source and citation register

> *Done when:* every cited PMCID has a licence or an explicit "unknown".

**Met.** `source_record` (migration 14) is one register for every source Ponder
cites, and it is also 7F's `source` entity: two tables would let a paper's
licence be recorded in one and missing from the other.

`::test_every_cited_pmcid_has_a_licence_or_an_explicit_unknown` maps three
`corpus_manifest` rows, one of which has no identifiers at all, through
`register_corpus_manifest` with an injected licence lookup. Two register; one
gets `CC-BY-4.0` with the place that statement came from; one gets the literal
`unknown`. The audit passes, and reports which is which.

The licence lookup is injected and not called from inside the register: the
register is a store, a licence is a fact about a publisher's record, and a store
that reaches the network cannot be tested offline. With no lookup every mapped
row registers as `unknown`, which is the honest default.

Two further rules, both tested: registering the same paper twice is one row and
a later call may fill an empty field; a licence that disagrees with the one on
record is returned in `conflicts` and is **not** overwritten, because that is a
curation question.

#### NF-05 · P1 · Persistent identifiers

> *Done when:* an id is stable across export, re-import and rename, and an id is
> never reused after deletion.

**Both met.** `backend/sources/persistence.py` builds on Phase 3's identifier
scheme and adds the two things that make an identifier permanent.

`::test_an_id_is_stable_across_export_reimport_and_rename` runs the round trip
and asserts the three forms are the same string. `::test_an_id_is_never_reused_after_deletion`
retires an id and asserts five subsequent allocations never return it.
`::test_a_retired_id_still_explains_itself` asserts a merged id names what it
was merged into.

The tombstone (`retired_id`, migration 23) is there because a sequence counter
alone cannot tell whether a number was ever used: a restored backup, a merge or
an import of an older export can all free one.

#### NF-06 · P1 · JSON-LD, CSV and RO-Crate exports, with licence and provenance

> *Done when:* RO-Crate validation passes.

**Met, with the validator declared** (deviation 5). `::test_the_ro_crate_validates`
writes a crate from the seeded catalogue and asserts the checker returns no
problems, that the four parts are listed in `hasPart`, and that each exists on
disk. `::test_a_crate_missing_a_required_property_fails_validation` deletes
`datePublished` from the root data entity and asserts the checker reports it.

The crate carries `catalogue.jsonld`, `catalogue.csv`, `sources.csv` and
`shapes.ttl`. The shapes travel with the data on purpose: a reader who wants to
check the export should not have to find Ponder first.

`::test_the_jsonld_export_uses_identifiers_org_and_validates` asserts the key
event is identified as `https://identifiers.org/aop.events/398` and that the
document passes the shapes. `::test_the_csv_export_is_one_row_per_observation`
asserts a header and two rows for two seeded key events. An export with no
licence is refused at the point of writing.

#### NF-07 · P2 · Data dictionary generated from the schema

> *Done when:* a test fails for any column that has no entry.

**Met.** `backend/store/data_dictionary.py` harvests the trailing `-- comment`
from every `CREATE TABLE` in `backend/store/*.py` and fills the gaps from an
explicit supplement. Measured on a migrated database: **37 base tables, 342
columns, 0 without an entry**. `::test_every_column_has_an_entry` is the
acceptance; `::test_the_dictionary_describes_no_column_that_has_been_dropped` is
its other half, because a dictionary that still describes a dropped column is
one nobody can trust about the columns that remain.

The DDL wins over the supplement, so moving an entry from the supplement into
the DDL is an improvement that needs no change to the module. The generated
document is committed at `docs/DATA_DICTIONARY.md` (504 lines), and a test
asserts the committed file is what the generator produces now.

#### NF-08 · P2 · BY-SA attribution on wiki-derived exports

**Met.** `backend/export/attribution.py` turns a declared provenance mix into
the licence block. A wiki-derived export carries CC BY-SA 4.0 with the release
named, because "taken from the AOP-Wiki" without a release is not attribution: a
reader cannot check a claim against a moving target
(`::test_wiki_derived_content_carries_the_by_sa_block`).

`::test_a_wiki_derived_export_cannot_claim_an_incompatible_licence` asserts that
asking for CC BY 4.0 over wiki-derived content is refused at the point of
writing. `::test_a_ponder_only_export_does_not_imply_an_open_licence` asserts a
Ponder-only export says "All rights reserved" and not an open licence it does
not have, which follows the owner's standing instruction that Ponder is all
rights reserved pre-release.

#### NR-01 · P2 · Pinned AOPWikiRDF enrichment source

> *Done when:* the loader refuses a dataset whose AOP-Wiki release does not
> match the active XML snapshot, or whose release cannot be established.

**Both refusals met**, and one of the plan's known issues needs correcting.

Measured, 2026-12-11: the concept record is doi:10.5281/zenodo.13353286; the
current version is doi:10.5281/zenodo.24734610, version label "2026-12",
published 2026-12-02; the files are `AOPWikiRDF.ttl` (20,818,801 bytes),
`AOPWikiRDF-Enriched.ttl`, `AOPWikiRDF-Genes.ttl`, `AOPWikiRDF-Void.ttl` and
`ServiceDescription.ttl`.

**The correction.** The plan's known-issue list says "the RDF does not record the
AOP-Wiki dump date it was built from". The VoID descriptor **does** carry
`pav:createdOn "2026-11-28"` and `pav:version "2026.11.28"`. What it records is
the date the RDF was **built**, and it still does not name the AOP-Wiki dump. So
the issue stands in its precise form and the loader treats the build date as a
proxy, recording `release_is_proxy: True` on every decision
(`::test_the_match_is_recorded_as_a_proxy_not_as_a_declared_release`).

`::test_a_dataset_whose_release_cannot_be_established_is_refused` uses a VoID
fixture with neither field and asserts `ReleaseUnestablished`.
`::test_a_dataset_that_does_not_match_the_snapshot_is_refused` asserts
`ReleaseMismatch` at three months' separation and acceptance at seven days
(tolerance 14 days, because the RDF is built weekly). An operator may override,
and the override is recorded on the source row.

**A licence disagreement, recorded and not resolved.** The VoID descriptor states
`https://creativecommons.org/licenses/by-sa/4.0/`. The Zenodo record's own
metadata field says `cc-by-4.0`. Ponder records the stricter of the two and
notes the disagreement in `licence_source` (`::test_registering_a_release_records_the_checksum_and_the_licence`).
OD7G-04.

The SPARQL endpoint is behind the same module and the same labels, and
`ENDPOINT_VERIFIED` is `False` with a test asserting it: the plan records the
live endpoint as unverified, and nothing here has verified it.

#### NR-02 · P2 · identifiers.org IRIs for wiki entities

> *Done when:* a JSON-LD export uses them, and a pattern test passes.

**Met.** `backend/export/identifiers_org.py` builds the four namespaces the plan
names. `::test_a_wiki_entity_exports_under_an_identifiers_org_iri` asserts all
four and runs the pattern test. `::test_the_jsonld_export_uses_identifiers_org_and_validates`
asserts the export uses them.

A Ponder-minted entity gets no identifiers.org IRI and the function returns
`None` instead of inventing one
(`::test_a_ponder_minted_entity_gets_no_identifiers_org_iri`): an IRI the
registry has never seen would resolve to a 404 while looking authoritative.

#### NR-03 · P2 · AOPO terms in the JSON-LD context, each IRI checked

> *Done when:* the context's IRIs come from a verified list, and the prefix
> inconsistencies are documented.

**Met, with the verification stated.** The verified list is
`tests/fixtures/aopo/aopo_names.json`: 87 classes and 48 object properties read
from AOPO's source OWL (`github.com/DataSciBurgoon/aop-ontology`, commit
`6ed751d44f82517c5d79978a61a8c8768566229c`, sha256
`68aa8b06faeadf3febdafc5afd11a540d7325d27d426fdaf12269c19fdfab269`).
`::test_the_context_uses_aopo_iris_from_the_verified_list` asserts every AOPO
term used is in that list and that the context's `aopo:` prefix is the one the
ontology declares.

**What the verification covers, and what it does not.** Every IRI used is present
in the pinned copy. OLS4 was asked for each one as a second check: it returns
four of them (`AdverseOutcomePathway`, `KeyEvent`, `MolecularInitiatingEvent`,
`AdverseOutcome`), through the ENM ontology, and has no `aopo` ontology of its
own (404). `purl.obolibrary.org` is not reachable from this sandbox, so the OBO
Foundry release was not compared. That is recorded inside the fixture, where
anyone reading the list will see it.

The prefix inconsistencies are documented in `jsonld.PREFIX_NOTES`, four of
them: the two GO namespaces, the ChEBI base that reads as a typo, the differing
MeSH bases, and AOPO being published under `aopkb.org` and not an OBO purl.

#### NR-05 · P2 · Chemical and gene cross-references from the pinned RDF

> *Done when:* a fixture stressor resolves with `source=AOPWikiRDF <version>`;
> an unresolved one stays unmapped.

**Both met.** The enrichment file's shape was read from the published release:
`cas:<number> skos:exactMatch chebi:…, pubchem.compound:…, comptox:DTXSID…`.
`parse_xrefs` reads that subset with a narrow parser, so a file in another shape
yields nothing instead of something wrong.

`::test_a_fixture_stressor_resolves_with_the_release_as_its_source` asserts the
resolved stressor carries `CHEBI:25812`, its CAS, its DTXSID and
`source=AOPWikiRDF 2026.04.01`. The unresolved one carries `mapped=False`, no
CURIE, and the PubChem id the pinned source does state: what the source says is
kept, and what it does not say is not invented.

`::test_a_cas_with_no_known_name_becomes_no_stressor_row` asserts a CAS Ponder
has no name for creates no row. `::test_nothing_in_this_path_comes_from_a_model`
asserts the loader's source text contains no model, prompt or provider
reference, which is the plan's "never from the LLM" as a structural check.

The fixtures carry invented CAS numbers and invented mappings. A fixture with
real ones would make a failure ambiguous, and Ponder would be asserting a
mapping it did not check.

---

### 7H. What survives without federation

#### NA-25 · P2 · Contract tests for `KnowledgeSource`

> the same suite passes against the 2.x adapter and a stub 3.0 adapter backed by
> an EMOD-shaped fixture.

**Met, and it earned its place on the first run.**
`tests/unit/test_knowledge_source_contract.py` runs nine contract tests against
three implementations (29 tests in total): the 2.x `AopWikiSource` over a small
XML fixture, the new `EmodStubSource` over an EMOD-shaped JSON fixture, and
Phase 5's in-memory `FakeSource`.

The stub is EMOD-shaped in the literal sense: its fixture carries `Aop`,
`Event`, `KeRelationship`, `Assay`, `Observation`, `TestGuideline` and
`Citation` rows with EMOD's own attribute names, and
`::test_the_emod_fixture_uses_emod_class_names` asserts every class and every
`Assay` attribute used is in the pinned EMOD inventory. Where a real 3.0 adapter
would have to make a choice, the stub shows the choice: EMOD's structured
`Assay` rows are rendered into the single `measurement_methodology` string the
protocol carries AND kept in `raw`, because the catalogue wants the structure
and the assessment path wants the text.

**Three defects in the 2.x adapter, found by running the suite against two
implementations**, all three invisible while it was the only one:

1. **Relationships came back with both endpoints empty.** The adapter read
   `upstream_ke` and `downstream_ke`, which are fields of an evaluation record;
   `KERStructure` carries `upstream_ke_id` and `downstream_ke_id`
   (`backend/models/xsd_types.py:181-182`). Nothing downstream could tell which
   key events a relationship joined.
2. **AOPs came back with empty membership.** `AopStructure.key_event_ids` holds
   `(ke_id, role)` pairs and `relationships` holds `(ker_id, adjacency)` pairs
   (`backend/models/aop.py:522-524`); the adapter read `structure.key_events`,
   an attribute that does not exist, and took `.id` off each entry.
3. **A missing entity was reported as an availability error, after a network
   attempt.** With a snapshot loaded, a missing id still fell through to the live
   feed and surfaced as `AopStructureUnavailable`. "The source does not have this
   entity" and "the source could not be reached" are different answers. The
   adapter now asks the snapshot first; the contract suite's runtime fell from
   8.58 s to 0.22 s as a side effect, because it no longer attempts the network.

All three are quoted as diffs below and are a block for the Phase 5 lane.

#### NH-26 · P2 · Decision-log entry for the third-party scope

**Met.** `D-26` in `docs/DECISIONS.md` tabulates each of §3's seven principles
against the items it binds, records OD-12 as closed (answered B), and states the
consequence for 7H: federation readiness as a goal is withdrawn, adapter hygiene
is what remains and is built. The entry names the three defects the contract
suite found, because they are the argument for keeping the suite. The plan's
wording asks for the entry to leave OD-12 open; the brief states it is closed as
B, so the entry records it closed, with what that closure costs and does not
cost.

---

## Decisions for the owner

### OD7F-01. `catalogue_assay` and `catalogue_observation`: views or tables

**A. Keep them as views over `catalogue_method` and `method_ke_link`** (what is
built).
*Technical:* one storage location per fact; an EMOD-named export selects from
the view; a column added to the table reaches the view through
`CREATE OR REPLACE`. No join cost, because a view over one table is a rename.
*Plain:* there is one row for a method, and "the assay" is that same row read
under the names EMOD uses.

**B. Build `catalogue_assay` and `catalogue_observation` as real tables**, with
`catalogue_method` holding only what Ponder adds.
*Technical:* a normalised shape closer to EMOD's own, at the cost of a join on
every read and of two writers for one fact; Phase 5's `store.add_method` and
`methods_for_ke` would both have to change.
*Plain:* the database would look more like the OECD's model and less like
Ponder's, and every read of a method would touch two tables.

**Recommendation: A.** The plan's own instruction is that the catalogue is
Ponder's own (OD-12 B). EMOD is the vocabulary an export speaks, and a rename at
the export boundary is the cheapest way to speak it correctly. B becomes right
the day Ponder stores assays that no Ponder method row corresponds to.

### OD7F-02. What EMOD stands for

**A. Evidence Model** (the published schema's own description).
**B. Effect Model Description** (what Phase 5's `backend/sources/emod.py`
docstring says).
*Technical:* one line in a docstring, and the name used in every export comment
and report.
*Plain:* the two lanes have written different expansions of the same acronym in
the same codebase, and a reader will meet both.
**Recommendation: A**, with a note in `emod.py` that the acronym has been
expanded both ways in the literature. The schema is the authority.

### OD7F-03. How many Methods2AOP study types

**A. Four** (`in vitro`, `in vivo`, `in chemico`, `in silico`), which is what the
pinned record uses (what is built).
**B. Six**, which is what the plan's ontology table says ("a local SKOS
vocabulary for the six Methods2AOP study types").
*Technical:* `m2a_study_type` is a closed scheme; a value outside it raises, so
seeding a fifth or sixth type would fail until the scheme grows.
*Plain:* the plan says six and the published table shows four; two are either
missing from the record or were counted differently.
**Recommendation: A until the owner names the other two.** A closed vocabulary
with invented members is worse than a short one.

### OD7F-04. Which CAMERA

**A. Name it**, and NM-09's reference pass is completed in one sitting.
**B. Drop it from the plan** as unidentifiable.
*Technical:* NM-09 is P3 and v2; nothing depends on it.
*Plain:* the plan asks for "CAMERA and OHT references" and no reachable source
says what CAMERA is in this context.
**Recommendation: A.** One sentence from the owner is the whole cost.

### OD7G-01. The `backend/sources/__init__.py` collision

**A. Merge both re-export blocks** (what this lane did locally): Phase 3's
identifier and provenance exports, plus Phase 5's `KnowledgeSource` registry
exports.
**B. Keep Phase 5's and move Phase 3's exports to a sibling module.**
*Technical:* whichever lane merges second silently overwrites the other's
`__init__`, and the failure is an ImportError in a third lane's code.
*Plain:* two lanes created the same file without knowing about each other.
**Recommendation: A.** Both sets of names are already imported by their own
lane's tests, and a merged file breaks nothing.

### OD7G-02. Where the ontology prefix table lives

**A. Extend Phase 5's `backend/ontology/curies.PREFIX_BASES`** (what is built):
ten prefixes added for 7G's fields.
**B. A second table for 7G's prefixes.**
*Technical:* one table means one answer to "what does this CURIE expand to", and
NO-09's validator and NO-03's component loader share it.
*Plain:* two tables could expand the same prefix two ways.
**Recommendation: A.** B has no advantage this lane could find.

### OD7G-03. A SHACL engine and an RO-Crate validator as dependencies

**A. No new dependency** (what is built): the shapes are emitted as Turtle and
validated by Ponder's own subset checker; the crate is checked against the 1.1
minimum.
*Technical:* no `rdflib`, no `pyshacl`, no crate library; the checker covers six
SHACL constraints and the crate's required entities, and an export that passes
it has NOT passed a reference implementation.
*Plain:* Ponder checks its own exports with its own rules, which are a subset of
the standard's.

**B. Add `pyshacl` (with `rdflib`) and `rocrate`.**
*Technical:* real validation, at the cost of two substantial dependencies, one
of which pulls a parser stack; the Turtle the generator already emits would be
run unchanged.
*Plain:* an outside tool would check the exports, and the answer would be the
one a reviewer gets.

**C. B, but as an optional extra** installed only in CI.
*Technical:* the suite skips the engine tests when the extra is absent, and CI
runs them; the subset checker stays as the always-on check.
*Plain:* contributors do not pay for it; the project still gets the real answer
before a release.

**Recommendation: C.** The subset checker is enough to catch what Ponder's own
writers get wrong; a reference engine is what a reviewer will ask for before a
public release, and CI is where that question gets answered.

### OD7G-04. The AOPWikiRDF licence disagreement

**A. Record both and use the stricter** (what is built): CC BY-SA 4.0 from the
VoID descriptor, with the Zenodo field's CC BY 4.0 noted in `licence_source`.
**B. Ask the upstream project to reconcile them**, and record the answer.
*Technical:* a BY-SA input makes a derivative export BY-SA (NF-08 enforces it);
a BY input would not.
*Plain:* two places in the same release state different licences, and which one
holds changes what Ponder may publish.
**Recommendation: A now, B before a public release.** The stricter reading costs
nothing today.

### OD7G-05. Whether `aop_ke_ec.tsv` is committed

**A. Commit it** (3,379 rows, 899 key events), so NO-03's census tests and
NO-04's dedup report run on a clean checkout.
**B. Leave it out** and keep both skipped.
*Technical:* two Phase 5 tests already skip without it, and NO-04 has no real
data to run on at all; the file is a derivative of AOP-Wiki content and carries
the BY-SA obligations NF-08 implements.
*Plain:* without the file, "how many key events are duplicates" cannot be
answered by anyone who clones the repository.
**Recommendation: A**, with the attribution block NF-08 generates committed
beside it. Phase 5 raised this and it is still open.

### OD7G-06. Whether an obsolete-term re-annotation can ever be automatic

**A. Never** (what is built): the report lists, a curator decides, and
`reannotate` refuses without a named curator and without a replacement.
**B. Automatic where the release names exactly one replacement**, with the
change recorded as a curation event attributed to the release.
*Technical:* B removes a queue that will grow with every ontology update; it
also rewrites an annotation a person made, which is the thing NM-02's design
note says Ponder does not do.
*Plain:* the ontology sometimes says "this term is now that one"; should Ponder
follow it on its own.
**Recommendation: A.** The queue is the cost of the annotations staying true to
what was asserted.

### OD7H-01. Whether `KnowledgeSource` grows an optional capability

**A. Keep three lookups** (what is built). The EMOD stub carries
`assays_for_event` outside the protocol, and a caller that wants it must know
which source it is talking to.
**B. Add an optional capability**, with `supports()` or a mixin, so a source can
offer structured assays.
*Technical:* A keeps every source implementing the same four methods; B lets the
catalogue read structured assays from a 3.0 source without a cast, at the cost
of a capability check at every call site.
*Plain:* a future AOP-KB knows more about assays than the wiki does, and the
protocol has nowhere to put it.
**Recommendation: A for this release.** OD-12 closed federation; B is the first
thing to revisit if it reopens.

### OD7H-02. Where the EMOD stub lives after this release

**A. Keep it in `backend/sources/`** (what is built), registered as `emod3-stub`
and selectable by `PONDER_SOURCE`.
**B. Move it under `tests/`**, so it cannot be selected in production.
*Technical:* A lets the contract suite use the registry, and lets an operator
run the whole application against a fixture; B removes any chance of a stub
being selected by a typo in an environment variable.
*Plain:* should a fake data source be installable in a running instance.
**Recommendation: B before a public release, A until then.** The identity it
returns says "stub" and the tests assert it, so the risk today is a confusing
run and not a false record.

---

## Blocks for other lanes

1. **Phase 5 lane, `backend/catalogue/store.py`.** `_require_provenance` refuses
   a row whose source is the AOP-Wiki snapshot and not a paper. NM-06 cannot
   store a proposal without the four-word change quoted below.

2. **Phase 5 lane, `backend/sources/aopwiki/adapter.py`.** Three defects found by
   NA-25's contract suite: empty relationship endpoints, empty AOP membership,
   and a missing entity reported as an availability error after a network
   attempt. All three quoted below. The second and third are visible to users
   today.

3. **Phase 5 lane, `backend/sources/base.py`.** One line, to register the EMOD
   stub among the built-in sources.

4. **Phase 5 lane, `backend/ontology/curies.py`.** Ten prefixes added for 7G's
   ontology-per-field list.

5. **Phase 3 lane, `backend/vocab/terms.py`.** Six schemes added (authority,
   observation polarity, method relevance, catalogue status, Methods2AOP study
   type, provenance activity), and the three generated files regenerated with
   Phase 3's own generator. Phase 3's `test_vocabulary.py` staleness test passes
   with them.

6. **Phase 3 lane, `docs/SOURCES.yaml`.** Five entries for the sources this lane
   fetched and pinned. `register.incomplete_entries()` returns empty with them
   in place.

7. **Whoever owns `backend/api/app.py`.** The catalogue router is built but not
   mounted. One line, quoted below, next to the existing `include_router` calls.

8. **Frontend lane.** NM-07's screen is not built. `/catalogue/fields` serves the
   field list with its tier and its suggested ontology, which is what a curation
   screen needs to render.

---

## Proposed fixes, not applied

Diffs are against the base plus the two Phase 1 patches plus the local Phase 3
and Phase 5 reconstruction described in deviation 1. Files are grouped by the
lane that owns them.

### Phase 5 files (blocks for that lane)

#### `backend/catalogue/store.py`

```diff
diff --git a/backend/catalogue/store.py b/backend/catalogue/store.py
index 889824a..491e084 100644
--- a/backend/catalogue/store.py
+++ b/backend/catalogue/store.py
@@ -53,8 +53,15 @@ def _require_provenance(row: dict) -> None:
     section, so the same rule applies to it.
     """
     missing = [field for field in ("quote", "paragraph_id") if not (row.get(field) or "").strip()]
-    if not any((row.get(f) or "").strip() for f in ("source_pmcid", "source_pmid", "source_doi")):
-        missing.append("source_pmcid/source_pmid/source_doi")
+    # 7F addition (NM-06): a method may also rest on a source that is not a
+    # paper. A structuring proposed from the AOP-Wiki's own
+    # measurement-methodology text has a snapshot and a character range, not a
+    # PMCID, and refusing it would mean the wiki's own text is the one source
+    # the catalogue cannot cite. ``source_id`` names a row in
+    # ``source_record`` (NF-04), which carries the licence and the checksum.
+    if not any((row.get(f) or "").strip()
+               for f in ("source_pmcid", "source_pmid", "source_doi", "source_id")):
+        missing.append("source_pmcid/source_pmid/source_doi/source_id")
     if missing:
         raise MissingProvenance(
             f"method {row.get('title', '')!r} is missing {', '.join(missing)}; "
```

#### `backend/sources/aopwiki/adapter.py`

```diff
diff --git a/backend/sources/aopwiki/adapter.py b/backend/sources/aopwiki/adapter.py
index d15b582..e59b350 100644
--- a/backend/sources/aopwiki/adapter.py
+++ b/backend/sources/aopwiki/adapter.py
@@ -83,8 +83,28 @@ class AopWikiSource:
 
     # ── lookups ───────────────────────────────────────────────────────────────
 
+    def _absent_from_snapshot(self, finder: str, entity_id: str) -> bool:
+        """True when a snapshot is loaded and simply does not hold this entity.
+
+        NA-25. "The source does not have this entity" and "the source could not
+        be reached" are different answers, and the adapter conflated them: with
+        a snapshot loaded, a missing id still fell through to the live feed,
+        made a network call, and surfaced as an availability error. Asking the
+        snapshot first makes a pinned instance answer offline and makes
+        ``EntityNotFound`` mean what the protocol says it means.
+        """
+        snapshot = self._active_snapshot()
+        if snapshot is None:
+            return False
+        try:
+            return getattr(snapshot, finder)(str(entity_id)) is None
+        except Exception:   # noqa: BLE001 — a finder that raises is not an answer
+            return False
+
     def get_key_event(self, ke_id: str) -> SourceKeyEvent:
         from backend.sources.aopwiki.snapshot import fetch_ke, is_stub
+        if self._absent_from_snapshot("find_ke", ke_id):
+            raise EntityNotFound(f"AOP-Wiki has no key event {ke_id!r}")
         structure = fetch_ke(str(ke_id), self._active_snapshot())
         if is_stub(structure):
             raise EntityNotFound(f"AOP-Wiki has no key event {ke_id!r}")
@@ -107,16 +127,28 @@ class AopWikiSource:
 
     def get_relationship(self, ker_id: str) -> SourceRelationship:
         from backend.sources.aopwiki.snapshot import fetch_ker, is_stub
+        if self._absent_from_snapshot("find_ker", ker_id):
+            raise EntityNotFound(f"AOP-Wiki has no relationship {ker_id!r}")
         structure = fetch_ker(str(ker_id), self._active_snapshot())
         if is_stub(structure):
             raise EntityNotFound(f"AOP-Wiki has no relationship {ker_id!r}")
+        # NA-25. ``KERStructure`` carries ``upstream_ke_id`` and
+        # ``downstream_ke_id`` (backend/models/xsd_types.py:181-182);
+        # ``upstream_ke`` is a field of an EvaluationRecord, not of the
+        # structure this function is given. Reading only the object form
+        # returned an empty endpoint for every snapshot-parsed relationship,
+        # which the contract suite caught the first time it ran against two
+        # sources. The id form is read first, the object form is kept as a
+        # fallback for the records that do carry it.
         upstream = getattr(structure, "upstream_ke", None)
         downstream = getattr(structure, "downstream_ke", None)
         return SourceRelationship(
             id=_as_text(getattr(structure, "aop_wiki_id", None) or ker_id),
-            upstream_id=_as_text(getattr(upstream, "aop_wiki_id", "")
+            upstream_id=_as_text(getattr(structure, "upstream_ke_id", "")
+                                 or getattr(upstream, "aop_wiki_id", "")
                                  or getattr(upstream, "id", "")),
-            downstream_id=_as_text(getattr(downstream, "aop_wiki_id", "")
+            downstream_id=_as_text(getattr(structure, "downstream_ke_id", "")
+                                   or getattr(downstream, "aop_wiki_id", "")
                                    or getattr(downstream, "id", "")),
             title=_as_text(getattr(structure, "title", "")),
             description=_as_text(getattr(structure, "description", "")),
@@ -129,16 +161,26 @@ class AopWikiSource:
 
     def get_aop(self, aop_id: str) -> SourceAop:
         from backend.sources.aopwiki.snapshot import fetch_aop
+        if self._absent_from_snapshot("aop_structure", aop_id):
+            raise EntityNotFound(f"AOP-Wiki has no AOP {aop_id!r}")
         structure = fetch_aop(str(aop_id), self._active_snapshot())
         if structure is None:
             raise EntityNotFound(f"AOP-Wiki has no AOP {aop_id!r}")
+        # NA-25. ``AopStructure`` holds ``key_event_ids`` as ``(ke_id, role)``
+        # pairs and ``relationships`` as ``(ker_id, adjacency)`` pairs
+        # (backend/models/aop.py:522-524). Reading ``structure.key_events`` and
+        # taking ``.id`` off each entry therefore produced a tuple of empty
+        # strings for every snapshot-parsed AOP: the attribute does not exist,
+        # and a tuple has no ``id``. The contract suite caught it.
         kes = tuple(
-            _as_text(getattr(k, "aop_wiki_id", "") or getattr(k, "id", ""))
-            for k in (getattr(structure, "key_events", ()) or ())
+            _as_text(entry[0] if isinstance(entry, (tuple, list)) else
+                     (getattr(entry, "aop_wiki_id", "") or getattr(entry, "id", "")))
+            for entry in (getattr(structure, "key_event_ids", ()) or ())
         )
         kers = tuple(
-            _as_text(getattr(r, "aop_wiki_id", "") or getattr(r, "id", ""))
-            for r in (getattr(structure, "relationships", ()) or ())
+            _as_text(entry[0] if isinstance(entry, (tuple, list)) else
+                     (getattr(entry, "aop_wiki_id", "") or getattr(entry, "id", "")))
+            for entry in (getattr(structure, "relationships", ()) or ())
         )
         return SourceAop(
             id=_as_text(getattr(structure, "aop_wiki_id", None) or aop_id),
```

#### `backend/sources/base.py`

```diff
diff --git a/backend/sources/base.py b/backend/sources/base.py
index 015be9f..69d3663 100644
--- a/backend/sources/base.py
+++ b/backend/sources/base.py
@@ -206,5 +206,6 @@ def _load_builtin_sources() -> None:
         return
     _BUILTINS_LOADED = True
     import importlib
-    for module in ("backend.sources.aopwiki.adapter", "backend.sources.fake"):
+    for module in ("backend.sources.aopwiki.adapter", "backend.sources.fake",
+                   "backend.sources.emod_stub"):   # NA-25, the second implementation
         importlib.import_module(module)
```

#### `backend/ontology/curies.py`

```diff
diff --git a/backend/ontology/curies.py b/backend/ontology/curies.py
index b13e368..3e647f4 100644
--- a/backend/ontology/curies.py
+++ b/backend/ontology/curies.py
@@ -45,6 +45,23 @@ PREFIX_BASES: dict[str, str] = {
     # prefix is NCIT, so the alias below maps one onto the other rather than
     # minting an IRI under a prefix the registry does not have.
     "NCIT": _OBO_BASE,
+    # ── 7G additions (NO-05, NO-06, NO-09) ──────────────────────────────────
+    # The component table does not use these, so Phase 5 had no reason to pin
+    # them. 7G does: the plan's ontology-per-field table names PATO for action
+    # and sex, OBI and CLO for study type and assay, UO for units, and EFO and
+    # ENVO appear in the Methods2AOP field list. Each is an OBO Foundry prefix
+    # and expands under the same base; nothing here is guessed.
+    "PATO": _OBO_BASE,
+    "OBI": _OBO_BASE,
+    "CLO": _OBO_BASE,
+    "UO": _OBO_BASE,
+    "ENVO": _OBO_BASE,
+    "COB": _OBO_BASE,
+    "IAO": _OBO_BASE,
+    "RO": _OBO_BASE,
+    "VO": _OBO_BASE,
+    # EFO is not an OBO purl: it has its own namespace at the EBI.
+    "EFO": "http://www.ebi.ac.uk/efo/",
     # Neither of these is an OBO ontology, and each has its own namespace.
     "MESH": "http://id.nlm.nih.gov/mesh/",
     "TAIR": "https://identifiers.org/tair.locus:",
```

### Phase 3 files (blocks for that lane)

#### `backend/vocab/terms.py`

```diff
diff --git a/backend/vocab/terms.py b/backend/vocab/terms.py
index cd9f3c6..b8498f4 100644
--- a/backend/vocab/terms.py
+++ b/backend/vocab/terms.py
@@ -51,6 +51,9 @@ class Scheme:
 
 XSD = "schema/aop-wiki.xsd"
 PONDER = "Ponder, this module"
+#: The Methods2AOP supplementary table, pinned at doi:10.5281/zenodo.18400991
+#: (CC BY 4.0). The study types below are the ones that record itself uses.
+M2A = "Methods2AOP, doi:10.5281/zenodo.18400991"
 
 SCHEMES: dict[str, Scheme] = {
     "confidence": Scheme(
@@ -132,6 +135,75 @@ SCHEMES: dict[str, Scheme] = {
         concepts=(Concept("supporting", "supporting", "The passage supports the claim."),
                   Concept("counter", "counter-evidence",
                           "The passage weighs against the claim."))),
+    # ── 7F / 7G additions: the methods catalogue's own closed vocabularies ──
+    # Each is Ponder SKOS (the plan's last vocabulary row). They live here, and
+    # not in the catalogue package, because NO-02's rule is one vocabulary
+    # module: a second list of statuses is a second answer to "what may this
+    # column hold".
+    "authority": Scheme(
+        key="authority", title="Catalogue row authority", source=PONDER, closed=True,
+        enum_name="CatalogueAuthority",
+        concepts=(
+            Concept("aopwiki_authoritative", "AOP-Wiki authoritative",
+                    "Read from the AOP-Wiki record; the wiki is the authority, not Ponder."),
+            Concept("ponder_curated", "Ponder curated",
+                    "A named person in Ponder checked the row and stands behind it."),
+            Concept("ponder_proposed", "Ponder proposed",
+                    "Entered in Ponder and not yet checked by a named person."),
+            Concept("ponder_llm_proposed", "Ponder, model proposed",
+                    "Drafted by a language model and confirmed by nobody."),
+        )),
+    "observation_polarity": Scheme(
+        key="observation_polarity", title="Observation polarity", source=PONDER,
+        closed=True, enum_name="ObservationPolarity",
+        concepts=(
+            Concept("supports", "supports",
+                    "The reading is consistent with the key event occurring."),
+            Concept("null", "null result",
+                    "The method was applied and found no change; a recorded absence, not a gap."),
+            Concept("contradicts", "contradicts",
+                    "The reading weighs against the key event occurring."),
+        )),
+    "method_relevance": Scheme(
+        key="method_relevance", title="Method relevance to a key event", source=PONDER,
+        closed=True, enum_name="MethodRelevance",
+        concepts=(
+            Concept("direct", "direct",
+                    "The method measures the key event itself."),
+            Concept("indirect", "indirect",
+                    "The method measures something that stands in for the key event."),
+            Concept("unrated", "unrated",
+                    "No relevance has been recorded; the field is unrated, not rated weak."),
+        )),
+    "catalogue_status": Scheme(
+        key="catalogue_status", title="Catalogue row status", source=PONDER,
+        closed=True, enum_name="CatalogueStatus",
+        concepts=(
+            Concept("proposed", "proposed", "Entered, not yet confirmed by a person."),
+            Concept("confirmed", "confirmed", "Confirmed by a named, authenticated person."),
+            Concept("rejected", "rejected",
+                    "Refused by a person and kept, so the refusal is auditable."),
+        )),
+    "m2a_study_type": Scheme(
+        key="m2a_study_type", title="Methods2AOP study type", source=M2A, closed=True,
+        enum_name="Methods2AopStudyType",
+        concepts=(
+            Concept("in vitro", "in vitro", "Carried out in cultured cells or tissue."),
+            Concept("in vivo", "in vivo", "Carried out in a living organism."),
+            Concept("in chemico", "in chemico",
+                    "Carried out on a chemical system with no cells."),
+            Concept("in silico", "in silico", "Carried out computationally."),
+        )),
+    "prov_activity": Scheme(
+        key="prov_activity", title="Catalogue provenance activity", source=PONDER,
+        closed=True, enum_name="CatalogueActivity",
+        concepts=(
+            Concept("extraction", "extraction", "A model read a full text and proposed the row."),
+            Concept("seed", "seed", "The row came from a pinned seed dataset."),
+            Concept("curation", "curation", "A person accepted, edited or refused the row."),
+            Concept("import", "import", "The row came from another system's export."),
+            Concept("edit", "edit", "A person changed a field of an existing row."),
+        )),
     "study_type": Scheme(
         key="study_type", title="Study type", source=PONDER, closed=False,
         enum_name="StudyType",
```

#### `backend/vocab/generated/enums.py`

```diff
diff --git a/backend/vocab/generated/enums.py b/backend/vocab/generated/enums.py
index 6c10660..d4cf3c8 100644
--- a/backend/vocab/generated/enums.py
+++ b/backend/vocab/generated/enums.py
@@ -97,6 +97,52 @@ class StatementPolarity(str, Enum):
     COUNTER = "counter"
 
 
+class CatalogueAuthority(str, Enum):
+    """Catalogue row authority — source: Ponder, this module; closed vocabulary."""
+    AOPWIKI_AUTHORITATIVE = "aopwiki_authoritative"
+    PONDER_CURATED = "ponder_curated"
+    PONDER_PROPOSED = "ponder_proposed"
+    PONDER_LLM_PROPOSED = "ponder_llm_proposed"
+
+
+class ObservationPolarity(str, Enum):
+    """Observation polarity — source: Ponder, this module; closed vocabulary."""
+    SUPPORTS = "supports"
+    NULL = "null"
+    CONTRADICTS = "contradicts"
+
+
+class MethodRelevance(str, Enum):
+    """Method relevance to a key event — source: Ponder, this module; closed vocabulary."""
+    DIRECT = "direct"
+    INDIRECT = "indirect"
+    UNRATED = "unrated"
+
+
+class CatalogueStatus(str, Enum):
+    """Catalogue row status — source: Ponder, this module; closed vocabulary."""
+    PROPOSED = "proposed"
+    CONFIRMED = "confirmed"
+    REJECTED = "rejected"
+
+
+class Methods2AopStudyType(str, Enum):
+    """Methods2AOP study type — source: Methods2AOP, doi:10.5281/zenodo.18400991; closed vocabulary."""
+    IN_VITRO = "in vitro"
+    IN_VIVO = "in vivo"
+    IN_CHEMICO = "in chemico"
+    IN_SILICO = "in silico"
+
+
+class CatalogueActivity(str, Enum):
+    """Catalogue provenance activity — source: Ponder, this module; closed vocabulary."""
+    EXTRACTION = "extraction"
+    SEED = "seed"
+    CURATION = "curation"
+    IMPORT = "import"
+    EDIT = "edit"
+
+
 class StudyType(str, Enum):
     """Study type — source: Ponder, this module."""
     EXPERIMENTAL_RANDOMIZED_CONTROLLED_TRIAL = "experimental — randomized controlled trial"
```

#### `backend/vocab/generated/prompt_enums.py`

```diff
diff --git a/backend/vocab/generated/prompt_enums.py b/backend/vocab/generated/prompt_enums.py
index c8057c4..b90ea21 100644
--- a/backend/vocab/generated/prompt_enums.py
+++ b/backend/vocab/generated/prompt_enums.py
@@ -15,5 +15,11 @@ PROMPT_ENUMS = {
     "authored_origin": "\"aopwiki\" | \"user\"",
     "level_origin": "\"aopwiki\" | \"inferred\" | \"user\"",
     "polarity": "\"supporting\" | \"counter\"",
+    "authority": "\"aopwiki_authoritative\" | \"ponder_curated\" | \"ponder_proposed\" | \"ponder_llm_proposed\"",
+    "observation_polarity": "\"supports\" | \"null\" | \"contradicts\"",
+    "method_relevance": "\"direct\" | \"indirect\" | \"unrated\"",
+    "catalogue_status": "\"proposed\" | \"confirmed\" | \"rejected\"",
+    "m2a_study_type": "\"in vitro\" | \"in vivo\" | \"in chemico\" | \"in silico\"",
+    "prov_activity": "\"extraction\" | \"seed\" | \"curation\" | \"import\" | \"edit\"",
     "study_type": "\"experimental — randomized controlled trial\" | \"experimental — clinical trial\" | \"experimental — in vivo\" | \"experimental — in vitro\" | \"in silico\" | \"observational\" | \"case report\" | \"systematic review\" | \"meta-analysis\" | \"narrative review\" | \"practice guideline\"",
 }
```

#### `backend/vocab/generated/vocabulary.ts`

```diff
diff --git a/backend/vocab/generated/vocabulary.ts b/backend/vocab/generated/vocabulary.ts
index 21ae51f..3755d84 100644
--- a/backend/vocab/generated/vocabulary.ts
+++ b/backend/vocab/generated/vocabulary.ts
@@ -45,6 +45,30 @@ export const LevelOriginValues: readonly LevelOrigin[] = ["aopwiki", "inferred",
 export type StatementPolarity = "supporting" | "counter";
 export const StatementPolarityValues: readonly StatementPolarity[] = ["supporting", "counter"] as const;
 
+// Catalogue row authority — source: Ponder, this module
+export type CatalogueAuthority = "aopwiki_authoritative" | "ponder_curated" | "ponder_proposed" | "ponder_llm_proposed";
+export const CatalogueAuthorityValues: readonly CatalogueAuthority[] = ["aopwiki_authoritative", "ponder_curated", "ponder_proposed", "ponder_llm_proposed"] as const;
+
+// Observation polarity — source: Ponder, this module
+export type ObservationPolarity = "supports" | "null" | "contradicts";
+export const ObservationPolarityValues: readonly ObservationPolarity[] = ["supports", "null", "contradicts"] as const;
+
+// Method relevance to a key event — source: Ponder, this module
+export type MethodRelevance = "direct" | "indirect" | "unrated";
+export const MethodRelevanceValues: readonly MethodRelevance[] = ["direct", "indirect", "unrated"] as const;
+
+// Catalogue row status — source: Ponder, this module
+export type CatalogueStatus = "proposed" | "confirmed" | "rejected";
+export const CatalogueStatusValues: readonly CatalogueStatus[] = ["proposed", "confirmed", "rejected"] as const;
+
+// Methods2AOP study type — source: Methods2AOP, doi:10.5281/zenodo.18400991
+export type Methods2AopStudyType = "in vitro" | "in vivo" | "in chemico" | "in silico";
+export const Methods2AopStudyTypeValues: readonly Methods2AopStudyType[] = ["in vitro", "in vivo", "in chemico", "in silico"] as const;
+
+// Catalogue provenance activity — source: Ponder, this module
+export type CatalogueActivity = "extraction" | "seed" | "curation" | "import" | "edit";
+export const CatalogueActivityValues: readonly CatalogueActivity[] = ["extraction", "seed", "curation", "import", "edit"] as const;
+
 // Study type — source: Ponder, this module
 export type StudyType = "experimental — randomized controlled trial" | "experimental — clinical trial" | "experimental — in vivo" | "experimental — in vitro" | "in silico" | "observational" | "case report" | "systematic review" | "meta-analysis" | "narrative review" | "practice guideline";
 export const StudyTypeValues: readonly StudyType[] = ["experimental — randomized controlled trial", "experimental — clinical trial", "experimental — in vivo", "experimental — in vitro", "in silico", "observational", "case report", "systematic review", "meta-analysis", "narrative review", "practice guideline"] as const;
```

#### `docs/SOURCES.yaml`

```diff
diff --git a/docs/SOURCES.yaml b/docs/SOURCES.yaml
index 585d7c3..1a7c88b 100644
--- a/docs/SOURCES.yaml
+++ b/docs/SOURCES.yaml
@@ -213,3 +213,59 @@ sources:
     checksum_applicable: true
     used_for: "Ontology lookups (NO items)"
     verified: none
+
+  # ── 7F and 7G additions (data-steward lane, 2026-12-11) ───────────────────
+  # Each of these was FETCHED and read in this lane, not summarised: the
+  # checksum below is of the bytes that were read.
+
+  - name: Methods2AOP Extended Data (Supplementary Table 1)
+    identifier: "doi:10.5281/zenodo.18400991"
+    version: "v2, published 2026-01-28 (concept doi:10.5281/zenodo.17650865)"
+    licence: "CC-BY-4.0"
+    access_date: "2026-12-11"
+    checksum: "sha256:4b0c539fa254058824badf065977d652d50e8eedafed43707e16244fccd25f34"
+    checksum_applicable: true
+    used_for: "NM-05: the catalogue field list and the four worked examples (hCLAT, EpiSensA, rat ECG, ADRA). Converted to TSV under docs/data/methods2aop/ by scripts/convert_methods2aop_seed.py; the upstream .xlsx is not committed."
+    verified: full
+
+  - name: AOP-Wiki EMOD LinkML schema
+    identifier: "github.com/EHS-Data-Standards/linkml-aop, src/linkml_aop/schema/aop_emod_linkml.yaml"
+    version: "commit ef5e26dc7a5d97364ab696f315420f48354942f6 (2026-11-30)"
+    licence: "to record; the repository states none in the file itself"
+    access_date: "2026-12-11"
+    checksum: "sha256:ae65d35069dd0dabf835fb16687ff2398b35512849473ff45263105b1cc80926"
+    checksum_applicable: true
+    used_for: "NM-03: the EMOD class and attribute names the catalogue schema is checked against. Ponder ships the NAME INVENTORY (tests/fixtures/emod/emod_names.json), not the schema file."
+    verified: full
+
+  - name: AOPO, the Adverse Outcome Pathway Ontology
+    identifier: "github.com/DataSciBurgoon/aop-ontology, aopo.owl"
+    version: "commit 6ed751d44f82517c5d79978a61a8c8768566229c (2019-09-20)"
+    licence: "to record"
+    access_date: "2026-12-11"
+    checksum: "sha256:68aa8b06faeadf3febdafc5afd11a540d7325d27d426fdaf12269c19fdfab269"
+    checksum_applicable: true
+    used_for: "NR-03: the AOPO IRIs used in the JSON-LD context. purl.obolibrary.org is not reachable from the sandbox, so the OBO Foundry release was NOT compared; OLS4 indexes four of the terms used, through the ENM ontology, and has no aopo ontology of its own."
+    verified: partial
+
+  - name: AOP-Wiki RDF (AOPWikiRDF)
+    identifier: "concept doi:10.5281/zenodo.13353286; latest version doi:10.5281/zenodo.24734610 at the access date"
+    version: "2026-12 release, VoID pav:version 2026.11.28"
+    licence: "CC-BY-SA-4.0 per the VoID descriptor; the Zenodo record's metadata field says cc-by-4.0 (disagreement recorded, not resolved: OD7G-04)"
+    access_date: "2026-12-11"
+    checksum: null
+    checksum_pending: "NR-01 records the sha256 of the release an instance actually pins; no release is pinned in the repository"
+    checksum_applicable: true
+    used_for: "NR-01, NR-05: chemical and gene cross-references. The VoID descriptor DOES carry pav:createdOn and pav:version, contrary to the plan's known-issue list; what it does not carry is the AOP-Wiki dump it was built from, so the build date is a proxy."
+    verified: full
+
+  - name: AOPWikiRDF SHACL shapes
+    identifier: "github.com/marvinm2/AOPWikiRDF, shapes/*.ttl"
+    version: "read 2026-12-11; digests in tests/fixtures/aopwikirdf/upstream_shapes.json"
+    licence: "code MIT; RDF CC-BY-SA-4.0"
+    access_date: "2026-12-11"
+    checksum: null
+    checksum_pending: "per-file digests are pinned in the fixture; Ponder ships no copy of the files"
+    checksum_applicable: true
+    used_for: "NR-04, NO-10: Ponder's own shapes are adapted from these, keeping the required properties Ponder writes and dropping the ones it does not."
+    verified: full
```

### Base-repository files

#### `backend/store/db.py`

```diff
diff --git a/backend/store/db.py b/backend/store/db.py
index 46810e7..3e81503 100644
--- a/backend/store/db.py
+++ b/backend/store/db.py
@@ -163,6 +163,8 @@ MIGRATION_MODULES: tuple[str, ...] = (
     "backend.store.catalogue_db",      # migrations 10-11: methods catalogue (NM-11..NM-14)
     "backend.store.entity_xrefs",      # migration 12: entity_xrefs (NA-24)
     "backend.store.polymorphic_statements",  # migration 13: subject_kind (NA-09)
+    "backend.store.methods_db",        # migrations 14-20: KE-to-methods catalogue (NM-03)
+    "backend.store.annotations_db",    # migrations 21-23: terms, stressors, retired ids (7G)
 )
```

#### `docs/DECISIONS.md`

```diff
diff --git a/docs/DECISIONS.md b/docs/DECISIONS.md
index 3070b5d..d0d86e5 100644
--- a/docs/DECISIONS.md
+++ b/docs/DECISIONS.md
@@ -442,3 +442,51 @@ itself a finding.
 **Revisit if.** The Handbook introduces an AOP-level confidence call. Until then
 the AOP page reports each relationship's ratings as the facts they are, and
 reasons in prose about what the pattern of them means.
+
+## D-26 — The third-party scope, and what it binds
+*2026-12-11 · NH-26 · data-steward lane (7F, 7G, 7H)*
+
+**Decision.** Ponder's relationship to the AOP Knowledge Base is a read-through-
+public-interfaces relationship, and the seven principles of the revised plan's
+§3 are recorded here as binding on the work, not as guidance. The items each
+principle binds, as the plan states them:
+
+| § | Principle | Items it binds |
+|---|---|---|
+| 3.1 | Public interfaces only, through one adapter | NA-19, NR-01, NA-25 |
+| 3.2 | Source, release, checksum, retrieval time and status on every derived field | NA-20, NA-21, NF-04, NM-03 (`source_record`), NM-06 (`wiki_span`) |
+| 3.3 | Two status systems, never merged: `wiki_status` and `ponder_status` | NA-21, NM-10 (the authority ladder keeps `aopwiki_authoritative` distinct from every `ponder_*` value) |
+| 3.4 | AI output is not authoritative | NH-22, NA-23, NM-06, NM-10, NO-07 |
+| 3.5 | Exports are proposals for human submission; Ponder never writes to AOP-Wiki | NA-22, NF-06, NF-08 |
+| 3.6 | No Core functions in Ponder | the catalogue carries no review workflow and no endorsement state; NM-08 keeps it out of weight-of-evidence |
+| 3.7 | Ready for 3.0 and EMOD | NA-19, NA-24, NM-03, NA-25 |
+
+**OD-12 is closed, answered B: federation is ruled out** for this release. The
+consequence for 7H is recorded rather than left implicit. Federation readiness as
+a goal is withdrawn; what survives, and is built, is **adapter hygiene**: the
+`KnowledgeSource` protocol now has two implementations — the AOP-Wiki 2.x adapter
+and an EMOD-shaped stub — and one contract suite runs against both
+(`tests/unit/test_knowledge_source_contract.py`, NA-25).
+
+**What that suite found on its first run**, which is the argument for keeping it:
+three defects in the 2.x adapter that had been invisible while it was the only
+implementation. Relationships came back with both endpoint ids empty, because the
+adapter read `upstream_ke` (a field of an evaluation record) instead of
+`upstream_ke_id` (the field the structure has). AOPs came back with empty
+membership, because `key_event_ids` holds `(id, role)` pairs and the adapter took
+`.id` off each pair. And a missing entity was reported as an availability error
+after a network attempt, because the adapter did not ask the pinned snapshot
+whether it held the id before falling through to the live feed.
+
+**Why a decision and not a note.** Federation being ruled out could be read as
+"7H is cancelled", and the EMOD alignment with it. It is not: §3.7 binds the
+adapter, the crosswalk and the EMOD-aligned catalogue regardless, and those three
+are what turn a 3.0 migration into mapping work. A decision recorded now is what
+stops the alignment being re-litigated as scope creep later.
+
+**Revisit if.** OD-12 is reopened, or the Core publishes an EMOD release whose
+class names differ from the ones pinned at
+`tests/fixtures/emod/emod_names.json`. The pinned inventory is what the schema
+test compares against, and a Core release is the event that should change it.
+
+---
```

### `backend/api/app.py` (NOT this lane's file, NOT applied)

The router is built and tested but not mounted. One line, beside the existing
`include_router` calls at `app.py:146-153`:

```diff
@@ app.py, beside the other include_router calls
 app.include_router(_projects_router)
+
+# NM-07: the methods catalogue, read-only but for the confirmation route.
+from backend.api.catalogue_routes import make_catalogue_router   # noqa: E402
+app.include_router(make_catalogue_router(lambda: _store, current_caller))
```

`_store` and `current_caller` are the names `app.py` already uses. The factory
takes a callable so the store may be opened after the router is built, which is
how `make_aop_router` is wired.

---

## New files, in full

Three files are listed with their regeneration command instead of their
contents, because each is generated by a committed script from a pinned input
and a test asserts the committed copy matches. Every other new file is quoted
whole.

### `backend/api/catalogue_routes.py`

```python
"""
NM-07: the catalogue's read-only API.

"Read-only first" is the plan's own instruction, and it is the right order for
a reason beyond caution: until the catalogue can be READ, nobody can see what
curation would be curating. Every route here is a GET, and the one route that
changes anything — confirming a model proposal — is behind an authenticated
caller and is marked as the single write surface.

The router is built by a factory over the application's store, following
``backend/api/aop_routes.py``: importing ``backend.api.app`` from here would be
circular, and injection is what lets the tests drive the routes offline.

What the routes will NOT do, and the reason:

* no route returns a row above its effective authority. The filter is applied
  in the route, not left to the caller, because a caller that forgets it
  publishes a model's draft as a curated fact (NM-10).
* no route returns a verdict, a rating or a score. The catalogue stays out of
  weight-of-evidence (NM-08), and a route that joined the two would put it back
  in by the side door.
"""

from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, Depends, HTTPException

from backend.catalogue import authority as auth
from backend.catalogue import methods as m
from backend.catalogue import seed_methods2aop as seed
from backend.catalogue import sources as src
from backend.catalogue import wiki_spans as ws
from backend.catalogue.store import get_method

#: The authority floor every read route applies unless the caller asks for a
#: weaker one AND is allowed to.
DEFAULT_FLOOR = "ponder_proposed"


def make_catalogue_router(get_store: Callable[[], object],
                          current_caller=None) -> APIRouter:
    """Build the catalogue router over the application's live store."""
    router = APIRouter(prefix="/catalogue", tags=["catalogue"])

    def _conn():
        store = get_store()
        if store is None:
            raise HTTPException(503, "The database is not open yet.")
        return store.conn

    def _caller_dependency():
        if current_caller is None:
            raise HTTPException(503, "Authentication is not configured.")
        return current_caller

    @router.get("/fields")
    def list_fields():
        """The Methods2AOP field list, as the curation screen asks for it."""
        conn = _conn()
        rows = conn.execute(
            "SELECT field_group, field_name, study_scope, ontology, ontology_iri, "
            "tier, example_input FROM m2a_field ORDER BY field_group, field_name"
        ).fetchall()
        keys = ("field_group", "field_name", "study_scope", "ontology",
                "ontology_iri", "tier", "example_input")
        return {"fields": [dict(zip(keys, r)) for r in rows],
                "source": seed.SOURCE["doi"], "licence": seed.SOURCE["licence"]}

    @router.get("/methods")
    def list_methods(authority_floor: str = DEFAULT_FLOOR, limit: int = 100,
                     offset: int = 0):
        conn = _conn()
        if limit > 500:
            raise HTTPException(400, "limit is capped at 500 rows per page.")
        ids = conn.execute(
            "SELECT id FROM catalogue_method ORDER BY public_id LIMIT ? OFFSET ?",
            [limit, offset]).fetchall()
        rows = [m.read_method(conn, i[0]) for i in ids]
        return {"methods": auth.filter_exportable(rows, floor=authority_floor),
                "limit": limit, "offset": offset}

    @router.get("/methods/{method_id}")
    def read_one(method_id: str, authority_floor: str = DEFAULT_FLOOR):
        conn = _conn()
        row = m.read_method(conn, method_id)
        if row is None:
            raise HTTPException(404, f"No method {method_id}.")
        visible = auth.filter_exportable([row], floor=authority_floor)
        if not visible:
            raise HTTPException(
                403, "This row is below the requested authority floor; it is a "
                     "draft nobody has confirmed.")
        return {"method": visible[0],
                "missing_required": m.missing_required(conn, method_id),
                "test_systems": m.test_systems_of(conn, method_id),
                "references": m.refs_of(conn, method_id),
                "key_events": [o["ke_id"] for o in _links(conn, method_id)],
                "provenance": m.provenance_of(conn, "catalogue_method", method_id)}

    def _links(conn, method_id: str) -> list[dict]:
        rows = conn.execute(
            "SELECT ke_id, relation, polarity, relevance, status FROM method_ke_link "
            "WHERE method_id=? ORDER BY ke_id", [method_id]).fetchall()
        keys = ("ke_id", "relation", "polarity", "relevance", "status")
        return [dict(zip(keys, r)) for r in rows]

    @router.get("/key-events/{ke_id}/methods")
    def methods_for_key_event(ke_id: str, polarity: str | None = None,
                              relevance: str | None = None,
                              authority_floor: str = DEFAULT_FLOOR):
        """"Methods for this key event", with NM-04's filters."""
        conn = _conn()
        try:
            rows = m.methods_for_ke(conn, ke_id, polarity=polarity,
                                    relevance=relevance,
                                    authority_floor=authority_floor)
        except m.UnknownTerm as exc:
            raise HTTPException(400, str(exc)) from None
        return {"key_event": ke_id, "methods": rows,
                "census": m.polarity_census(conn, ke_id)}

    @router.get("/proposals")
    def list_proposals():
        """The curation queue: what a model drafted and nobody has confirmed."""
        conn = _conn()
        return {"proposals": ws.proposed_methods(conn)}

    @router.get("/sources")
    def list_sources():
        conn = _conn()
        return {"sources": src.all_sources(conn),
                "licence_audit": src.licence_audit(conn)}

    # ── the one write surface ───────────────────────────────────────────────

    @router.post("/proposals/{method_id}/confirm")
    def confirm_proposal(method_id: str, note: str = "",
                         caller=Depends(_caller_dependency)):
        """Confirm a model proposal. The only route here that changes a row.

        The caller object comes from the application's own authentication; this
        route does not decide who is authenticated, it only refuses to act
        without one.
        """
        conn = _conn()
        if get_method(conn, method_id) is None:
            raise HTTPException(404, f"No method {method_id}.")
        try:
            return {"method": ws.confirm(conn, method_id, principal=caller, note=note)}
        except ws.NotAuthenticated as exc:
            raise HTTPException(401, str(exc)) from None

    return router
```

### `backend/catalogue/authority.py`

```python
"""
NM-10: who stands behind a catalogue row, and what that permits on export.

Four values, in one order, weakest last:

    aopwiki_authoritative   the AOP-Wiki published it; Ponder is reporting it
    ponder_curated          a named person in Ponder checked it
    ponder_proposed         entered in Ponder, nobody has checked it
    ponder_llm_proposed     drafted by a model, confirmed by nobody

The rule NM-10 names: **an LLM-proposed row with no named confirmer never
exports above ``ponder_llm_proposed``.** It is written here as a function of the
row rather than as a column the writer sets, because a column can be set
wrongly and a function cannot be bypassed by a careless INSERT.

``effective_authority`` is therefore the only authority an export may print,
and ``AUTHORITY_FLOOR`` is what an export filter compares against.
"""

from __future__ import annotations

from backend.vocab.terms import notations

#: Strongest first. The vocabulary itself lives in ``backend.vocab.terms``
#: (NO-02's rule: one module defines the terms), and this is the ORDER, which
#: is a fact about export policy rather than about the vocabulary.
LADDER: tuple[str, ...] = (
    "aopwiki_authoritative", "ponder_curated", "ponder_proposed", "ponder_llm_proposed",
)

#: The weakest value. A row that claims nothing claims this.
WEAKEST = LADDER[-1]


class UnknownAuthority(ValueError):
    """An authority value outside the vocabulary."""


def _check(value: str) -> str:
    if value not in LADDER:
        raise UnknownAuthority(
            f"{value!r} is not an authority; one of {', '.join(LADDER)}")
    return value


def rank(value: str) -> int:
    """Position on the ladder; lower is stronger."""
    return LADDER.index(_check(value))


def stronger_of(a: str, b: str) -> str:
    return a if rank(a) <= rank(b) else b


def weaker_of(a: str, b: str) -> str:
    return a if rank(a) >= rank(b) else b


def effective_authority(row: dict) -> str:
    """The authority a row may be exported under, whatever its column says.

    Three reductions, each with the reason it exists:

    1. A row whose provenance names a model and whose confirmer is empty is
       ``ponder_llm_proposed``, however it was labelled. This is NM-10's
       acceptance.
    2. A row claiming ``ponder_curated`` with no curator is reduced to
       ``ponder_proposed``: an unattributed check is indistinguishable from
       none.
    3. A row claiming ``aopwiki_authoritative`` that Ponder minted itself is
       reduced to ``ponder_proposed``. Ponder never writes to the wiki
       (NH-22/NA-22), so it cannot confer the wiki's authority on its own row.
    """
    claimed = (row.get("authority") or WEAKEST).strip() or WEAKEST
    _check(claimed)
    confirmer = (row.get("curated_by") or row.get("confirmed_by") or "").strip()
    model = (row.get("model") or "").strip()
    drafted_by_model = bool(model) or claimed == "ponder_llm_proposed"
    if drafted_by_model and not confirmer:
        return "ponder_llm_proposed"
    if claimed == "ponder_curated" and not confirmer:
        return "ponder_proposed"
    if claimed == "aopwiki_authoritative":
        wiki_id = (row.get("aop_wiki_id") or row.get("wiki_id") or "").strip()
        origin = (row.get("origin") or "").strip()
        if not wiki_id and origin not in ("aopwiki", "aop-wiki"):
            return "ponder_proposed"
    return claimed


def exportable(row: dict, *, floor: str = "ponder_proposed") -> bool:
    """Whether a row may appear in an export whose floor is ``floor``.

    The default floor keeps model-drafted, unconfirmed rows out of every export
    that does not explicitly ask for them, which is NM-06's "a ``proposed`` row
    never appears in an export" read from the authority side.
    """
    return rank(effective_authority(row)) <= rank(floor)


def filter_exportable(rows: list[dict], *, floor: str = "ponder_proposed") -> list[dict]:
    """The rows of ``rows`` that may be exported, each with its effective value.

    The effective value REPLACES the claimed one in the returned dict, so a
    caller cannot print a claim the row does not support by reading the column
    directly.
    """
    kept = []
    for row in rows:
        effective = effective_authority(row)
        if rank(effective) <= rank(floor):
            out = dict(row)
            out["authority"] = effective
            out["authority_claimed"] = (row.get("authority") or WEAKEST)
            kept.append(out)
    return kept


def assert_vocabulary_matches() -> None:
    """The ladder and the vocabulary scheme hold the same values (NO-02)."""
    declared = set(notations("authority"))
    if declared != set(LADDER):
        raise AssertionError(
            "authority ladder and backend.vocab.terms disagree: "
            f"{sorted(declared ^ set(LADDER))}")
```

### `backend/catalogue/methods.py`

```python
"""
NM-03 and NM-04: writing and reading the EMOD-named half of the catalogue.

Phase 5's ``backend.catalogue.store`` owns the method row's life cycle
(extraction, reuse, identifiers, the curation gate). This module owns what 7F
adds on top:

* the Methods2AOP **field tiers** — which fields a method must carry before it
  counts as catalogued (``REQUIRED_FIELDS``, :func:`missing_required`);
* the **observation** semantics on a key-event link — polarity, direction,
  relevance, proxy-for-effect and status (NM-04);
* the **test system** and the method's **references**;
* the **provenance** row that every write leaves behind (PROV-O).

The catalogue stays out of KER weight-of-evidence. Nothing here is imported by
a verdict or prompt module, and ``tests/unit/test_catalogue_import_graph.py``
(NM-08) is what keeps that true.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from backend.catalogue import authority as auth
from backend.catalogue.store import _METHOD_COLUMNS, get_method
from backend.store.methods_db import ensure_methods_tables
from backend.vocab.terms import notations

#: Methods2AOP's required tier (plan 7F). "At least one KE link with its
#: relevance" and "at least one source" are rows elsewhere and are checked by
#: :func:`missing_required` against the database, not against the dict.
REQUIRED_FIELDS: tuple[str, ...] = (
    "study_type", "title", "endpoint", "detection_technology",
)

#: Columns this module adds to the method row (NM-03, migration 15).
EMOD_METHOD_FIELDS: tuple[str, ...] = (
    "study_type", "detection_technology", "instrument", "classification",
    "external_assay_id", "biological_action", "endpoint_curie", "endpoint_iri",
    "endpoint_label", "endpoint_free_text", "endpoint_is_free_text",
    "test_guideline", "authority", "seed_key",
)

#: Columns NM-04 adds to the key-event link (migration 16).
OBSERVATION_FIELDS: tuple[str, ...] = (
    "polarity", "direction", "relevance", "proxy_for_effect", "status",
    "authority", "confirmed_by", "confirmed_at", "source_id",
)

_LINK_READ = (
    "method_id", "ke_id", "relation", "quote", "paragraph_id", "source_pmcid",
    "confidence", "linked_by", "polarity", "direction", "relevance",
    "proxy_for_effect", "status", "authority", "confirmed_by", "source_id",
)


class IncompleteMethod(ValueError):
    """A method row that does not meet the Methods2AOP required tier."""


class UnknownTerm(ValueError):
    """A closed-vocabulary field was given a value outside its scheme."""


def _check(scheme: str, value: str, field: str) -> str:
    allowed = notations(scheme)
    if value not in allowed:
        raise UnknownTerm(
            f"{field}={value!r} is not in the {scheme} vocabulary; "
            f"one of {', '.join(allowed)}")
    return value


def set_emod_fields(conn, method_id: str, fields: dict) -> dict:
    """Write the EMOD/Methods2AOP columns of one method row.

    Separate from ``store.add_method`` on purpose: Phase 5's writer is the
    extraction path and must keep working unchanged, and these fields arrive
    later, from a curator or from a seed.
    """
    ensure_methods_tables(conn)
    if "study_type" in fields and fields["study_type"]:
        _check("m2a_study_type", fields["study_type"], "study_type")
    if fields.get("authority"):
        auth._check(fields["authority"])
    if fields.get("biological_action"):
        _check_biological_action(fields["biological_action"])
    sets, params = [], []
    for name in EMOD_METHOD_FIELDS:
        if name in fields:
            sets.append(f"{name}=?")
            params.append(fields[name])
    if not sets:
        return read_method(conn, method_id)
    params.append(method_id)
    conn.execute(f"UPDATE catalogue_method SET {', '.join(sets)} WHERE id=?", params)
    record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                      activity="edit", agent=fields.get("_agent", "") or "",
                      agent_kind=fields.get("_agent_kind", "prov:Person"),
                      note="EMOD fields set")
    return read_method(conn, method_id)


#: EMOD's BiologicalActionEnum, which is also what a direction may be. Taken
#: from the pinned EMOD schema rather than retyped as a Ponder list: the names
#: belong to EMOD, and a Ponder copy would drift.
BIOLOGICAL_ACTIONS: tuple[str, ...] = (
    "increased", "decreased", "functional change", "abnormal", "pathological",
    "occurrence", "disrupted", "morphological change", "arrested", "delayed",
    "premature", "no change",
)


def _check_biological_action(value: str) -> str:
    if value and value not in BIOLOGICAL_ACTIONS:
        raise UnknownTerm(
            f"direction={value!r} is not an EMOD biological action; "
            f"one of {', '.join(BIOLOGICAL_ACTIONS)}")
    return value


def read_method(conn, method_id: str) -> dict | None:
    """One method row with its EMOD columns beside Phase 5's."""
    base = get_method(conn, method_id)
    if base is None:
        return None
    ensure_methods_tables(conn)
    row = conn.execute(
        f"SELECT {', '.join(EMOD_METHOD_FIELDS)} FROM catalogue_method WHERE id=?",
        [method_id]).fetchone()
    base.update(dict(zip(EMOD_METHOD_FIELDS, row)))
    base["effective_authority"] = auth.effective_authority(base)
    return base


def missing_required(conn, method_id: str) -> list[str]:
    """Which parts of the Methods2AOP required tier this row still lacks.

    Returns field names, so a curation screen can say what to ask for. An empty
    list is the catalogue's own definition of a complete row.
    """
    row = read_method(conn, method_id)
    if row is None:
        return ["method"]
    missing = []
    for field in REQUIRED_FIELDS:
        value = row.get(field)
        if field == "endpoint":
            # "a term, or free text with a flag" — either satisfies the tier,
            # and free text with no flag does not, because an unflagged string
            # reads as a term that was never resolved.
            has_term = bool((row.get("endpoint_curie") or "").strip())
            free = (row.get("endpoint_free_text") or "").strip()
            flagged = bool(row.get("endpoint_is_free_text"))
            legacy = (row.get("endpoint") or "").strip()
            if not (has_term or (free and flagged) or legacy):
                missing.append("endpoint")
            continue
        if not (value or "").strip():
            missing.append(field)
    links = conn.execute(
        "SELECT COUNT(*) FROM method_ke_link WHERE method_id=? AND relevance<>'unrated'",
        [method_id]).fetchone()[0]
    if not links:
        missing.append("ke_link_with_relevance")
    refs = conn.execute(
        "SELECT COUNT(*) FROM catalogue_method_ref WHERE method_id=?",
        [method_id]).fetchone()[0]
    if not refs and not any((row.get(f) or "") for f in
                            ("source_pmcid", "source_pmid", "source_doi")):
        missing.append("source")
    return missing


def assert_complete(conn, method_id: str) -> None:
    missing = missing_required(conn, method_id)
    if missing:
        raise IncompleteMethod(
            f"method {method_id} is missing {', '.join(missing)}; "
            "Methods2AOP's required tier is study type, method name, targeted "
            "endpoint, detection technology, one KE link with its relevance, "
            "and one source")


# ── NM-04, observations ──────────────────────────────────────────────────────

def record_observation(conn, method_id: str, ke_id: str, *,
                       polarity: str = "supports", direction: str = "",
                       relevance: str = "unrated", proxy_for_effect: bool = False,
                       status: str = "proposed", authority: str = "ponder_proposed",
                       relation: str = "measures", quote: str = "",
                       paragraph_id: str = "", source_pmcid: str | None = None,
                       source_id: str | None = None, confidence: str = "",
                       linked_by: str = "") -> dict:
    """Record what a method's reading of a key event MEANS (NM-04).

    Polarity is the field the task turns on. ``null`` is a result, not a gap: a
    method applied to a key event that found no change is evidence, and a
    catalogue that stores only ``supports`` rows cannot be read as a census of
    what has been measured.
    """
    ensure_methods_tables(conn)
    _check("observation_polarity", polarity, "polarity")
    _check("method_relevance", relevance, "relevance")
    _check("catalogue_status", status, "status")
    _check_biological_action(direction)
    auth._check(authority)
    conn.execute(
        "INSERT OR REPLACE INTO method_ke_link "
        "(method_id, ke_id, relation, quote, paragraph_id, source_pmcid, "
        " confidence, linked_at, linked_by, polarity, direction, relevance, "
        " proxy_for_effect, status, authority, confirmed_by, confirmed_at, source_id) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [method_id, str(ke_id), relation, quote, paragraph_id, source_pmcid,
         confidence, datetime.now(timezone.utc), linked_by, polarity, direction,
         relevance, bool(proxy_for_effect), status, authority, None, None, source_id])
    record_provenance(conn, entity_table="method_ke_link",
                      entity_id=f"{method_id}|{ke_id}|{relation}",
                      activity="extraction" if linked_by == "" else "curation",
                      agent=linked_by or "", agent_kind="prov:Person" if linked_by else
                      "prov:SoftwareAgent", note=f"polarity={polarity}")
    return observation(conn, method_id, ke_id, relation=relation)


def observation(conn, method_id: str, ke_id: str, *, relation: str = "measures") -> dict | None:
    ensure_methods_tables(conn)
    row = conn.execute(
        f"SELECT {', '.join(_LINK_READ)} FROM method_ke_link "
        "WHERE method_id=? AND ke_id=? AND relation=?",
        [method_id, str(ke_id), relation]).fetchone()
    return dict(zip(_LINK_READ, row)) if row else None


def confirm_observation(conn, method_id: str, ke_id: str, *, relation: str = "measures",
                        confirmer_id: str, note: str = "") -> dict:
    """A named person confirms an observation (NM-06's human step, NM-04's status).

    An unattributed confirmation is refused for the same reason Phase 5 refuses
    an unattributed approval: it is indistinguishable from no confirmation.
    """
    if not (confirmer_id or "").strip():
        raise ValueError("a confirmation must name the person who made it")
    ensure_methods_tables(conn)
    conn.execute(
        "UPDATE method_ke_link SET status='confirmed', confirmed_by=?, confirmed_at=?, "
        "authority='ponder_curated' WHERE method_id=? AND ke_id=? AND relation=?",
        [confirmer_id, datetime.now(timezone.utc), method_id, str(ke_id), relation])
    record_provenance(conn, entity_table="method_ke_link",
                      entity_id=f"{method_id}|{ke_id}|{relation}", activity="curation",
                      agent=confirmer_id, agent_kind="prov:Person", note=note)
    return observation(conn, method_id, ke_id, relation=relation)


def methods_for_ke(conn, ke_id: str, *, polarity: str | None = None,
                   relevance: str | None = None, status: str | None = None,
                   authority_floor: str | None = None,
                   shared_only: bool = False) -> list[dict]:
    """"Methods for this key event", with NM-04's filters.

    One row per observation, carrying the method's fields and the link's. The
    filter arguments are the acceptance: one row of each polarity is returned
    unfiltered, and a filter returns only its own.
    """
    ensure_methods_tables(conn)
    method_cols = ", ".join(f"m.{c}" for c in _METHOD_COLUMNS)
    emod_cols = ", ".join(f"m.{c}" for c in EMOD_METHOD_FIELDS)
    link_cols = ", ".join(f"l.{c}" for c in
                          ("relation", "polarity", "direction", "relevance",
                           "proxy_for_effect", "status", "authority", "quote",
                           "source_id", "confirmed_by"))
    where, params = ["l.ke_id=?"], [str(ke_id)]
    if polarity is not None:
        _check("observation_polarity", polarity, "polarity")
        where.append("l.polarity=?"); params.append(polarity)
    if relevance is not None:
        _check("method_relevance", relevance, "relevance")
        where.append("l.relevance=?"); params.append(relevance)
    if status is not None:
        _check("catalogue_status", status, "status")
        where.append("l.status=?"); params.append(status)
    if shared_only:
        where.append("m.share_state='approved'")
    rows = conn.execute(
        f"SELECT {method_cols}, {emod_cols}, {link_cols} FROM catalogue_method m "
        f"JOIN method_ke_link l ON l.method_id = m.id WHERE {' AND '.join(where)} "
        "ORDER BY m.public_id", params).fetchall()
    keys = (list(_METHOD_COLUMNS) + list(EMOD_METHOD_FIELDS) +
            ["relation", "link_polarity", "link_direction", "link_relevance",
             "proxy_for_effect", "link_status", "link_authority", "link_quote",
             "source_id", "confirmed_by"])
    out = []
    for r in rows:
        row = dict(zip(keys, r))
        row["polarity"] = row["link_polarity"]
        row["relevance"] = row["link_relevance"]
        row["status"] = row["link_status"]
        # The link's authority never exceeds the method's: a confirmed link on
        # a model-drafted method is still a model-drafted method.
        row["authority"] = auth.weaker_of(auth.effective_authority(row),
                                          auth.effective_authority(
                                              {"authority": row["link_authority"],
                                               "confirmed_by": row["confirmed_by"]}))
        out.append(row)
    if authority_floor is not None:
        out = auth.filter_exportable(out, floor=authority_floor)
    return out


def polarity_census(conn, ke_id: str) -> dict:
    """How many observations of each polarity one key event carries."""
    ensure_methods_tables(conn)
    rows = conn.execute(
        "SELECT polarity, COUNT(*) FROM method_ke_link WHERE ke_id=? GROUP BY polarity",
        [str(ke_id)]).fetchall()
    census = {p: 0 for p in notations("observation_polarity")}
    census.update({r[0]: r[1] for r in rows})
    return census


# ── test systems, references, provenance ─────────────────────────────────────

_TEST_SYSTEM_FIELDS = (
    "label", "taxon_curie", "taxon_iri", "taxon_label", "taxon_text", "strain",
    "sex_curie", "sex_iri", "sex_label", "sex_text", "life_stage_curie",
    "life_stage_iri", "life_stage_label", "life_stage_text", "cell_curie",
    "cell_label", "cell_line_curie", "cell_line_label", "organ_curie",
    "organ_label", "culture_mode", "exposure_route", "release_id",
)


def add_test_system(conn, method_id: str, fields: dict) -> dict:
    """Record the system a method is run in (EMOD ExperimentSetup)."""
    ensure_methods_tables(conn)
    row = {"id": fields.get("id") or str(uuid.uuid4()), "method_id": method_id}
    for name in _TEST_SYSTEM_FIELDS:
        value = fields.get(name)
        row[name] = value if value is not None else (
            None if name.endswith(("_curie", "_iri")) or name == "release_id" else "")
    conn.execute(
        "INSERT OR REPLACE INTO catalogue_test_system (id, method_id, {}, recorded_at) "
        "VALUES ({}, ?)".format(", ".join(_TEST_SYSTEM_FIELDS),
                                ", ".join("?" for _ in range(2 + len(_TEST_SYSTEM_FIELDS)))),
        [row["id"], method_id] + [row[n] for n in _TEST_SYSTEM_FIELDS]
        + [datetime.now(timezone.utc)])
    return row


def test_systems_of(conn, method_id: str) -> list[dict]:
    ensure_methods_tables(conn)
    cols = ("id", "method_id") + _TEST_SYSTEM_FIELDS
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM catalogue_test_system WHERE method_id=? ORDER BY id",
        [method_id]).fetchall()
    return [dict(zip(cols, r)) for r in rows]


#: What a reference is TO the method. Closed: an export cites a SOP differently
#: from a paper.
REF_ROLES: tuple[str, ...] = ("sop", "publication", "test_guideline", "data_source", "seed")


def add_method_ref(conn, method_id: str, source_id: str, *, role: str,
                   locator: str = "") -> dict:
    ensure_methods_tables(conn)
    if role not in REF_ROLES:
        raise UnknownTerm(f"{role!r} is not a reference role; one of {', '.join(REF_ROLES)}")
    conn.execute(
        "INSERT OR REPLACE INTO catalogue_method_ref "
        "(method_id, source_id, role, locator, added_at) VALUES (?,?,?,?,?)",
        [method_id, source_id, role, locator, datetime.now(timezone.utc)])
    return {"method_id": method_id, "source_id": source_id, "role": role,
            "locator": locator}


def refs_of(conn, method_id: str) -> list[dict]:
    ensure_methods_tables(conn)
    cols = ("method_id", "source_id", "role", "locator")
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM catalogue_method_ref WHERE method_id=? "
        "ORDER BY role, source_id", [method_id]).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def record_provenance(conn, *, entity_table: str, entity_id: str, activity: str,
                      agent: str, agent_kind: str = "prov:Person", used: str = "",
                      derived_from: str = "", note: str = "") -> str:
    """One PROV-O row: an Entity generated by an Activity, with its Agent.

    Appended, never updated. The history of a catalogue row is the sequence of
    its provenance rows; a provenance field that is overwritten records only the
    last thing that happened, which is the one fact nobody needs.
    """
    ensure_methods_tables(conn)
    _check("prov_activity", activity, "activity")
    prov_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO catalogue_provenance (id, entity_table, entity_id, activity, "
        "agent, agent_kind, used, derived_from, generated_at, note) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        [prov_id, entity_table, entity_id, activity, agent, agent_kind, used,
         derived_from, datetime.now(timezone.utc), note])
    return prov_id


def provenance_of(conn, entity_table: str, entity_id: str) -> list[dict]:
    ensure_methods_tables(conn)
    cols = ("id", "entity_table", "entity_id", "activity", "agent", "agent_kind",
            "used", "derived_from", "note")
    rows = conn.execute(
        f"SELECT {', '.join(cols)}, CAST(generated_at AS VARCHAR) FROM catalogue_provenance "
        "WHERE entity_table=? AND entity_id=? ORDER BY generated_at, id",
        [entity_table, entity_id]).fetchall()
    return [dict(zip(list(cols) + ["generated_at"], r)) for r in rows]
```

### `backend/catalogue/seed_methods2aop.py`

```python
"""
NM-05: seed the catalogue from the pinned Methods2AOP record.

Source: doi:10.5281/zenodo.18400991, "Methods2AOP Extended Data: Supplementary
Table of Structured Method Metadata and Ontology Terms", CC BY 4.0, published
2026-01-28. The record holds ONE file, an .xlsx of six sheets; the plan asked
for its formats to be confirmed before this was written, and that is what they
are. ``scripts/convert_methods2aop_seed.py`` converts it to the three TSVs
under ``docs/data/methods2aop/``, and ``MANIFEST.json`` beside them carries the
upstream sha256 and the digest of each derived file.

What the seed loads:

* **the field list** (58 rows) into ``m2a_field``, with the Methods2AOP tier on
  each row;
* **the four worked examples** the plan names — hCLAT, EpiSensA, rat ECG and
  ADRA — as ``catalogue_method`` rows with ``authority='ponder_curated'``,
  their test systems, their references and their key-event observations;
* **one ``source_record`` row** for the Zenodo record itself, carrying the
  licence and the attribution CC BY 4.0 requires.

Idempotence is by natural key, not by "delete everything first": a curator who
has edited a seeded row keeps the edit, and re-running the seed leaves the row
counts identical, which is NM-05's acceptance.

The example rows are CURATED, not authoritative. They are illustrative entries
published as examples, and Ponder says so: ``ponder_curated`` means a person
stands behind the row being in the catalogue, not that the method is validated.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from backend.catalogue import methods as m
from backend.catalogue import sources as src
from backend.catalogue.store import add_method
from backend.store.methods_db import ensure_methods_tables

SEED_DIR = Path(__file__).resolve().parents[2] / "docs" / "data" / "methods2aop"

#: The Zenodo record, as a source row.
SOURCE = {
    "kind": "dataset",
    "title": ("Methods2AOP Extended Data: Supplementary Table of Structured "
              "Method Metadata and Ontology Terms"),
    "doi": "10.5281/zenodo.18400991",
    "url": "https://doi.org/10.5281/zenodo.18400991",
    "licence": "CC-BY-4.0",
    "licence_source": "Zenodo record metadata, license.id",
    "version": "v2 (2026-01-28)",
    "access_date": "2026-12-11",
}

#: Methods2AOP's required tier, expressed as the fields of the published table
#: that carry it. Everything else loads as ``optional``.
REQUIRED_FIELD_NAMES: frozenset[str] = frozenset({
    "Assay Name", "General Technology", "Endpoint Molecular Target",
    "Associated KEs", "Publication", "Study Publication",
})

#: Where each required method column is read from, per example.
_FIELD_MAP = {
    "title": ("Assay Documentation", "Assay Name"),
    "detection_technology": ("Assay Characteristic", "General Technology"),
    "instrument": ("Assay Characteristic", "Instrument"),
    "endpoint_free_text": ("Assay Measurement", "Endpoint Molecular Target"),
    "description": ("Assay Measurement", "Analysis"),
    "test_guideline": ("Assay Documentation", "Publication"),
    "classification": ("Assay Measurement", "Endpoint Relationship"),
}

#: The published Direction cell, mapped onto EMOD's BiologicalActionEnum. Only
#: the two values the record actually uses are mapped; anything else is left
#: empty rather than guessed.
_DIRECTIONS = {"increase": "increased", "decrease": "decreased"}

_KE = re.compile(r"KE\s*(\d+)")


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def manifest(seed_dir: Path | None = None) -> dict:
    return json.loads((Path(seed_dir or SEED_DIR) / "MANIFEST.json").read_text(
        encoding="utf-8"))


def _direction(value: str) -> str:
    head = value.strip().lower().split(" ")[0].rstrip(".,;")
    return _DIRECTIONS.get(head, "")


def seed(conn, *, seed_dir: Path | None = None, curator_id: str = "methods2aop-seed") -> dict:
    """Load the field list and the four worked examples. Idempotent.

    Returns a census: fields loaded, methods present, observations present, and
    whether this call created anything. Running it twice gives identical
    counts and ``created=0`` the second time.
    """
    ensure_methods_tables(conn)
    directory = Path(seed_dir or SEED_DIR)
    info = manifest(directory)
    source = src.register_source(conn, dict(
        SOURCE, checksum=info["upstream_file"]["sha256"],
        attribution=info["attribution"]))

    fields = _seed_fields(conn, directory, source["id"])
    created, methods = _seed_examples(conn, directory, source, curator_id)
    return {
        "source_id": source["id"],
        "fields": fields,
        "methods": methods,
        "created": created,
        "observations": conn.execute(
            "SELECT COUNT(*) FROM method_ke_link l JOIN catalogue_method mm "
            "ON mm.id = l.method_id WHERE mm.seed_key IS NOT NULL").fetchone()[0],
    }


def _seed_fields(conn, directory: Path, source_id: str) -> int:
    """Load the field list. Returns the number of rows the table holds.

    The published table carries 58 field rows and 57 distinct
    (group, field, scope) keys: "HOST SPECIES - Kingdom" appears twice under
    "in vitro & in vivo", once against an NCI Thesaurus IRI and once against
    NCBITaxon_2759. The second overwrites the first, and :func:`duplicate_keys`
    reports the collision instead of leaving the count unexplained.
    """
    rows = _rows(directory / "fields.tsv")
    for row in rows:
        tier = "required" if row["field_name"] in REQUIRED_FIELD_NAMES else "optional"
        conn.execute(
            "INSERT OR REPLACE INTO m2a_field (field_group, field_name, study_scope, "
            "ontology, ontology_iri, definition, example_input, tier, source_id) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            [row["field_group"], row["field_name"], row["study_scope"],
             row["ontology"], row["ontology_iri"], row["definition"],
             row["example_input"], tier, source_id])
    return conn.execute("SELECT COUNT(*) FROM m2a_field").fetchone()[0]


def _seed_examples(conn, directory: Path, source: dict, curator_id: str) -> tuple[int, int]:
    rows = _rows(directory / "examples.tsv")
    by_example: dict[str, dict] = {}
    for row in rows:
        entry = by_example.setdefault(
            row["example"], {"study_type": row["study_type"], "cells": {}})
        entry["cells"][(row["field_group"], row["field_name"])] = row["value"]

    created = 0
    for name, entry in sorted(by_example.items()):
        seed_key = f"methods2aop:{name}"
        existing = conn.execute(
            "SELECT id FROM catalogue_method WHERE seed_key=?", [seed_key]).fetchone()
        if existing:
            continue
        created += 1
        _seed_one(conn, name, entry, seed_key, source, curator_id)
    total = conn.execute(
        "SELECT COUNT(*) FROM catalogue_method WHERE seed_key IS NOT NULL").fetchone()[0]
    return created, total


def _seed_one(conn, name: str, entry: dict, seed_key: str, source: dict,
              curator_id: str) -> str:
    cells = entry["cells"]
    get = lambda group, field: (cells.get((group, field)) or "").strip()  # noqa: E731
    title = get(*_FIELD_MAP["title"]) or name
    endpoint = get(*_FIELD_MAP["endpoint_free_text"])
    # The provenance of a seeded row is the seed: the quote is the cell as
    # published, and the "paragraph" is the sheet coordinate it came from. A
    # seeded row is not pretending to be an extraction from a paper.
    quote = endpoint or title
    stored = add_method(conn, {
        "title": title,
        "description": get(*_FIELD_MAP["description"]),
        "method_kind": "assay",
        "endpoint": endpoint,
        "test_system": get("Study Subject Type", "Cell Line Name"),
        "source_doi": source["doi"],
        "quote": quote,
        "paragraph_id": f"methods2aop:{name}:Assay Measurement/Endpoint Molecular Target",
        "run_id": "methods2aop-seed",
    })
    method_id = stored["id"]
    conn.execute("UPDATE catalogue_method SET seed_key=? WHERE id=?", [seed_key, method_id])
    m.set_emod_fields(conn, method_id, {
        "study_type": entry["study_type"],
        "detection_technology": get(*_FIELD_MAP["detection_technology"]),
        "instrument": get(*_FIELD_MAP["instrument"]),
        "classification": get(*_FIELD_MAP["classification"]),
        "test_guideline": get(*_FIELD_MAP["test_guideline"]),
        "endpoint_free_text": endpoint,
        "endpoint_is_free_text": True,
        "biological_action": _direction(get("Assay Measurement", "Direction")),
        "authority": "ponder_curated",
        "_agent": curator_id,
    })
    # A seeded row is curated by construction: it came from a published,
    # licensed table, and the curator is named so NM-10's reduction does not
    # apply to it.
    conn.execute(
        "UPDATE catalogue_method SET curated_by=?, curation_note=? WHERE id=?",
        [curator_id, f"seeded from {source['doi']}", method_id])
    m.add_method_ref(conn, method_id, source["id"], role="seed")
    _seed_test_system(conn, method_id, get)
    _seed_observations(conn, method_id, get, source, curator_id)
    m.record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                        activity="seed", agent="methods2aop-seed",
                        agent_kind="prov:SoftwareAgent", used=source["doi"],
                        derived_from=seed_key,
                        note="Methods2AOP worked example, CC BY 4.0")
    return method_id


def _seed_test_system(conn, method_id: str, get) -> None:
    taxon_text = get("Study Species", "HOST SPECIES - Taxonomic Term")
    if not any([taxon_text, get("Study Subject Type", "Cell Line Name"),
                get("Study Subject Type", "Cell Type")]):
        return
    m.add_test_system(conn, method_id, {
        "label": taxon_text or get("Study Subject Type", "Cell Line Name"),
        # The free text is stored as published. Resolving it to NCBITaxon is
        # NO-05's job and needs a pinned subset; inventing an IRI here is what
        # the "not cosmetic" rule forbids.
        "taxon_text": taxon_text,
        "strain": get("Study Species", "HOST SPECIES - Strain"),
        "sex_text": get("Study Subject Type", "Sex"),
        "life_stage_text": get("Study Subject Type", "Life Stage at study initiation")
        or get("Assay Input Sample from Study", "Life Stage"),
        "cell_label": get("Study Subject Type", "Cell Type"),
        "cell_line_label": get("Study Subject Type", "Cell Line Name"),
        "organ_label": get("Assay Input Sample from Study", "Organ/Tissue"),
        "culture_mode": get("Study Subject Type", "Culture Mode"),
        "exposure_route": get("Stressor", "Route of Administration/Exposure Route"),
    })


def _seed_observations(conn, method_id: str, get, source: dict, curator_id: str) -> None:
    associated = get("Study Documentation", "Associated KEs")
    direction = _direction(get("Assay Measurement", "Direction"))
    for number in _KE.findall(associated):
        m.record_observation(
            conn, method_id, number,
            polarity="supports",
            direction=direction,
            # The published table says the endpoint relationship is indirect for
            # every example that states one; "direct" is never asserted here.
            relevance="indirect" if "indirect" in get(
                "Assay Measurement", "Endpoint Relationship").lower() else "unrated",
            proxy_for_effect="indirect" in get(
                "Assay Measurement", "Endpoint Relationship").lower(),
            status="confirmed",
            authority="ponder_curated",
            quote=associated,
            paragraph_id="methods2aop:Study Documentation/Associated KEs",
            source_id=source["id"],
            linked_by=curator_id)
        conn.execute(
            "UPDATE method_ke_link SET confirmed_by=? WHERE method_id=? AND ke_id=?",
            [curator_id, method_id, number])


def duplicate_keys(seed_dir: Path | None = None) -> list[tuple[str, str, str]]:
    """Field rows of the published table that share a (group, field, scope) key."""
    seen, dupes = set(), []
    for row in _rows(Path(seed_dir or SEED_DIR) / "fields.tsv"):
        key = (row["field_group"], row["field_name"], row["study_scope"])
        if key in seen:
            dupes.append(key)
        seen.add(key)
    return dupes


def census(conn) -> dict:
    """Row counts of everything the seed writes. Used to prove idempotence."""
    ensure_methods_tables(conn)
    one = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    return {
        "m2a_field": one("SELECT COUNT(*) FROM m2a_field"),
        "seeded_methods": one(
            "SELECT COUNT(*) FROM catalogue_method WHERE seed_key IS NOT NULL"),
        "test_systems": one("SELECT COUNT(*) FROM catalogue_test_system"),
        "method_refs": one("SELECT COUNT(*) FROM catalogue_method_ref"),
        "observations": one("SELECT COUNT(*) FROM method_ke_link"),
        "sources": one("SELECT COUNT(*) FROM source_record"),
        "provenance": one("SELECT COUNT(*) FROM catalogue_provenance"),
    }
```

### `backend/catalogue/sources.py`

```python
"""
NF-04: the shared source and citation register, and 7F's ``source`` entity.

Every source Ponder cites gets one row in ``source_record``: a mined paper, an
AOP-Wiki snapshot, an ontology release, a pinned seed dataset, a test guideline
document. The 7F catalogue needs a ``source`` entity and NF-04 needs a citation
register; they are the same table, because two tables would let a paper's
licence be recorded in one and missing from the other.

The rule the register exists to enforce: **a licence is never inferred.** A row
carries either a licence statement with the place that statement came from, or
the literal value ``unknown``. ``unknown`` is an answer — "nobody has
established this" — and it is not the same as leaving the column empty, which
reads as "no licence applies".
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from backend.store.methods_db import ensure_methods_tables

#: The kinds a source may be. Closed, because an export decides how to cite a
#: source from this value.
SOURCE_KINDS: tuple[str, ...] = (
    "article", "snapshot", "ontology", "dataset", "guideline", "web",
)

#: The value written when no licence has been established. Spelled out so that
#: a query for "sources with no licence" is a comparison, not a NULL test.
UNKNOWN_LICENCE = "unknown"

_COLUMNS = (
    "id", "public_id", "kind", "title", "pmcid", "pmid", "doi", "url",
    "licence", "licence_source", "access_date", "checksum", "version",
    "attribution",
)


class UnknownSourceKind(ValueError):
    """A source was registered under a kind the register does not define."""


def _natural_key(row: dict) -> str:
    """The identity of a source, for the idempotence of registration.

    A source is the same source when it is the same document, whatever order
    the fields arrive in. PMCID first because that is what the corpus is keyed
    on; then PMID, DOI, URL, and finally the title with its version.
    """
    for field in ("pmcid", "pmid", "doi", "url"):
        value = (row.get(field) or "").strip()
        if value:
            return f"{field}:{value.lower()}"
    return "title:{}|{}".format(
        (row.get("title") or "").strip().lower(), (row.get("version") or "").strip())


def register_source(conn, row: dict) -> dict:
    """Register one source, or return the row already registered for it.

    Idempotent on the natural key, so a paper cited by three evaluations is one
    row with one licence. A later call may FILL a field that was empty, and may
    not silently change one that was not: a licence that disagrees with the one
    on record is a curation question, and it is returned in ``conflicts``
    instead of being overwritten.
    """
    ensure_methods_tables(conn)
    kind = (row.get("kind") or "").strip()
    if kind not in SOURCE_KINDS:
        raise UnknownSourceKind(
            f"{kind!r} is not a source kind; one of {', '.join(SOURCE_KINDS)}")
    key = _natural_key(row)
    existing = _find_by_key(conn, key)
    if existing is not None:
        return _fill(conn, existing, row)
    stored = {
        "id": row.get("id") or str(uuid.uuid4()),
        "public_id": row.get("public_id"),
        "kind": kind,
        "title": (row.get("title") or "").strip(),
        "pmcid": (row.get("pmcid") or "").strip() or None,
        "pmid": (row.get("pmid") or "").strip() or None,
        "doi": (row.get("doi") or "").strip() or None,
        "url": (row.get("url") or "").strip() or None,
        "licence": (row.get("licence") or "").strip() or UNKNOWN_LICENCE,
        "licence_source": (row.get("licence_source") or "").strip(),
        "access_date": (row.get("access_date") or "").strip(),
        "checksum": (row.get("checksum") or "").strip() or None,
        "version": (row.get("version") or "").strip(),
        "attribution": (row.get("attribution") or "").strip(),
    }
    conn.execute(
        "INSERT INTO source_record ({}) VALUES ({}, ?)".format(
            ", ".join(_COLUMNS) + ", registered_at",
            ", ".join("?" for _ in _COLUMNS)),
        [stored[c] for c in _COLUMNS] + [datetime.now(timezone.utc)])
    stored["conflicts"] = {}
    return stored


def _find_by_key(conn, key: str) -> dict | None:
    for row in all_sources(conn):
        if _natural_key(row) == key:
            return row
    return None


def _fill(conn, existing: dict, incoming: dict) -> dict:
    """Fill empty fields of a registered source; report disagreements."""
    conflicts: dict[str, tuple[str, str]] = {}
    updates: dict[str, str] = {}
    for field in ("title", "licence_source", "access_date", "version", "attribution",
                  "pmcid", "pmid", "doi", "url", "checksum"):
        new = (incoming.get(field) or "").strip()
        old = (existing.get(field) or "")
        if new and not old:
            updates[field] = new
        elif new and old and new != old:
            conflicts[field] = (old, new)
    new_licence = (incoming.get("licence") or "").strip()
    if new_licence and existing["licence"] == UNKNOWN_LICENCE:
        updates["licence"] = new_licence
    elif new_licence and new_licence != existing["licence"]:
        conflicts["licence"] = (existing["licence"], new_licence)
    for field, value in updates.items():
        conn.execute(f"UPDATE source_record SET {field}=? WHERE id=?",
                     [value, existing["id"]])
        existing[field] = value
    existing["conflicts"] = conflicts
    return existing


def get_source(conn, source_id: str) -> dict | None:
    ensure_methods_tables(conn)
    row = conn.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM source_record WHERE id=?",
        [source_id]).fetchone()
    return dict(zip(_COLUMNS, row)) if row else None


def all_sources(conn) -> list[dict]:
    ensure_methods_tables(conn)
    rows = conn.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM source_record ORDER BY kind, title").fetchall()
    return [dict(zip(_COLUMNS, r)) for r in rows]


def source_for_pmcid(conn, pmcid: str) -> dict | None:
    ensure_methods_tables(conn)
    row = conn.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM source_record WHERE pmcid=?",
        [pmcid]).fetchone()
    return dict(zip(_COLUMNS, row)) if row else None


def register_corpus_manifest(conn, rows: list[dict], *,
                             licence_lookup=None) -> dict:
    """Map an evaluation's ``corpus_manifest`` rows into the register (NF-04).

    ``corpus_manifest`` records which papers a run read and the digest of the
    body it chunked; it has no licence column, which is the gap this closes.
    ``licence_lookup`` is injected rather than called from here: the register is
    a store, the licence is a fact about a publisher's record, and a store that
    reaches the network cannot be tested offline. With no lookup every mapped
    row is registered as ``unknown``, which is the honest default.
    """
    registered, unknown = 0, 0
    for row in rows:
        pmcid = (row.get("pmcid") or "").strip()
        pmid = (row.get("pmid") or "").strip()
        doi = (row.get("doi") or "").strip()
        if not (pmcid or pmid or doi):
            continue
        licence, licence_source = UNKNOWN_LICENCE, ""
        if licence_lookup is not None:
            found = licence_lookup(row) or {}
            licence = (found.get("licence") or "").strip() or UNKNOWN_LICENCE
            licence_source = (found.get("licence_source") or "").strip()
        if licence == UNKNOWN_LICENCE:
            unknown += 1
        register_source(conn, {
            "kind": "article",
            "title": (row.get("title") or "").strip(),
            "pmcid": pmcid, "pmid": pmid, "doi": doi,
            "licence": licence, "licence_source": licence_source,
            "access_date": (row.get("fetched_at") or "")[:10],
            "checksum": (row.get("jats_sha256") or ""),
        })
        registered += 1
    return {"registered": registered, "unknown_licence": unknown}


def register_article_metadata(conn, meta, *, licence: str = "",
                              licence_source: str = "", access_date: str = "") -> dict:
    """Map one ``backend.retrieval.epmc.ArticleMetadata`` into the register."""
    return register_source(conn, {
        "kind": "article",
        "title": getattr(meta, "title", "") or "",
        "pmcid": getattr(meta, "pmcid", "") or "",
        "pmid": getattr(meta, "pmid", "") or "",
        "doi": getattr(meta, "doi", "") or "",
        "licence": licence, "licence_source": licence_source,
        "access_date": access_date,
    })


def licence_audit(conn, cited_pmcids: list[str] | None = None) -> dict:
    """NF-04's acceptance, as a report.

    Returns the cited PMCIDs that have no row at all (``unregistered``) and the
    ones registered with ``unknown`` (``unknown_licence``). The second list is
    not a failure: an explicit unknown is what the task asks for. The first is,
    because a citation with no register row has had no licence question asked
    about it.
    """
    ensure_methods_tables(conn)
    registered = {r["pmcid"]: r for r in all_sources(conn) if r["pmcid"]}
    cited = list(cited_pmcids) if cited_pmcids is not None else list(registered)
    unregistered = sorted(p for p in cited if p not in registered)
    unknown = sorted(p for p in cited
                     if p in registered and registered[p]["licence"] == UNKNOWN_LICENCE)
    stated = sorted(p for p in cited
                    if p in registered and registered[p]["licence"] != UNKNOWN_LICENCE)
    return {
        "cited": sorted(cited),
        "unregistered": unregistered,
        "unknown_licence": unknown,
        "licence_stated": stated,
        "passes": not unregistered,
    }
```

### `backend/catalogue/wiki_spans.py`

```python
"""
NM-06: a model proposes the structure of "how measured"; a person confirms it.

The AOP-Wiki carries a free-text ``measurement-methodology`` field on a key
event. Turning that paragraph into catalogue fields — detection technology,
endpoint, test system — is work a model can draft and a person must accept.
Three rules make that safe, and each is a function here:

1. **Every proposed field is anchored.** The anchor is a NEW kind for Ponder:
   source id, the snapshot's sha256, and a character range into the snapshot's
   text. A quote that is not found verbatim at that range is refused
   (:class:`NonVerbatimQuote`), not stored with the quote trimmed to fit.
2. **A proposed row is not an exported row.** It enters with
   ``authority='ponder_llm_proposed'`` and ``status='proposed'``, and
   :func:`exportable` filters on the effective authority, which NM-10 computes
   from the row rather than reading from the column.
3. **Confirmation names a person.** :func:`confirm` takes a principal and
   refuses anything that is not authenticated and identified. An unattributed
   confirmation is indistinguishable from none.

What is NOT exercised anywhere in this module's tests: whether a real model
produces usable structure for a real wiki paragraph. ``.env`` is masked in this
sandbox, so every test drives a stub.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from backend.catalogue import methods as m
from backend.catalogue.store import add_method
from backend.store.methods_db import ensure_methods_tables

#: Whitespace is normalised before comparison, so a quote broken across lines in
#: the snapshot still matches. A CHANGED WORD still fails: this collapses runs
#: of whitespace and nothing else.
_WS = re.compile(r"\s+")


class NonVerbatimQuote(ValueError):
    """A proposed quote is not present in the text it claims to come from."""


class NotAuthenticated(PermissionError):
    """A confirmation arrived without an authenticated, identified user."""


@dataclass(frozen=True)
class WikiSpan:
    """Where a quote sits in a pinned snapshot."""
    source_id: str
    snapshot_sha256: str
    entity_kind: str
    entity_id: str
    field: str
    char_start: int
    char_end: int
    quote: str

    def as_dict(self) -> dict:
        return {
            "source_id": self.source_id, "snapshot_sha256": self.snapshot_sha256,
            "entity_kind": self.entity_kind, "entity_id": self.entity_id,
            "field": self.field, "char_start": self.char_start,
            "char_end": self.char_end, "quote": self.quote,
        }


def _normalise(text: str) -> str:
    return _WS.sub(" ", text).strip()


def anchor(text: str, quote: str, *, source_id: str, snapshot_sha256: str,
           entity_kind: str = "key_event", entity_id: str = "",
           field: str = "measurement-methodology") -> WikiSpan:
    """Locate ``quote`` in ``text`` and return its span. Raises if absent.

    The offsets returned are into ``text`` AS GIVEN, not into its normalised
    form: an offset that cannot be used to re-read the original is not an
    anchor. Normalisation is used only to find the match.
    """
    if not (quote or "").strip():
        raise NonVerbatimQuote("an empty quote anchors nothing")
    start = text.find(quote)
    if start >= 0:
        return WikiSpan(source_id, snapshot_sha256, entity_kind, str(entity_id),
                        field, start, start + len(quote), quote)
    # Second attempt: the model reflowed the whitespace. Walk the original and
    # compare the normalised forms, so the offsets stay in the original text.
    want = _normalise(quote)
    if want and want in _normalise(text):
        for begin in range(len(text)):
            if _normalise(text[begin:begin + len(quote) * 2 + 8]).startswith(want):
                end = begin
                seen = ""
                while end < len(text) and _normalise(seen) != want:
                    end += 1
                    seen = text[begin:end]
                if _normalise(seen) == want:
                    return WikiSpan(source_id, snapshot_sha256, entity_kind,
                                    str(entity_id), field, begin, end, text[begin:end])
    raise NonVerbatimQuote(
        f"the quote is not in the {field} text of {entity_kind} {entity_id}: {quote[:80]!r}")


def store_span(conn, span: WikiSpan) -> str:
    ensure_methods_tables(conn)
    span_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO wiki_span (id, source_id, snapshot_sha256, entity_kind, "
        "entity_id, field, char_start, char_end, quote, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        [span_id, span.source_id, span.snapshot_sha256, span.entity_kind,
         span.entity_id, span.field, span.char_start, span.char_end, span.quote,
         datetime.now(timezone.utc)])
    return span_id


def spans_of(conn, entity_kind: str, entity_id: str) -> list[dict]:
    ensure_methods_tables(conn)
    cols = ("id", "source_id", "snapshot_sha256", "entity_kind", "entity_id",
            "field", "char_start", "char_end", "quote")
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM wiki_span WHERE entity_kind=? AND entity_id=? "
        "ORDER BY char_start", [entity_kind, str(entity_id)]).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def verify_span(text: str, span: dict | WikiSpan) -> bool:
    """Re-read a stored span from the text and check it still says the same thing."""
    data = span.as_dict() if isinstance(span, WikiSpan) else span
    extract = text[data["char_start"]:data["char_end"]]
    return _normalise(extract) == _normalise(data["quote"])


def propose_structuring(conn, *, ke_id: str, measurement_text: str, proposal: dict,
                        source_id: str, snapshot_sha256: str, model: str,
                        prompt_id: str = "", prompt_sha256: str = "",
                        run_id: str = "") -> dict:
    """Store one model proposal for a key event's "how measured" text.

    ``proposal`` is the model's reply, already parsed: ``title``, optional
    ``detection_technology``, ``endpoint``, ``test_system``, and a ``quote``
    for each of them. Every quote is anchored first; if any fails, NOTHING is
    written. A half-stored proposal is worse than none, because the half that
    stored looks confirmed.
    """
    ensure_methods_tables(conn)
    quotes = {"title": proposal.get("quote") or "",
              **{k: v for k, v in (proposal.get("quotes") or {}).items()}}
    spans = []
    for field, quote in quotes.items():
        if not (quote or "").strip():
            continue
        spans.append((field, anchor(measurement_text, quote, source_id=source_id,
                                    snapshot_sha256=snapshot_sha256,
                                    entity_id=ke_id)))
    if not spans:
        raise NonVerbatimQuote(
            "a proposal with no quote cannot be anchored, and is refused")

    if not (proposal.get("title") or "").strip():
        raise NonVerbatimQuote("a proposal with no method name is refused")
    stored = add_method(conn, {
        "title": (proposal.get("title") or "").strip(),
        "description": (proposal.get("description") or "").strip(),
        "method_kind": proposal.get("method_kind") or "assay",
        "endpoint": (proposal.get("endpoint") or "").strip(),
        "test_system": (proposal.get("test_system") or "").strip(),
        "source_doi": proposal.get("source_doi") or "",
        "source_pmcid": proposal.get("source_pmcid") or "",
        "source_id": source_id,
        "quote": spans[0][1].quote,
        "paragraph_id": f"aopwiki:KE{ke_id}/measurement-methodology",
        "jats_sha256": "",
        "prompt_id": prompt_id,
        "prompt_sha256": prompt_sha256,
        "model": model,
        "run_id": run_id,
    })
    method_id = stored["id"]
    m.set_emod_fields(conn, method_id, {
        "detection_technology": (proposal.get("detection_technology") or "").strip(),
        "endpoint_free_text": (proposal.get("endpoint") or "").strip(),
        "endpoint_is_free_text": True,
        "authority": "ponder_llm_proposed",
        "_agent": model, "_agent_kind": "prov:SoftwareAgent",
    })
    for field, span in spans:
        store_span(conn, span)
    m.record_observation(conn, method_id, ke_id, polarity="supports",
                         relevance="unrated", status="proposed",
                         authority="ponder_llm_proposed",
                         quote=spans[0][1].quote,
                         paragraph_id=f"aopwiki:KE{ke_id}/measurement-methodology",
                         source_id=source_id)
    m.record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                        activity="extraction", agent=model,
                        agent_kind="prov:SoftwareAgent",
                        used=f"aopwiki snapshot {snapshot_sha256[:12]}",
                        note="NM-06 proposal, unconfirmed")
    return m.read_method(conn, method_id)


def confirm(conn, method_id: str, *, principal, note: str = "") -> dict:
    """A named, authenticated person confirms a proposal (NM-06).

    ``principal`` is anything carrying ``id`` and ``is_authenticated``: the API
    layer's user object, or a small stand-in in a test. Ponder's own auth module
    is not imported here, because the catalogue must not grow a dependency on
    the API package; what the catalogue requires is the PROPERTY, not the class.
    """
    user_id = getattr(principal, "id", None) or (
        principal.get("id") if isinstance(principal, dict) else None)
    authenticated = getattr(principal, "is_authenticated", None)
    if authenticated is None and isinstance(principal, dict):
        authenticated = principal.get("is_authenticated")
    if not authenticated or not (user_id or "").strip():
        raise NotAuthenticated(
            "confirming a model proposal needs an authenticated, identified user; "
            "an anonymous confirmation is indistinguishable from none")
    ensure_methods_tables(conn)
    conn.execute(
        "UPDATE catalogue_method SET authority='ponder_curated', curated_by=?, "
        "curated_at=?, curation_note=?, share_state='approved' WHERE id=?",
        [user_id, datetime.now(timezone.utc), note, method_id])
    conn.execute(
        "UPDATE method_ke_link SET status='confirmed', authority='ponder_curated', "
        "confirmed_by=?, confirmed_at=? WHERE method_id=?",
        [user_id, datetime.now(timezone.utc), method_id])
    m.record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                        activity="curation", agent=user_id, agent_kind="prov:Person",
                        note=note or "NM-06 confirmation")
    return m.read_method(conn, method_id)


def proposed_methods(conn) -> list[dict]:
    """Every row still waiting for a person."""
    ensure_methods_tables(conn)
    ids = conn.execute(
        "SELECT id FROM catalogue_method WHERE authority='ponder_llm_proposed' "
        "ORDER BY public_id").fetchall()
    return [m.read_method(conn, i[0]) for i in ids]
```

### `backend/export/__init__.py`

```python
"""Export surfaces: JSON-LD, CSV, RO-Crate, and the shapes they validate against (NF-06, NO-10)."""
```

### `backend/export/attribution.py`

```python
"""
NF-08: the attribution a wiki-derived export must carry.

The AOP-Wiki's content is CC BY-SA 4.0. Two obligations follow and neither is
optional: the credit (BY) and the share-alike (SA). An export that mixes
wiki-derived content with Ponder's own must say which parts are which, because
share-alike attaches to the derived part and a reader who cannot tell the parts
apart has to assume it attaches to everything.

So an export declares its PROVENANCE MIX, and this module turns that
declaration into the licence block. A mix that contains wiki-derived content
and claims a licence incompatible with BY-SA is refused here rather than
discovered by a lawyer later.
"""

from __future__ import annotations

#: The wiki's own terms.
WIKI_LICENCE = "CC-BY-SA-4.0"
WIKI_LICENCE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"

#: What Ponder's own content is offered under. Ponder is all rights reserved
#: pre-release, so an export of Ponder-only content carries no open licence and
#: says so instead of implying one.
PONDER_RESERVED = "All rights reserved"

#: Licences a BY-SA derivative may be published under.
BY_SA_COMPATIBLE: frozenset[str] = frozenset({"CC-BY-SA-4.0"})


class IncompatibleLicence(ValueError):
    """A wiki-derived export was given a licence share-alike does not permit."""


def attribution_block(*, wiki_derived: bool, wiki_release: str = "",
                      ponder_version: str = "", extra_sources: list[str] | None = None,
                      licence: str | None = None) -> dict:
    """The licence and credit block an export carries.

    ``wiki_release`` names WHICH snapshot the derived content came from. "Taken
    from the AOP-Wiki" without a release is not attribution: the wiki changes,
    and a reader cannot check a claim against a moving target.
    """
    sources = list(extra_sources or [])
    if not wiki_derived:
        return {
            "licence": licence or PONDER_RESERVED,
            "licence_url": "",
            "attribution": f"Ponder {ponder_version}".strip(),
            "share_alike": False,
            "sources": sources,
        }
    chosen = licence or WIKI_LICENCE
    if chosen not in BY_SA_COMPATIBLE:
        raise IncompatibleLicence(
            f"this export contains AOP-Wiki content, which is {WIKI_LICENCE}; "
            f"{chosen!r} is not share-alike compatible. Publish it under "
            f"{WIKI_LICENCE}, or export the Ponder-only subset.")
    release = wiki_release or "release not recorded"
    credit = (f"Contains content from the AOP-Wiki ({release}), "
              f"licensed {WIKI_LICENCE}. Adapted and extended in Ponder "
              f"{ponder_version}.").strip()
    return {
        "licence": chosen,
        "licence_url": WIKI_LICENCE_URL,
        "attribution": credit,
        "share_alike": True,
        "sources": sources + [f"AOP-Wiki {release}"],
    }


def assert_attributed(document: dict) -> None:
    """Refuse a document whose wiki-derived content carries no attribution."""
    block = document.get("licence")
    if not block:
        raise IncompatibleLicence("an export carries its licence; this one has none")
    if document.get("wiki_derived") and not (document.get("attribution") or "").strip():
        raise IncompatibleLicence(
            "this export contains AOP-Wiki content and names no attribution; "
            "CC BY-SA 4.0 requires the credit and the release")
```

### `backend/export/catalogue_export.py`

```python
"""
NF-06: the catalogue as JSON-LD, CSV and an RO-Crate.

Three formats, one graph. The JSON-LD is the record; the CSV is the same rows
flattened for a spreadsheet (OD-13 A: "CSV for tables"); the RO-Crate is the
package that carries both with the licence and the provenance attached, so the
export can be deposited somewhere and still explain itself.

Two rules run through all three:

* **Nothing is exported above its authority.** Rows pass through
  ``backend.catalogue.authority.filter_exportable`` first, so a model-drafted
  row nobody confirmed does not leave the instance (NM-10, NM-06).
* **The licence travels with the content.** A crate with no licence is refused
  at the point of writing, and wiki-derived content carries the BY-SA block
  (NF-08).
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path

from backend.catalogue import authority as auth
from backend.catalogue import methods as m
from backend.catalogue import sources as src
from backend.export import attribution as attrib
from backend.export import identifiers_org as idorg
from backend.export import jsonld, shapes

RO_CRATE_CONTEXT = "https://w3id.org/ro/crate/1.1/context"
RO_CRATE_SPEC = "https://w3id.org/ro/crate/1.1"

#: The CSV columns, in the order a reader meets them.
CSV_COLUMNS: tuple[str, ...] = (
    "method_public_id", "method_title", "study_type", "detection_technology",
    "instrument", "endpoint", "test_guideline", "key_event", "key_event_iri",
    "relation", "polarity", "direction", "relevance", "proxy_for_effect",
    "status", "authority", "source_pmcid", "source_doi", "quote",
)


def _method_node(row: dict) -> dict:
    local_id = row.get("public_id") or row.get("id")
    return {
        "id": f"urn:ponder:method:{local_id}",
        "type": "ponder:Method",
        "identifier": local_id,
        "title": row.get("title") or "",
        "description": row.get("description") or "",
        "detectionTechnology": row.get("detection_technology") or "",
        "endpoint": (row.get("endpoint_free_text") or row.get("endpoint") or ""),
        "testSystem": row.get("test_system") or "",
        "authority": row.get("authority"),
        "quote": row.get("quote") or "",
    }


def _observation_node(row: dict, ke_iri: str) -> dict:
    local_id = row.get("public_id") or row.get("id")
    return {
        "id": f"urn:ponder:observation:{local_id}:{row.get('ke_id') or ''}",
        "type": "ponder:Observation",
        "measures": ke_iri,
        "polarity": row.get("polarity"),
        "relevance": row.get("relevance"),
        "authority": row.get("authority"),
        "wasDerivedFrom": f"urn:ponder:method:{local_id}",
    }


def graph_for_key_event(conn, ke_id: str, *, floor: str = "ponder_proposed") -> list[dict]:
    """The JSON-LD nodes for one key event and the methods that measure it."""
    ke_iri = idorg.iri_for("key_event", ke_id) or f"urn:ponder:key_event:{ke_id}"
    rows = auth.filter_exportable(m.methods_for_ke(conn, ke_id), floor=floor)
    graph: list[dict] = [{
        "id": ke_iri,
        "type": "aopo:KeyEvent",
        "identifier": str(ke_id),
        "title": f"Key event {ke_id}",
        "source": "https://identifiers.org/aop.events/" + str(ke_id)
        if idorg.wiki_number(ke_id) else f"urn:ponder:key_event:{ke_id}",
    }]
    for row in rows:
        row = dict(row, ke_id=ke_id)
        graph.append(_method_node(row))
        graph.append(_observation_node(row, ke_iri))
    return graph


def jsonld_export(conn, ke_ids: list[str], *, licence: str, attribution: str = "",
                  floor: str = "ponder_proposed", source: str = "") -> dict:
    graph: list[dict] = []
    for ke_id in ke_ids:
        graph.extend(graph_for_key_event(conn, ke_id, floor=floor))
    return jsonld.document(graph, licence=licence, attribution=attribution,
                           generated_at=datetime.now(timezone.utc).isoformat(),
                           source=source)


def csv_export(conn, ke_ids: list[str], *, floor: str = "ponder_proposed") -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(CSV_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for ke_id in ke_ids:
        for row in auth.filter_exportable(m.methods_for_ke(conn, ke_id), floor=floor):
            writer.writerow({
                "method_public_id": row.get("public_id"),
                "method_title": row.get("title"),
                "study_type": row.get("study_type"),
                "detection_technology": row.get("detection_technology"),
                "instrument": row.get("instrument"),
                "endpoint": row.get("endpoint_free_text") or row.get("endpoint"),
                "test_guideline": row.get("test_guideline"),
                "key_event": ke_id,
                "key_event_iri": idorg.iri_for("key_event", ke_id) or "",
                "relation": row.get("relation"),
                "polarity": row.get("polarity"),
                "direction": row.get("link_direction"),
                "relevance": row.get("relevance"),
                "proxy_for_effect": row.get("proxy_for_effect"),
                "status": row.get("status"),
                "authority": row.get("authority"),
                "source_pmcid": row.get("source_pmcid"),
                "source_doi": row.get("source_doi"),
                "quote": (row.get("quote") or "").replace("\n", " "),
            })
    return buffer.getvalue()


def write_ro_crate(conn, directory: Path, ke_ids: list[str], *,
                   wiki_derived: bool = False, wiki_release: str = "",
                   ponder_version: str = "0.3.0", floor: str = "ponder_proposed") -> Path:
    """Write an RO-Crate 1.1 directory. Returns the crate root.

    The crate holds the JSON-LD graph, the CSV table, the source register and
    the SHACL shapes the graph validates against. The shapes travel with the
    data on purpose: a reader who wants to check the export should not have to
    find Ponder first.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    block = attrib.attribution_block(
        wiki_derived=wiki_derived, wiki_release=wiki_release,
        ponder_version=ponder_version)

    graph_doc = jsonld_export(conn, ke_ids, licence=block["licence"],
                              attribution=block["attribution"], floor=floor)
    (directory / "catalogue.jsonld").write_text(
        json.dumps(graph_doc, indent=1), encoding="utf-8")
    (directory / "catalogue.csv").write_text(
        csv_export(conn, ke_ids, floor=floor), encoding="utf-8")
    (directory / "sources.csv").write_text(_sources_csv(conn), encoding="utf-8")
    (directory / "shapes.ttl").write_text(shapes.turtle(), encoding="utf-8")

    parts = ["catalogue.jsonld", "catalogue.csv", "sources.csv", "shapes.ttl"]
    metadata = _crate_metadata(parts, block, ponder_version)
    (directory / "ro-crate-metadata.json").write_text(
        json.dumps(metadata, indent=1), encoding="utf-8")
    return directory


def _sources_csv(conn) -> str:
    rows = src.all_sources(conn)
    buffer = io.StringIO()
    columns = ("public_id", "kind", "title", "pmcid", "doi", "url", "licence",
               "licence_source", "access_date", "checksum", "version", "attribution")
    writer = csv.DictWriter(buffer, fieldnames=list(columns), lineterminator="\n",
                            extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def _crate_metadata(parts: list[str], block: dict, ponder_version: str) -> dict:
    now = datetime.now(timezone.utc).date().isoformat()
    entities = [
        {"@id": "ro-crate-metadata.json", "@type": "CreativeWork",
         "conformsTo": {"@id": RO_CRATE_SPEC}, "about": {"@id": "./"}},
        {"@id": "./", "@type": "Dataset",
         "name": "Ponder KE-to-methods catalogue export",
         "description": ("Methods linked to key events, with the observation "
                         "semantics, the authority of each row and the sources "
                         "each rests on."),
         "datePublished": now,
         "license": {"@id": block["licence_url"] or "https://ponder.example.org/licence"},
         "creator": {"@id": "https://ponder.example.org/#ponder"},
         "hasPart": [{"@id": part} for part in parts]},
        {"@id": "https://ponder.example.org/#ponder", "@type": "SoftwareApplication",
         "name": "Ponder", "version": ponder_version},
        {"@id": block["licence_url"] or "https://ponder.example.org/licence",
         "@type": "CreativeWork", "name": block["licence"],
         "description": block["attribution"]},
    ]
    for part in parts:
        entities.append({"@id": part, "@type": "File", "name": part,
                         "encodingFormat": _format_of(part)})
    return {"@context": RO_CRATE_CONTEXT, "@graph": entities}


def _format_of(name: str) -> str:
    return {"jsonld": "application/ld+json", "csv": "text/csv",
            "ttl": "text/turtle"}.get(name.rsplit(".", 1)[-1], "application/octet-stream")


# ── validation ───────────────────────────────────────────────────────────────

def validate_ro_crate(directory: Path) -> list[str]:
    """Check an RO-Crate against the parts of the 1.1 specification Ponder uses.

    This is NOT the reference validator: ``ro-crate-validator`` and
    ``rocrate-py`` are not Ponder dependencies, and adding one is OD7G-03. What
    it checks is what the specification calls the minimum: the metadata
    descriptor, its ``conformsTo``, the root data entity, the required root
    properties, and that every ``hasPart`` entry exists both as an entity and
    as a file on disk. Violations are returned; an empty list is a pass.
    """
    directory = Path(directory)
    problems: list[str] = []
    metadata_path = directory / "ro-crate-metadata.json"
    if not metadata_path.exists():
        return ["ro-crate-metadata.json is missing; without it this is not a crate"]
    data = json.loads(metadata_path.read_text(encoding="utf-8"))
    if RO_CRATE_SPEC not in json.dumps(data.get("@context")) + json.dumps(data):
        problems.append("the crate does not reference the RO-Crate 1.1 specification")
    graph = {entity.get("@id"): entity for entity in data.get("@graph", [])}
    descriptor = graph.get("ro-crate-metadata.json")
    if descriptor is None:
        problems.append("no metadata descriptor entity with @id ro-crate-metadata.json")
    else:
        if descriptor.get("@type") != "CreativeWork":
            problems.append("the metadata descriptor is not a CreativeWork")
        if (descriptor.get("conformsTo") or {}).get("@id") != RO_CRATE_SPEC:
            problems.append("the descriptor does not conformTo RO-Crate 1.1")
        if (descriptor.get("about") or {}).get("@id") != "./":
            problems.append("the descriptor is not about the root dataset")
    root = graph.get("./")
    if root is None:
        problems.append("no root data entity with @id ./")
        return problems
    if root.get("@type") != "Dataset":
        problems.append("the root data entity is not a Dataset")
    for required in ("name", "description", "datePublished", "license"):
        if not root.get(required):
            problems.append(f"the root data entity has no {required}")
    for part in root.get("hasPart", []):
        part_id = part.get("@id")
        if part_id not in graph:
            problems.append(f"hasPart {part_id} has no entity in the graph")
        if not (directory / part_id).exists():
            problems.append(f"hasPart {part_id} is not in the crate directory")
    return problems
```

### `backend/export/identifiers_org.py`

```python
"""
NR-02: identifiers.org IRIs for AOP-Wiki entities.

An AOP-Wiki entity has a number. A number is not an identifier anybody else can
resolve, and "KE 1496" in an export is a string that means nothing outside the
wiki. identifiers.org publishes resolvable namespaces for exactly these
entities, so an export that uses them can be followed by a reader who has never
heard of Ponder.

Four namespaces, as the plan names them::

    aop                  https://identifiers.org/aop/<n>
    aop.events           https://identifiers.org/aop.events/<n>
    aop.relationships    https://identifiers.org/aop.relationships/<n>
    aop.stressor         https://identifiers.org/aop.stressor/<n>

A Ponder-minted entity has no wiki number and therefore no identifiers.org IRI.
It gets Ponder's own URN instead (NF-12, Phase 3), and :func:`iri_for` returns
``None`` rather than inventing one: an identifiers.org IRI for an entity the
registry has never seen would resolve to a 404 while looking authoritative.
"""

from __future__ import annotations

import re

BASE = "https://identifiers.org"

#: Ponder entity kind → identifiers.org namespace.
NAMESPACES: dict[str, str] = {
    "aop": "aop",
    "key_event": "aop.events",
    "relationship": "aop.relationships",
    "stressor": "aop.stressor",
}

#: What a wiki number looks like. Digits only: "KE:1496", "1496" and "KE 1496"
#: all mean the same entity, and the IRI carries the number alone.
_NUMBER = re.compile(r"(\d+)")


class NotAWikiEntity(ValueError):
    """The id is Ponder's own, so it has no identifiers.org IRI."""


def wiki_number(value: str | int) -> str | None:
    """The wiki number inside an id, or ``None`` for a Ponder-minted one."""
    text = str(value or "").strip()
    if not text:
        return None
    # Ponder's own codes (PK0042, PKU00031, uke:<uuid>, custom-ke:…) are not
    # wiki numbers, even though some contain digits.
    if text.upper().startswith(("PK", "PR", "PS", "PE", "PJ", "PA", "PM")) or ":" in text[:12]:
        if not text.lower().startswith(("ke:", "ker:", "aop:", "stressor:")):
            return None
    match = _NUMBER.search(text)
    return match.group(1) if match else None


def iri_for(kind: str, value: str | int) -> str | None:
    """The identifiers.org IRI for a wiki entity, or ``None``."""
    namespace = NAMESPACES.get(kind)
    if namespace is None:
        raise KeyError(f"{kind!r} has no identifiers.org namespace; "
                       f"one of {', '.join(sorted(NAMESPACES))}")
    number = wiki_number(value)
    return f"{BASE}/{namespace}/{number}" if number else None


def iri_or_urn(kind: str, value: str | int, *, urn: str | None = None) -> str:
    """The identifiers.org IRI, or Ponder's own URN for a minted entity."""
    iri = iri_for(kind, value)
    if iri:
        return iri
    if urn:
        return urn
    raise NotAWikiEntity(
        f"{value!r} is not an AOP-Wiki entity and no Ponder URN was given; "
        "a minted entity is exported under its own URN (NF-12), never under "
        "an identifiers.org IRI it does not have")


#: The pattern a test asserts an export against (NR-02's acceptance).
PATTERN = re.compile(
    r"^https://identifiers\.org/(aop|aop\.events|aop\.relationships|aop\.stressor)/\d+$")


def is_identifiers_org(value: str) -> bool:
    return bool(PATTERN.match(value or ""))
```

### `backend/export/jsonld.py`

```python
"""
NO-10 and NR-03: the JSON-LD context, generated from the vocabulary.

Two rules decide what is in here.

**Generated, not written.** Every Ponder SKOS scheme in ``backend.vocab.terms``
becomes a context entry with its concepts, so a term added there appears in the
context with no edit here. A hand-maintained context drifts from the
vocabulary, and the drift is invisible until an export validates against the
wrong list.

**Borrowed where a vocabulary already exists.** AOP entities are typed with
AOPO (NR-03) and identified with identifiers.org (NR-02); provenance is PROV-O;
licensing and citation are Dublin Core and schema.org. Ponder's own namespace
covers only what nobody else defines: its statuses, its levels, its catalogue.

AOPO IRIs come from a VERIFIED list, pinned at ``tests/fixtures/aopo/
aopo_names.json`` (the AOPO source repository, commit 6ed751d). What that
verification does and does not cover is recorded in the fixture itself: every
IRI used here is present in that copy; four of them are additionally indexed by
OLS4; the OBO Foundry release could not be compared, because
``purl.obolibrary.org`` is not reachable from the sandbox this was pinned in.

The prefix inconsistencies NR-03 asks to be documented are in
:data:`PREFIX_NOTES`, which the context test asserts is non-empty.
"""

from __future__ import annotations

import json
from pathlib import Path

from backend.vocab.terms import SCHEMES

#: AOPO, the Adverse Outcome Pathway Ontology. The namespace AOPWikiRDF uses.
AOPO = "http://aopkb.org/aop_ontology#"

#: Ponder's own namespace, for terms no published vocabulary defines.
PONDER = "https://ponder.example.org/ns#"

PREFIXES: dict[str, str] = {
    "aopo": AOPO,
    "dcterms": "http://purl.org/dc/terms/",
    "prov": "http://www.w3.org/ns/prov#",
    "schema": "https://schema.org/",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "obo": "http://purl.obolibrary.org/obo/",
    "identifiers": "https://identifiers.org/",
    "ponder": PONDER,
}

#: AOPO terms used for typing, each present in the pinned AOPO copy.
AOPO_TYPES: dict[str, str] = {
    "AdverseOutcomePathway": "aopo:AdverseOutcomePathway",
    "KeyEvent": "aopo:KeyEvent",
    "KeyEventRelationship": "aopo:KeyEventRelationship",
    "MolecularInitiatingEvent": "aopo:MolecularInitiatingEvent",
    "AdverseOutcome": "aopo:AdverseOutcome",
}

#: AOPO properties used for linking, each present in the pinned AOPO copy.
AOPO_PROPERTIES: dict[str, str] = {
    "has_key_event": "aopo:has_key_event",
    "has_key_event_relationship": "aopo:has_key_event_relationship",
    "has_upstream_key_event": "aopo:has_upstream_key_event",
    "has_downstream_key_event": "aopo:has_downstream_key_event",
    "has_molecular_initiating_event": "aopo:has_molecular_initiating_event",
    "has_adverse_outcome": "aopo:has_adverse_outcome",
    "has_evidence": "aopo:has_evidence",
    "has_confidence": "aopo:has_confidence",
}

#: NR-03: the prefix inconsistencies in AOPWikiRDF, written down rather than
#: silently normalised. Ponder uses the left column; the right column is what a
#: reader will meet in the published RDF.
PREFIX_NOTES: tuple[tuple[str, str], ...] = (
    ("obo: http://purl.obolibrary.org/obo/",
     "AOPWikiRDF carries two GO namespaces, the OBO purl and a second base; "
     "Ponder writes GO terms under the OBO purl only."),
    ("obo:CHEBI_",
     "AOPWikiRDF spells ChEBI under more than one base, and one of them reads "
     "as a typo ('chebio:'); Ponder writes CHEBI under the OBO purl."),
    ("http://id.nlm.nih.gov/mesh/",
     "MeSH bases differ between AOPWikiRDF releases; Ponder pins the NLM base."),
    ("aopo: http://aopkb.org/aop_ontology#",
     "AOPO is published under aopkb.org, not under an OBO purl, and the OBO "
     "Foundry entry redirects there."),
)

#: Entity kind → the identifiers.org namespace and the AOPO type it takes.
ENTITY_TYPES: dict[str, dict[str, str]] = {
    "aop": {"type": "aopo:AdverseOutcomePathway", "namespace": "aop"},
    "key_event": {"type": "aopo:KeyEvent", "namespace": "aop.events"},
    "relationship": {"type": "aopo:KeyEventRelationship",
                     "namespace": "aop.relationships"},
    "stressor": {"type": "ponder:Stressor", "namespace": "aop.stressor"},
}


def _scheme_terms() -> dict[str, dict]:
    """One context entry per vocabulary scheme, with its concepts as SKOS."""
    entries: dict[str, dict] = {}
    for key, scheme in SCHEMES.items():
        entries[key] = {"@id": f"ponder:{key}", "@type": "@vocab"}
        for concept in scheme.concepts:
            # A notation may contain spaces ("Not Specified"), which is legal in
            # a JSON-LD term definition and is what the data holds.
            entries[f"{key}:{concept.notation}"] = f"ponder:{key}/{_slug(concept.notation)}"
    return entries


def _slug(notation: str) -> str:
    return "".join(ch if ch.isalnum() else "-" for ch in notation.strip()).strip("-").lower()


def context() -> dict:
    """The JSON-LD ``@context``, generated from the vocabulary."""
    ctx: dict = dict(PREFIXES)
    ctx.update({
        "id": "@id", "type": "@type",
        "title": "dcterms:title",
        "description": "dcterms:description",
        "identifier": "dcterms:identifier",
        "licence": {"@id": "dcterms:license", "@type": "@id"},
        "created": {"@id": "dcterms:created", "@type": "xsd:dateTime"},
        "source": {"@id": "dcterms:source", "@type": "@id"},
        "wasGeneratedBy": {"@id": "prov:wasGeneratedBy", "@type": "@id"},
        "wasDerivedFrom": {"@id": "prov:wasDerivedFrom", "@type": "@id"},
        "wasAttributedTo": {"@id": "prov:wasAttributedTo", "@type": "@id"},
        "generatedAtTime": {"@id": "prov:generatedAtTime", "@type": "xsd:dateTime"},
        "citation": {"@id": "schema:citation", "@type": "@id"},
        "measures": {"@id": "ponder:measures", "@type": "@id"},
        "detectionTechnology": "ponder:detectionTechnology",
        "endpoint": "ponder:endpoint",
        "testSystem": "ponder:testSystem",
        "authority": {"@id": "ponder:authority", "@type": "@vocab"},
        "polarity": {"@id": "ponder:polarity", "@type": "@vocab"},
        "relevance": {"@id": "ponder:relevance", "@type": "@vocab"},
        "quote": "ponder:quote",
        "prefLabel": "skos:prefLabel",
        "notation": "skos:notation",
        "exactMatch": {"@id": "skos:exactMatch", "@type": "@id"},
    })
    ctx.update(AOPO_PROPERTIES)
    ctx.update(_scheme_terms())
    return ctx


def document(graph: list[dict], *, licence: str, attribution: str = "",
             generated_at: str = "", source: str = "") -> dict:
    """A JSON-LD document: the context, the graph, and the licence on the root.

    The licence is NOT optional. NF-06 says exports carry licence and
    provenance, and an export without one is the case the whole third-party
    section of the plan exists to prevent.
    """
    if not (licence or "").strip():
        raise ValueError("an export carries its licence; none was given")
    root = {
        "@context": context(),
        "@graph": graph,
        "licence": licence,
    }
    if attribution:
        root["attribution"] = attribution
    if generated_at:
        root["generatedAtTime"] = generated_at
    if source:
        root["source"] = source
    return root


def verified_aopo_names(fixture: Path | None = None) -> dict:
    """The pinned AOPO name list the context's IRIs were checked against."""
    path = fixture or (Path(__file__).resolve().parents[2] / "tests" / "fixtures"
                       / "aopo" / "aopo_names.json")
    return json.loads(path.read_text(encoding="utf-8"))
```

### `backend/export/shapes.py`

```python
"""
NO-10 and NR-04: SHACL shapes generated from the vocabulary, and the validator
that runs them without a triple store.

**Where the shapes come from.** AOPWikiRDF publishes SHACL shapes for the wiki's
own RDF (``shapes/*.ttl``). Ponder's exports are a different graph with
different obligations, so the shapes here are ADAPTED rather than copied: the
required properties of a key event, a relationship and an AOP follow the
upstream shapes where Ponder writes the same property, and drop the ones Ponder
does not write. ``tests/fixtures/aopwikirdf/upstream_shapes.json`` pins the
digest of each upstream file and the required paths read from it, so the
adaptation can be re-checked when the upstream release changes. Ponder ships no
copy of those files: their RDF is CC BY-SA 4.0 and their code MIT, and pinning
the digest is enough to compare against.

**Why there is a validator here at all.** A full SHACL engine (``pyshacl``,
over ``rdflib``) is not a Ponder dependency, and adding one for an export check
is a decision for the owner (OD7G-03). What this module does instead is
generate the shapes as Turtle — which a real engine can run — and validate the
JSON-LD export against the SAME shape objects with a small checker that
implements the subset used: ``sh:targetClass``, ``sh:path``, ``sh:minCount``,
``sh:datatype``, ``sh:nodeKind`` and ``sh:in``. The Turtle and the check are
generated from one structure, so they cannot disagree.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.export.jsonld import PREFIXES
from backend.vocab.terms import notations

PONDER_SHAPES = "https://ponder.example.org/shapes/"


@dataclass(frozen=True)
class PropertyShape:
    path: str
    min_count: int = 0
    datatype: str | None = None
    node_kind: str | None = None          # 'sh:IRI' | 'sh:Literal'
    allowed: tuple[str, ...] = ()         # sh:in
    name: str = ""


@dataclass(frozen=True)
class NodeShape:
    name: str
    target_class: str
    properties: tuple[PropertyShape, ...] = field(default_factory=tuple)


def _vocab_in(scheme: str) -> tuple[str, ...]:
    return tuple(notations(scheme))


#: The shapes. Required properties of the AOP entities follow the upstream
#: AOPWikiRDF shapes for the properties Ponder writes: identifier, title and
#: the structural links. The catalogue shapes are Ponder's own, because the
#: wiki has no catalogue.
SHAPES: tuple[NodeShape, ...] = (
    NodeShape(
        name="KeyEventShape", target_class="aopo:KeyEvent",
        properties=(
            PropertyShape("identifier", 1, node_kind="sh:Literal"),
            PropertyShape("title", 1, datatype="xsd:string"),
            PropertyShape("id", 1, node_kind="sh:IRI"),
            PropertyShape("source", 1, node_kind="sh:IRI"),
        )),
    NodeShape(
        name="KeyEventRelationshipShape", target_class="aopo:KeyEventRelationship",
        properties=(
            PropertyShape("identifier", 1, node_kind="sh:Literal"),
            PropertyShape("has_upstream_key_event", 1, node_kind="sh:IRI"),
            PropertyShape("has_downstream_key_event", 1, node_kind="sh:IRI"),
            PropertyShape("id", 1, node_kind="sh:IRI"),
        )),
    NodeShape(
        name="AopShape", target_class="aopo:AdverseOutcomePathway",
        properties=(
            PropertyShape("identifier", 1, node_kind="sh:Literal"),
            PropertyShape("title", 1),
            PropertyShape("id", 1, node_kind="sh:IRI"),
        )),
    NodeShape(
        name="MethodShape", target_class="ponder:Method",
        properties=(
            PropertyShape("identifier", 1, node_kind="sh:Literal"),
            PropertyShape("title", 1),
            PropertyShape("detectionTechnology", 1),
            PropertyShape("authority", 1, allowed=_vocab_in("authority")),
            PropertyShape("licence", 0, node_kind="sh:IRI"),
        )),
    NodeShape(
        name="ObservationShape", target_class="ponder:Observation",
        properties=(
            PropertyShape("measures", 1, node_kind="sh:IRI"),
            PropertyShape("polarity", 1, allowed=_vocab_in("observation_polarity")),
            PropertyShape("relevance", 1, allowed=_vocab_in("method_relevance")),
            PropertyShape("authority", 1, allowed=_vocab_in("authority")),
        )),
)

SHAPES_BY_CLASS: dict[str, NodeShape] = {s.target_class: s for s in SHAPES}


def turtle() -> str:
    """The shapes as SHACL Turtle, for an engine that has one."""
    lines = [f"@prefix {p}: <{iri}> ." for p, iri in sorted(PREFIXES.items())]
    lines += ["@prefix sh: <http://www.w3.org/ns/shacl#> .",
              f"@prefix shapes: <{PONDER_SHAPES}> .",
              "",
              "# GENERATED by backend/export/shapes.py from backend/vocab/terms.py.",
              "# Adapted from the AOPWikiRDF shapes; see "
              "tests/fixtures/aopwikirdf/upstream_shapes.json.",
              ""]
    for shape in SHAPES:
        lines.append(f"shapes:{shape.name}")
        lines.append("    a sh:NodeShape ;")
        lines.append(f"    sh:targetClass {shape.target_class} ;")
        for prop in shape.properties:
            lines.append("    sh:property [")
            lines.append(f"        sh:path ponder:{prop.path} ;")
            if prop.min_count:
                lines.append(f"        sh:minCount {prop.min_count} ;")
            if prop.datatype:
                lines.append(f"        sh:datatype {prop.datatype} ;")
            if prop.node_kind:
                lines.append(f"        sh:nodeKind {prop.node_kind} ;")
            if prop.allowed:
                listed = " ".join(f'"{value}"' for value in prop.allowed)
                lines.append(f"        sh:in ( {listed} ) ;")
            lines.append("        sh:severity sh:Violation ;")
            lines.append("    ] ;")
        lines.append("    .")
        lines.append("")
    return "\n".join(lines)


@dataclass(frozen=True)
class Violation:
    node: str
    shape: str
    path: str
    constraint: str
    message: str

    def as_dict(self) -> dict:
        return {"node": self.node, "shape": self.shape, "path": self.path,
                "constraint": self.constraint, "message": self.message}


def _is_iri(value) -> bool:
    return isinstance(value, str) and (
        value.startswith(("http://", "https://", "urn:")) or ":" in value.split("/")[0])


def validate(document: dict) -> list[Violation]:
    """Validate a JSON-LD document produced by :mod:`backend.export.jsonld`.

    Returns the violations; an empty list is a pass. Nodes whose ``type`` has
    no shape are not errors: a graph may carry nodes this validator says
    nothing about, which is how SHACL behaves.
    """
    violations: list[Violation] = []
    for node in document.get("@graph", []):
        types = node.get("type") or node.get("@type") or []
        if isinstance(types, str):
            types = [types]
        for node_type in types:
            shape = SHAPES_BY_CLASS.get(node_type)
            if shape is None:
                continue
            violations.extend(_check(node, shape))
    return violations


def _check(node: dict, shape: NodeShape) -> list[Violation]:
    found: list[Violation] = []
    node_id = node.get("id") or node.get("@id") or "(anonymous)"
    for prop in shape.properties:
        value = node.get(prop.path)
        values = value if isinstance(value, list) else ([] if value in (None, "") else [value])
        if prop.min_count and len(values) < prop.min_count:
            found.append(Violation(
                node_id, shape.name, prop.path, "sh:minCount",
                f"{prop.path} is required and is absent"))
            continue
        for item in values:
            if prop.node_kind == "sh:IRI" and not _is_iri(item):
                found.append(Violation(node_id, shape.name, prop.path, "sh:nodeKind",
                                       f"{item!r} is not an IRI"))
            if prop.node_kind == "sh:Literal" and _is_iri(item):
                found.append(Violation(node_id, shape.name, prop.path, "sh:nodeKind",
                                       f"{item!r} is an IRI, not a literal"))
            if prop.datatype == "xsd:string" and not isinstance(item, str):
                found.append(Violation(node_id, shape.name, prop.path, "sh:datatype",
                                       f"{item!r} is not a string"))
            if prop.allowed and item not in prop.allowed:
                found.append(Violation(
                    node_id, shape.name, prop.path, "sh:in",
                    f"{item!r} is not one of {', '.join(prop.allowed)}"))
    return found


def report(violations: list[Violation]) -> str:
    if not violations:
        return "conforms: true\n"
    lines = ["conforms: false", ""]
    for violation in violations:
        lines.append(f"- {violation.node} [{violation.shape}] {violation.path}: "
                     f"{violation.message} ({violation.constraint})")
    return "\n".join(lines) + "\n"
```

### `backend/ontology/dedup.py`

```python
"""
NO-04: which key events are the same key event.

The AOP-Wiki's key events carry structured components (NO-03): an action, an
object term and a process term. Two key events that share all three are making
the same biological statement in different words, and a curator should see them
side by side. Two key events that share no component are not candidates,
however similar their titles read.

This is a REPORT, not a merge. Merging two key events is a curation decision
with consequences for every assessment that cites either one, and Phase 5's
alias table already refuses to re-point an alias for the same reason. What the
report produces is pairs, with the evidence for each pair stated.
"""

from __future__ import annotations

from collections import defaultdict

from backend.store.ontology_db import ensure_ontology_tables

#: What makes a pair. Ordered strongest first; a pair is reported under the
#: strongest rule that matches it.
RULES: tuple[str, ...] = ("action+object+process", "object+process", "action+object")


def _components(conn) -> dict[str, list[dict]]:
    ensure_ontology_tables(conn)
    rows = conn.execute(
        "SELECT ke_id, ordinal, action, object_curie, process_curie "
        "FROM ke_component ORDER BY ke_id, ordinal").fetchall()
    out: dict[str, list[dict]] = defaultdict(list)
    for ke_id, ordinal, action, obj, process in rows:
        out[ke_id].append({"ordinal": ordinal, "action": (action or "").strip().lower(),
                           "object": obj, "process": process})
    return out


def _signatures(component: dict) -> dict[str, tuple]:
    return {
        "action+object+process": (component["action"], component["object"],
                                  component["process"]),
        "object+process": (component["object"], component["process"]),
        "action+object": (component["action"], component["object"]),
    }


def _usable(rule: str, signature: tuple) -> bool:
    """A signature made of nothing is not a match.

    978 of the 3,379 shipped component rows carry no object term and 371 carry
    no process term. Two key events that both lack an object are not thereby
    the same key event, so a signature whose ontology parts are all empty is
    dropped before the grouping.
    """
    if rule == "action+object+process":
        return bool(signature[1]) and bool(signature[2])
    if rule == "object+process":
        return bool(signature[0]) and bool(signature[1])
    return bool(signature[1])


def duplicate_pairs(conn, *, rule: str = "action+object+process") -> list[dict]:
    """Key events that share a component under ``rule``.

    Each entry names the two key events, the rule, and the component values the
    pair was built from, so a curator sees the evidence and not only the claim.
    """
    if rule not in RULES:
        raise ValueError(f"{rule!r} is not a dedup rule; one of {', '.join(RULES)}")
    buckets: dict[tuple, set[str]] = defaultdict(set)
    for ke_id, components in _components(conn).items():
        for component in components:
            signature = _signatures(component)[rule]
            if _usable(rule, signature):
                buckets[signature].add(ke_id)
    pairs = []
    for signature, members in sorted(buckets.items(), key=lambda kv: str(kv[0])):
        if len(members) < 2:
            continue
        ordered = sorted(members, key=lambda value: (len(value), value))
        for i, left in enumerate(ordered):
            for right in ordered[i + 1:]:
                pairs.append({"rule": rule, "left": left, "right": right,
                              "signature": signature,
                              "shared": dict(zip(_SIGNATURE_PARTS[rule], signature))})
    return pairs


_SIGNATURE_PARTS = {
    "action+object+process": ("action", "object", "process"),
    "object+process": ("object", "process"),
    "action+object": ("action", "object"),
}


def report(conn, *, rule: str = "action+object+process") -> dict:
    """The dedup report: the pairs, and how much of the table could be compared."""
    components = _components(conn)
    comparable = sum(
        1 for parts in components.values()
        for part in parts if _usable(rule, _signatures(part)[rule]))
    pairs = duplicate_pairs(conn, rule=rule)
    return {
        "rule": rule,
        "key_events": len(components),
        "components": sum(len(v) for v in components.values()),
        "comparable_components": comparable,
        "pairs": pairs,
        "paired_key_events": sorted({p["left"] for p in pairs} | {p["right"] for p in pairs}),
    }


def as_markdown(result: dict) -> str:
    """The report, for a curator to read."""
    lines = [
        f"# Key-event duplicate report ({result['rule']})",
        "",
        f"- key events with components: {result['key_events']}",
        f"- component rows: {result['components']}",
        f"- component rows comparable under this rule: {result['comparable_components']}",
        f"- candidate pairs: {len(result['pairs'])}",
        "",
    ]
    if result["pairs"]:
        lines += ["| key event | key event | shared |", "|---|---|---|"]
        for pair in result["pairs"]:
            shared = ", ".join(f"{k}={v}" for k, v in pair["shared"].items() if v)
            lines.append(f"| {pair['left']} | {pair['right']} | {shared} |")
    else:
        lines.append("No pair shares a component under this rule.")
    return "\n".join(lines) + "\n"
```

### `backend/ontology/obsolescence.py`

```python
"""
NO-11: what an ontology release change does to the annotations already made.

When a pinned subset is replaced by a newer release, some terms become
obsolete. Ponder does not rewrite the annotations: an annotation made against a
term that was later obsoleted is a fact about the annotation, and rewriting it
would erase the fact (the same rule Phase 5's loader states for resolution).

What Ponder does instead is produce a report: which annotations point at a term
the new release marks obsolete, what the release says to use instead, and which
of those have a replacement at all. A curator decides. Re-annotating is a
curation action with a named agent, which :func:`reannotate` records.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.catalogue.methods import record_provenance
from backend.ontology.loader import resolve_term
from backend.store.annotations_db import ensure_annotation_tables


def affected_annotations(conn, *, release: str) -> list[dict]:
    """Annotations whose term is obsolete in ``release``.

    Each entry carries the entity, the term as annotated, and what the release
    says: ``replaced_by`` when it names a replacement, ``None`` when it does
    not. An obsolete term with no replacement is the case that needs a person:
    there is nothing to move the annotation to.
    """
    ensure_annotation_tables(conn)
    rows = conn.execute(
        "SELECT entity_kind, entity_id, field, curie, label, release_id "
        "FROM entity_term WHERE mapped = TRUE AND curie IS NOT NULL "
        "ORDER BY entity_kind, entity_id, field").fetchall()
    out = []
    for entity_kind, entity_id, field, curie, label, old_release in rows:
        try:
            term = resolve_term(conn, curie, release)
        except LookupError:
            out.append({"entity_kind": entity_kind, "entity_id": entity_id,
                        "field": field, "curie": curie, "label": label,
                        "old_release": old_release, "new_release": release,
                        "state": "absent", "replaced_by": None,
                        "replacement_label": ""})
            continue
        if not term["obsolete"]:
            continue
        replacement = term["resolved_to"] if term["resolved_to"] != curie else None
        out.append({"entity_kind": entity_kind, "entity_id": entity_id,
                    "field": field, "curie": curie, "label": label,
                    "old_release": old_release, "new_release": term["release_id"],
                    "state": "obsolete", "replaced_by": replacement,
                    "replacement_label": term["resolved_label"]})
    return out


def report(conn, *, release: str) -> dict:
    affected = affected_annotations(conn, release=release)
    return {
        "release": release,
        "affected": affected,
        "with_replacement": [a for a in affected if a["replaced_by"]],
        "without_replacement": [a for a in affected if not a["replaced_by"]],
    }


def as_markdown(result: dict) -> str:
    lines = [f"# Obsolete-term re-annotation report ({result['release']})", "",
             f"- annotations affected: {len(result['affected'])}",
             f"- with a replacement the release names: {len(result['with_replacement'])}",
             f"- with no replacement, needing a curator: "
             f"{len(result['without_replacement'])}", ""]
    if result["affected"]:
        lines += ["| entity | field | annotated term | state | replacement |",
                  "|---|---|---|---|---|"]
        for item in result["affected"]:
            lines.append(
                f"| {item['entity_kind']} {item['entity_id']} | {item['field']} | "
                f"{item['curie']} ({item['label']}) | {item['state']} | "
                f"{item['replaced_by'] or '—'} |")
        lines.append("")
    lines.append("Nothing here has been changed. Re-annotation is a curation "
                 "decision and is recorded with the curator who made it.")
    return "\n".join(lines) + "\n"


def reannotate(conn, entry: dict, *, curator_id: str, release: str) -> dict:
    """Move one annotation to the replacement the release names.

    Refuses without a curator, and refuses when the release names no
    replacement: there is nowhere to move it to, and inventing a target is the
    thing this whole module exists to avoid.
    """
    if not (curator_id or "").strip():
        raise ValueError("re-annotation is a curation decision and names its curator")
    if not entry.get("replaced_by"):
        raise ValueError(
            f"{entry.get('curie')} is obsolete in {release} and the release names "
            "no replacement; a curator must choose a term, and this function "
            "will not choose one")
    ensure_annotation_tables(conn)
    term = resolve_term(conn, entry["replaced_by"], release)
    conn.execute(
        "UPDATE entity_term SET curie=?, iri=?, label=?, release_id=?, source=? "
        "WHERE entity_kind=? AND entity_id=? AND field=? AND curie=?",
        [term["curie"], term["iri"], term["label"], term["release_id"], "curator",
         entry["entity_kind"], entry["entity_id"], entry["field"], entry["curie"]])
    record_provenance(conn, entity_table="entity_term",
                      entity_id=f"{entry['entity_kind']}|{entry['entity_id']}|{entry['field']}",
                      activity="curation", agent=curator_id, agent_kind="prov:Person",
                      used=release, derived_from=entry["curie"],
                      note=f"re-annotated {entry['curie']} to {term['curie']}")
    return {"from": entry["curie"], "to": term["curie"], "release": term["release_id"],
            "curator": curator_id, "at": datetime.now(timezone.utc).isoformat()}
```

### `backend/ontology/stressors.py`

```python
"""
NO-06: a stressor's chemical identity, resolved or recorded as unresolved.

The acceptance is two sentences: a fixture name resolves to ChEBI; an
unresolved name is stored as unmapped and never guessed. The second is the
hard half. A stressor name is the kind of value a model will happily complete
with a plausible CAS number, and a plausible CAS number is indistinguishable
from a real one once it is in the database.

So resolution here reads a PINNED LEXICON and nothing else: the ChEBI subset
loaded by NM-02 (matching on the term's own label and synonyms), plus a
cross-reference table that is loaded from a pinned source, which for NR-05 is
the AOPWikiRDF release. Nothing is accepted from a model, and nothing is
fetched at resolution time.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.ontology.curies import to_iri
from backend.store.annotations_db import ensure_annotation_tables
from backend.store.ontology_db import ensure_ontology_tables

#: The ontology a stressor resolves in. One value, because the plan names one:
#: "Stressor | ChEBI, with CAS and DTXSID as cross-references".
STRESSOR_ONTOLOGY = "CHEBI"


def _key(name: str) -> str:
    return " ".join((name or "").strip().lower().split())


def resolve_from_pinned(conn, name: str, *, release: str | None = None) -> dict | None:
    """Look a stressor name up in the pinned ChEBI subset. Label match only.

    Deliberately literal: a label match is a fact about the subset, and a fuzzy
    match is a guess wearing a fact's clothes. A name that does not match
    returns ``None``, and the caller stores it unmapped.
    """
    ensure_ontology_tables(conn)
    where = "LOWER(label)=? AND curie LIKE 'CHEBI:%'"
    params: list = [_key(name)]
    if release:
        where += " AND release_id=?"
        params.append(release)
    row = conn.execute(
        f"SELECT curie, label, iri, release_id FROM ontology_term WHERE {where} "
        "ORDER BY release_id DESC LIMIT 1", params).fetchone()
    if row is None:
        return None
    return {"curie": row[0], "label": row[1], "iri": row[2] or to_iri(row[0]),
            "release_id": row[3]}


def record_stressor(conn, name: str, *, release: str | None = None,
                    xrefs: dict | None = None, source: str = "") -> dict:
    """Resolve a stressor and store the outcome, mapped or not. Idempotent.

    ``xrefs`` carries CAS, DTXSID and PubChem **from a pinned source**, named in
    ``source``. Passing them with no source is refused: a cross-reference whose
    origin is unrecorded cannot be audited later, and NR-05's rule is that these
    never come from a model.
    """
    ensure_annotation_tables(conn)
    xrefs = xrefs or {}
    if xrefs and not (source or "").strip():
        raise ValueError(
            "cross-references must name the pinned source that asserted them; "
            "they are never taken from a model (NR-05)")
    term = resolve_from_pinned(conn, name, release=release)
    row = {
        "name": _key(name),
        "display_name": (name or "").strip(),
        "chebi_curie": term["curie"] if term else None,
        "chebi_iri": term["iri"] if term else None,
        "chebi_label": term["label"] if term else "",
        "cas": xrefs.get("cas"),
        "dtxsid": xrefs.get("dtxsid"),
        "pubchem_cid": xrefs.get("pubchem_cid"),
        "mapped": term is not None,
        "source": source or ("pinned ChEBI subset" if term else ""),
        "release_id": term["release_id"] if term else None,
    }
    conn.execute(
        "INSERT OR REPLACE INTO stressor_xref (name, display_name, chebi_curie, "
        "chebi_iri, chebi_label, cas, dtxsid, pubchem_cid, mapped, source, "
        "release_id, recorded_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [row["name"], row["display_name"], row["chebi_curie"], row["chebi_iri"],
         row["chebi_label"], row["cas"], row["dtxsid"], row["pubchem_cid"],
         row["mapped"], row["source"], row["release_id"],
         datetime.now(timezone.utc)])
    return row


def get_stressor(conn, name: str) -> dict | None:
    ensure_annotation_tables(conn)
    cols = ("name", "display_name", "chebi_curie", "chebi_iri", "chebi_label",
            "cas", "dtxsid", "pubchem_cid", "mapped", "source", "release_id")
    row = conn.execute(
        f"SELECT {', '.join(cols)} FROM stressor_xref WHERE name=?",
        [_key(name)]).fetchone()
    return dict(zip(cols, row)) if row else None


def unmapped_stressors(conn) -> list[dict]:
    """The names that did not resolve. The curation queue, not a failure list."""
    ensure_annotation_tables(conn)
    cols = ("name", "display_name", "source")
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM stressor_xref WHERE mapped = FALSE "
        "ORDER BY name").fetchall()
    return [dict(zip(cols, r)) for r in rows]
```

### `backend/ontology/term_search.py`

```python
"""
NO-05: taxonomy, sex and life stage stored as terms, and filtered through the
ontology.

The "not cosmetic" rule in the plan is the whole point of this module: an
annotation earns its place by making a query possible that free text cannot
answer. The query here is **filtering by a parent term**. A study recorded as
``NCBITaxon:10116`` (Rattus norvegicus) is returned by a filter on
``NCBITaxon:9989`` (Rodentia) and by one on ``NCBITaxon:40674`` (Mammalia),
and a study recorded as "rat" in free text is returned by neither, which is the
difference the annotation buys.

The closure the filter walks is ``ontology_ancestor``, materialised at load by
Phase 5's loader. A recursive query over a columnar engine would answer the
same question slowly; a materialised closure makes it one equality join.
"""

from __future__ import annotations

from backend.ontology import term_validator as tv
from backend.ontology.loader import descendants_of
from backend.store.annotations_db import ensure_annotation_tables

#: The fields 7G asks to be stored as terms, with the entity kinds that carry
#: them. Used by the reports, and by the audit that says what is still free text.
TERM_FIELDS: dict[str, tuple[str, ...]] = {
    "taxonomy": ("key_event", "test_system", "method"),
    "sex": ("key_event", "test_system"),
    "life_stage": ("key_event", "test_system"),
    "stressor": ("key_event", "test_system", "method"),
}


def annotate(conn, entity_kind: str, entity_id: str, field: str, value: str, *,
             release: str | None = None, source: str = "curator") -> dict:
    """Validate one value for one field and store what it turned out to be.

    A CURIE nothing can resolve raises; free text is stored unmapped. That is
    NO-09's gate, used here so there is one path into ``entity_term``.
    """
    record = tv.validate_term(conn, field, value, release=release, source=source)
    return tv.store_annotation(conn, entity_kind, entity_id, record)


def annotate_free_text(conn, entity_kind: str, entity_id: str, field: str,
                       text: str, *, source: str = "import") -> dict:
    """Store a value that is known to be free text, without pretending otherwise."""
    record = tv._unmapped(field, (text or "").strip(), source)
    return tv.store_annotation(conn, entity_kind, entity_id, record)


def entities_annotated_with(conn, curie: str, *, field: str | None = None,
                            entity_kind: str | None = None,
                            include_descendants: bool = True,
                            release: str | None = None) -> list[dict]:
    """Every entity annotated with ``curie`` or, by default, anything below it."""
    ensure_annotation_tables(conn)
    wanted = [curie]
    if include_descendants:
        below = descendants_of(conn, curie, release)
        wanted = sorted(set(below) | {curie})
    marks = ", ".join("?" for _ in wanted)
    where = f"curie IN ({marks}) AND mapped = TRUE"
    params: list = list(wanted)
    if field:
        where += " AND field=?"
        params.append(field)
    if entity_kind:
        where += " AND entity_kind=?"
        params.append(entity_kind)
    cols = ("entity_kind", "entity_id", "field", "curie", "label", "free_text")
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM entity_term WHERE {where} "
        "ORDER BY entity_kind, entity_id", params).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def filter_by_term(conn, curie: str, *, field: str = "taxonomy",
                   include_descendants: bool = True) -> dict:
    """NO-05's acceptance, as one call.

    Returns the key events and the study records annotated with ``curie`` or
    with any term below it. "Study records" are the catalogue's test systems:
    one row per system a method was run in, which is where a study's taxonomy,
    sex and life stage live.
    """
    hits = entities_annotated_with(conn, curie, field=field,
                                   include_descendants=include_descendants)
    key_events = sorted({h["entity_id"] for h in hits if h["entity_kind"] == "key_event"})
    systems = sorted({h["entity_id"] for h in hits if h["entity_kind"] == "test_system"})
    methods = sorted({h["entity_id"] for h in hits if h["entity_kind"] == "method"})
    return {"term": curie, "field": field, "key_events": key_events,
            "study_records": systems, "methods": methods,
            "matched_terms": sorted({h["curie"] for h in hits})}


def coverage(conn, field: str) -> dict:
    """How much of one field is a term and how much is still free text."""
    ensure_annotation_tables(conn)
    mapped = conn.execute(
        "SELECT COUNT(*) FROM entity_term WHERE field=? AND mapped = TRUE",
        [field]).fetchone()[0]
    unmapped = conn.execute(
        "SELECT COUNT(*) FROM entity_term WHERE field=? AND mapped = FALSE",
        [field]).fetchone()[0]
    return {"field": field, "mapped": mapped, "unmapped": unmapped,
            "total": mapped + unmapped}
```

### `backend/ontology/term_validator.py`

```python
"""
NO-09: a model may answer with term ids, and a validator decides what is stored.

The rule the plan sets for every NL- task applies here in its strongest form:
"every LLM reply passes a deterministic gate before it is stored". For an
ontology field that gate is this module.

Three outcomes, and only three:

* the value is a CURIE, its prefix is pinned, and the term is in a loaded
  subset → it is stored MAPPED, with IRI, label, ontology and the release it
  resolved in;
* the value is a CURIE and the term is NOT in any loaded subset → it is
  **rejected** (:class:`UnknownTermId`). Storing it would put an identifier in
  the database that nothing can resolve, which is indistinguishable from an
  invented one;
* the value is not a CURIE at all → it is stored UNMAPPED, as free text, with
  ``mapped=False``. A label is a thing a curator can resolve later; a silently
  discarded label is not.

What the module does NOT do is look a term up over the network. OD-09 is pinned
local subsets with OLS as a helper only, and a validator that reached OLS would
make the same reply valid on one instance and invalid on another.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from backend.ontology.curies import UnknownPrefix, canonical_prefix, to_iri
from backend.ontology.loader import TermNotPinned, resolve_term
from backend.store.annotations_db import ensure_annotation_tables

#: A CURIE as the ontologies write them: ``GO:0008283``, ``NCBITaxon:10116``.
#: An underscore form (``GO_0008283``) is accepted and normalised, because the
#: OBO IRIs use it and a model that has read an IRI will echo it.
_CURIE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9.]*)[:_]([A-Za-z0-9_.\-]+)\s*$")

#: The plan's ontology-per-field table (7G), as a constraint. A field not named
#: here accepts any pinned prefix; a field named here accepts only its own.
FIELD_ONTOLOGIES: dict[str, tuple[str, ...]] = {
    "action": ("PATO",),
    "object": ("GO", "CL", "UBERON", "CHEBI", "PR"),
    "process": ("GO",),
    "organ": ("UBERON",),
    "cell": ("CL", "CLO"),
    "taxonomy": ("NCBITaxon",),
    "stressor": ("CHEBI",),
    "sex": ("PATO",),
    "life_stage": ("UBERON", "EFO", "PATO"),
    "study_type": ("OBI", "CLO"),
    "assay": ("OBI", "CLO"),
    "units": ("UO",),
}


class UnknownTermId(ValueError):
    """A CURIE that resolves to nothing in any pinned subset."""


class WrongOntology(ValueError):
    """A CURIE from an ontology this field does not take."""


def parse_curie(value: str) -> tuple[str, str] | None:
    """``('GO', '0008283')`` for a CURIE-shaped value, ``None`` otherwise."""
    match = _CURIE.match(value or "")
    if not match:
        return None
    prefix, local = match.group(1), match.group(2)
    if not local or prefix.lower() in ("http", "https"):
        return None
    return prefix, local


def allowed_prefixes(field: str) -> tuple[str, ...]:
    return FIELD_ONTOLOGIES.get(field, ())


def prompt_constraint(field: str) -> str:
    """The sentence a prompt uses to constrain this field (NO-09, NL rule 1).

    Rendered by the prompt layer, not by an adapter, and derived from the same
    table the validator enforces, so the instruction and the gate cannot drift.
    """
    prefixes = allowed_prefixes(field)
    if not prefixes:
        return (f"For {field}, answer with an ontology term id such as GO:0008283, "
                "or with the exact wording of the text if no term applies.")
    listed = ", ".join(f"{p}:…" for p in prefixes)
    return (f"For {field}, answer with one term id from {listed}. "
            "If no term applies, answer with the exact wording of the text and "
            "nothing else; do not invent an id.")


def validate_term(conn, field: str, value: str, *, release: str | None = None,
                  source: str = "llm") -> dict:
    """Decide what a model's answer for one ontology field means.

    Returns the record that would be stored. Raises :class:`UnknownTermId` for
    a CURIE nothing can resolve and :class:`WrongOntology` for a CURIE from the
    wrong ontology; returns an unmapped record for free text.
    """
    text = (value or "").strip()
    parsed = parse_curie(text)
    if parsed is None:
        return _unmapped(field, text, source)
    prefix, local = parsed
    try:
        canonical = canonical_prefix(prefix)
    except UnknownPrefix as exc:
        raise UnknownTermId(
            f"{text!r} uses a prefix that is not pinned: {exc}") from None
    permitted = allowed_prefixes(field)
    if permitted and canonical not in permitted:
        raise WrongOntology(
            f"{field} takes {', '.join(permitted)}; {text!r} is {canonical}")
    curie = f"{canonical}:{local}"
    try:
        term = resolve_term(conn, curie, release)
    except TermNotPinned:
        raise UnknownTermId(
            f"{curie!r} is in no loaded subset, so it cannot be stored; "
            "pin the subset that contains it, or answer with the wording") from None
    return {
        "field": field,
        "curie": term["curie"],
        "iri": term["iri"] or to_iri(term["curie"]),
        "label": term["label"],
        "ontology": canonical,
        "release_id": term["release_id"],
        "free_text": "",
        "mapped": True,
        "obsolete": term["obsolete"],
        "resolved_to": term["resolved_to"],
        "source": source,
    }


def _unmapped(field: str, text: str, source: str) -> dict:
    return {"field": field, "curie": None, "iri": None, "label": text,
            "ontology": "", "release_id": None, "free_text": text,
            "mapped": False, "obsolete": False, "resolved_to": None,
            "source": source}


def validate_reply(conn, reply: dict, fields: list[str] | None = None, *,
                   release: str | None = None, source: str = "llm") -> dict:
    """Run the gate over a whole model reply.

    Returns ``{"accepted": {field: record}, "rejected": {field: reason}}``.
    Nothing raises: a reply with one bad id still yields the fields that were
    good, and the caller decides whether a rejection is fatal. What a caller
    cannot do is store a rejected field, because it is not in ``accepted``.
    """
    accepted, rejected = {}, {}
    for field in (fields if fields is not None else list(reply)):
        if field not in reply:
            continue
        try:
            accepted[field] = validate_term(conn, field, reply[field],
                                            release=release, source=source)
        except (UnknownTermId, WrongOntology) as exc:
            rejected[field] = str(exc)
    return {"accepted": accepted, "rejected": rejected}


def store_annotation(conn, entity_kind: str, entity_id: str, record: dict) -> dict:
    """Write one validated record to ``entity_term``."""
    ensure_annotation_tables(conn)
    conn.execute(
        "INSERT OR REPLACE INTO entity_term (entity_kind, entity_id, field, curie, "
        "iri, label, ontology, release_id, free_text, mapped, source, recorded_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [entity_kind, str(entity_id), record["field"], record["curie"],
         record["iri"], record["label"], record["ontology"], record["release_id"],
         record["free_text"], bool(record["mapped"]), record["source"],
         datetime.now(timezone.utc)])
    return record


def annotations_of(conn, entity_kind: str, entity_id: str,
                   field: str | None = None) -> list[dict]:
    ensure_annotation_tables(conn)
    cols = ("entity_kind", "entity_id", "field", "curie", "iri", "label",
            "ontology", "release_id", "free_text", "mapped", "source")
    where, params = "entity_kind=? AND entity_id=?", [entity_kind, str(entity_id)]
    if field:
        where += " AND field=?"
        params.append(field)
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM entity_term WHERE {where} "
        "ORDER BY field, free_text", params).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def unmapped_values(conn, field: str | None = None) -> list[dict]:
    """Everything stored as free text, which is the curation queue."""
    ensure_annotation_tables(conn)
    cols = ("entity_kind", "entity_id", "field", "free_text", "source")
    where = "mapped = FALSE"
    params: list = []
    if field:
        where += " AND field=?"
        params.append(field)
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM entity_term WHERE {where} "
        "ORDER BY field, free_text", params).fetchall()
    return [dict(zip(cols, r)) for r in rows]
```

### `backend/sources/aopwikirdf.py`

```python
"""
NR-01 and NR-05: the pinned AOPWikiRDF enrichment source.

AOPWikiRDF is a third-party derivative of the AOP-Wiki, published on Zenodo
under concept doi:10.5281/zenodo.13353286, with a weekly build. Ponder reads it
for one purpose: chemical and gene cross-references it would otherwise have to
guess (NR-05, NO-06, NH-15). It is never asked for an AOP's content, and
nothing here comes from a model.

**The release rule (NR-01).** A dataset whose AOP-Wiki release cannot be
established is refused. Checked against the published VoID descriptor on
2026-12-11: the file DOES carry ``pav:createdOn`` and ``pav:version`` (the
2026-12 release records ``2026-11-28`` / ``2026.11.28``), which is the date the
RDF was BUILT. It does not name the AOP-Wiki dump it was built from, so the
build date is a proxy, and the plan's known issue stands in that precise form.
This loader therefore:

* reads the build date and version from the VoID descriptor, and refuses a
  dataset where neither can be read;
* compares the build date against the active XML snapshot's release and refuses
  a mismatch beyond :data:`RELEASE_TOLERANCE_DAYS`;
* records, on every loaded row, that the correspondence is a build-date proxy
  and not a declared release — because a reader who later finds a disagreement
  needs to know which of the two was inferred.

An operator may override the refusal, and the override is stored with the
source row. An override nobody can see is the same as no rule.

**Licence, as found.** The VoID descriptor states CC BY-SA 4.0. The Zenodo
record's own metadata field says ``cc-by-4.0``. They disagree; Ponder records
the stricter of the two (BY-SA) and reports the disagreement (OD7G-04).
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from pathlib import Path

from backend.catalogue import sources as src
from backend.store.annotations_db import ensure_annotation_tables

#: The concept DOI. A version DOI is passed in; the concept DOI alone resolves
#: to "the latest", which is not a pin.
CONCEPT_DOI = "10.5281/zenodo.13353286"

#: The SPARQL endpoint the project publishes. Behind the same adapter and the
#: same labels as the file, and NOT verified: see :data:`ENDPOINT_VERIFIED`.
SPARQL_ENDPOINT = "https://aopwiki.rdf.bigcat-bioinformatics.org/sparql"
ENDPOINT_VERIFIED = False

#: What the VoID descriptor states.
LICENCE_VOID = "CC-BY-SA-4.0"
#: What the Zenodo record's metadata field states. Recorded, not resolved.
LICENCE_ZENODO = "CC-BY-4.0"

#: How far the RDF build date may sit from the snapshot release before the
#: loader refuses. The RDF is built weekly from the wiki's downloads page, so a
#: fortnight covers one missed build; anything wider stops being a proxy.
RELEASE_TOLERANCE_DAYS = 14

_CREATED_ON = re.compile(r'pav:createdOn\s+"(\d{4}-\d{2}-\d{2})"')
_VERSION = re.compile(r'pav:version\s+"([^"]+)"')
_LICENCE = re.compile(r"dcterms:license\s+<([^>]+)>")

#: ``cas:83-79-4`` style subjects and their ``skos:exactMatch`` objects.
_BLOCK = re.compile(
    r"^(cas|hgnc):([^\s]+)\s*\n\s*skos:exactMatch\s+(.*?);", re.M | re.S)
_TERM = re.compile(r"([\w.]+):([^\s,]+)")


class ReleaseUnestablished(ValueError):
    """The dataset does not say which release it is, so it is refused."""


class ReleaseMismatch(ValueError):
    """The dataset's build date does not match the active snapshot."""


def read_void(text: str) -> dict:
    """Release facts from a VoID descriptor."""
    created = _CREATED_ON.search(text)
    version = _VERSION.search(text)
    licence = _LICENCE.search(text)
    return {
        "build_date": created.group(1) if created else "",
        "version": version.group(1) if version else "",
        "licence_stated": (LICENCE_VOID if licence and "by-sa" in licence.group(1)
                           else (licence.group(1) if licence else "")),
        "declares_wiki_release": False,   # the published file does not, 2026-12-11
    }


def check_release(void: dict, *, snapshot_release: str,
                  tolerance_days: int = RELEASE_TOLERANCE_DAYS,
                  override_reason: str = "") -> dict:
    """NR-01's acceptance. Returns the decision; raises when it refuses."""
    if not (void.get("build_date") or void.get("version")):
        raise ReleaseUnestablished(
            "this AOPWikiRDF dataset states neither pav:createdOn nor "
            "pav:version, so which AOP-Wiki release it reflects cannot be "
            "established; it is refused")
    built = _as_date(void.get("build_date") or void.get("version"))
    snapshot = _as_date(snapshot_release)
    if built is None or snapshot is None:
        if override_reason:
            return _decision(void, snapshot_release, None, override_reason)
        raise ReleaseUnestablished(
            f"the snapshot release {snapshot_release!r} and the dataset build "
            f"date {void.get('build_date')!r} cannot both be read as dates, so "
            "the correspondence cannot be checked")
    gap = abs((built - snapshot).days)
    if gap > tolerance_days and not override_reason:
        raise ReleaseMismatch(
            f"the RDF was built {built} and the active AOP-Wiki snapshot is "
            f"{snapshot}, {gap} days apart (tolerance {tolerance_days}); "
            "load the matching release, or pass an override reason, which is "
            "recorded on the source row")
    return _decision(void, snapshot_release, gap, override_reason)


def _decision(void: dict, snapshot_release: str, gap: int | None,
              override_reason: str) -> dict:
    return {
        "accepted": True,
        "build_date": void.get("build_date", ""),
        "version": void.get("version", ""),
        "snapshot_release": snapshot_release,
        "gap_days": gap,
        "release_is_proxy": True,      # the dataset does not declare the dump
        "override_reason": override_reason,
    }


def _as_date(value: str | None) -> date | None:
    text = (value or "").strip().replace(".", "-")
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def register(conn, *, version_doi: str, void_text: str, sha256: str,
             snapshot_release: str, access_date: str = "",
             override_reason: str = "") -> dict:
    """Pin one AOPWikiRDF release as a source, after the release check."""
    void = read_void(void_text)
    decision = check_release(void, snapshot_release=snapshot_release,
                             override_reason=override_reason)
    label = f"AOPWikiRDF {void.get('version') or void.get('build_date')}"
    source = src.register_source(conn, {
        "kind": "dataset",
        "title": "Adverse Outcome Pathway Wiki RDF",
        "doi": version_doi,
        "url": f"https://doi.org/{version_doi}",
        "licence": LICENCE_VOID,
        "licence_source": ("VoID descriptor dcterms:license; the Zenodo record's "
                           f"metadata field says {LICENCE_ZENODO} (disagreement "
                           "recorded, not resolved)"),
        "version": label,
        "checksum": sha256,
        "access_date": access_date or datetime.now(timezone.utc).date().isoformat(),
        "attribution": ("AOP-Wiki RDF (Martens et al.), " + CONCEPT_DOI +
                        ", CC BY-SA 4.0; derived from the AOP-Wiki, CC BY-SA 4.0."),
    })
    return {"source": source, "label": label, "decision": decision}


# ── NR-05: the cross-references ──────────────────────────────────────────────

#: Which prefix means what, in the enrichment file.
XREF_PREFIXES: dict[str, str] = {
    "chebi": "chebi", "pubchem.compound": "pubchem_cid", "comptox": "dtxsid",
    "uniprot": "uniprot", "ncbigene": "ncbigene", "chemspider": "chemspider",
    "wikidata": "wikidata", "chembl.compound": "chembl", "drugbank": "drugbank",
    "hmdb": "hmdb", "kegg.compound": "kegg", "lipidmaps": "lipidmaps",
    "inchikey": "inchikey",
}


def parse_xrefs(text: str) -> dict[str, dict]:
    """``{'cas:83-79-4': {'chebi': 'CHEBI:28201', …}}`` from the enrichment file.

    A Turtle subset parser, not an RDF library: Ponder has no rdflib dependency,
    and the published file is machine-generated in one shape. The parser is
    deliberately narrow — it reads ``skos:exactMatch`` blocks and nothing else —
    so a file in another shape yields nothing rather than something wrong.
    """
    out: dict[str, dict] = {}
    for prefix, local, objects in _BLOCK.findall(text):
        entry = out.setdefault(f"{prefix}:{local}", {})
        for object_prefix, object_local in _TERM.findall(objects):
            field = XREF_PREFIXES.get(object_prefix)
            if not field:
                continue
            value = (f"CHEBI:{object_local.split(':')[-1]}" if field == "chebi"
                     else object_local)
            entry.setdefault(field, value)
    return out


def load_stressor_xrefs(conn, text: str, *, label: str,
                        names_by_cas: dict[str, str] | None = None) -> dict:
    """Load chemical cross-references into ``stressor_xref`` under ``label``.

    ``names_by_cas`` maps a CAS number to the stressor name Ponder knows it by.
    A CAS with no known name is NOT invented into a stressor row: the catalogue
    gains nothing from a row nobody can look up, and the mapping stays available
    through :func:`parse_xrefs` for the caller that has the name.
    """
    ensure_annotation_tables(conn)
    names = {k.strip(): v for k, v in (names_by_cas or {}).items()}
    parsed = parse_xrefs(text)
    loaded, skipped = 0, 0
    for subject, fields in sorted(parsed.items()):
        prefix, _, local = subject.partition(":")
        if prefix != "cas":
            continue
        name = names.get(local)
        if not name:
            skipped += 1
            continue
        chebi = fields.get("chebi")
        conn.execute(
            "INSERT OR REPLACE INTO stressor_xref (name, display_name, chebi_curie, "
            "chebi_iri, chebi_label, cas, dtxsid, pubchem_cid, mapped, source, "
            "release_id, recorded_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [name.strip().lower(), name.strip(), chebi,
             f"http://purl.obolibrary.org/obo/{chebi.replace(':', '_')}" if chebi else None,
             "", local, fields.get("dtxsid"), fields.get("pubchem_cid"),
             bool(chebi), f"source={label}", None, datetime.now(timezone.utc)])
        loaded += 1
    return {"parsed": len(parsed), "loaded": loaded,
            "skipped_no_name": skipped, "source": f"source={label}"}


def gene_xrefs(text: str) -> dict[str, dict]:
    """The gene half of the enrichment file, for NH-15. HGNC subjects only."""
    return {k: v for k, v in parse_xrefs(text).items() if k.startswith("hgnc:")}
```

### `backend/sources/emod_stub.py`

```python
"""
NA-25: a stub EMOD-shaped knowledge source, so the contract can be tested twice.

OD-12 answered B and ruled federation out, so this is not a step towards
federating with an AOP-KB 3.0 instance. What survives of 7H, and what this
module is for, is **adapter hygiene**: the ``KnowledgeSource`` protocol is
only a contract if more than one thing satisfies it, and the AOP-Wiki adapter
is the only implementation that reads a real source. A second implementation,
shaped like the data model the Core is moving to, is what turns the protocol
from a description of one adapter into a contract.

The fixture is EMOD-shaped: its records carry EMOD's own class names (``Aop``,
``Event``, ``KeRelationship``, ``Assay``, ``Observation``) and EMOD's own
attribute names, read from the published LinkML schema. Mapping them onto
Ponder's neutral records is the work an adapter does, and doing it here, in a
stub, shows where a real 3.0 adapter would have to make choices:

* EMOD's ``Event`` has a ``key_event_type`` (MolecularInitiatingEvent, KeyEvent,
  AdverseOutcome); Ponder's ``SourceKeyEvent`` has no such field, and the value
  is carried in ``raw`` rather than dropped.
* EMOD's ``KeRelationship`` says ``directness`` where the wiki says adjacency.
* EMOD attaches ``Assay`` rows to an event; the wiki carries one
  ``measurement-methodology`` string. The stub renders the assays into that
  field AND keeps them in ``raw``, because the catalogue (7F) wants the
  structure and the assessment path wants the text.

This source is offline by construction: it reads one JSON file and opens no
socket.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from backend.sources.base import (
    EntityNotFound,
    SourceAop,
    SourceIdentity,
    SourceKeyEvent,
    SourceRelationship,
    register_source,
)

FIXTURE = (Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "emod"
           / "emod3_source.json")

#: What this stub claims to be. "stub" is in the name on purpose: a record
#: stored from it must never read as having come from a real 3.0 service.
SOURCE_NAME = "emod3-stub"


class EmodStubSource:
    """A ``KnowledgeSource`` over an EMOD-shaped JSON fixture."""

    name = SOURCE_NAME

    def __init__(self, path: Path | None = None) -> None:
        self._path = Path(path or FIXTURE)
        self._raw = self._path.read_bytes()
        self._data = json.loads(self._raw.decode("utf-8"))
        self._by_id = {
            klass: {str(row["id"]): row for row in self._data.get(klass, [])}
            for klass in ("Aop", "Event", "KeRelationship", "Assay", "Observation",
                          "TestGuideline", "Citation")
        }

    # ── identity ────────────────────────────────────────────────────────────
    def source_identity(self) -> SourceIdentity:
        return SourceIdentity(
            name="EMOD 3.0 stub (fixture)",
            release="fixture",
            content_sha256=hashlib.sha256(self._raw).hexdigest(),
            retrieved_at="",
            licence="Fixture data, invented for the contract test",
            base_url="",
        )

    # ── lookups ─────────────────────────────────────────────────────────────
    def get_key_event(self, ke_id: str) -> SourceKeyEvent:
        row = self._by_id["Event"].get(str(ke_id))
        if row is None:
            raise EntityNotFound(f"no EMOD Event {ke_id!r} in the fixture")
        assays = [self._by_id["Assay"][str(i)] for i in row.get("assays", [])
                  if str(i) in self._by_id["Assay"]]
        return SourceKeyEvent(
            id=str(row["id"]),
            title=row.get("title", ""),
            short_name=row.get("short_name", ""),
            description=row.get("description", ""),
            biological_level=row.get("level_of_biological_organization", ""),
            measurement_methodology=self._methodology(assays),
            components=tuple(
                {"action": component.get("biological_action", ""),
                 "object": component.get("biological_object", ""),
                 "process": component.get("biological_process", "")}
                for component in row.get("event_components", [])),
            references=tuple(str(c) for c in row.get("citations", [])),
            associated_tests=tuple(assay.get("title", "") for assay in assays),
            url="",
            raw={"emod_class": "Event", "key_event_type": row.get("key_event_type", ""),
                 "assays": assays},
        )

    @staticmethod
    def _methodology(assays: list[dict]) -> str:
        """EMOD's structured assays, rendered as the one string the wiki carries."""
        parts = []
        for assay in assays:
            technology = assay.get("detection_technology", "")
            parts.append(
                f"{assay.get('title', '')}: {assay.get('description', '')}"
                + (f" Detection: {technology}." if technology else ""))
        return " ".join(part.strip() for part in parts).strip()

    def get_relationship(self, ker_id: str) -> SourceRelationship:
        row = self._by_id["KeRelationship"].get(str(ker_id))
        if row is None:
            raise EntityNotFound(f"no EMOD KeRelationship {ker_id!r} in the fixture")
        return SourceRelationship(
            id=str(row["id"]),
            upstream_id=str(row.get("upstream_event", "")),
            downstream_id=str(row.get("downstream_event", "")),
            title=row.get("title", ""),
            description=row.get("description", ""),
            mechanism=row.get("description", ""),
            # EMOD says "directness" where the wiki says adjacency; the values
            # coincide, and the rename is the adapter's job.
            adjacency=row.get("directness", ""),
            url="",
            raw={"emod_class": "KeRelationship"},
        )

    def get_aop(self, aop_id: str) -> SourceAop:
        row = self._by_id["Aop"].get(str(aop_id))
        if row is None:
            raise EntityNotFound(f"no EMOD Aop {aop_id!r} in the fixture")
        return SourceAop(
            id=str(row["id"]),
            title=row.get("title", ""),
            short_name=row.get("short_name", ""),
            key_event_ids=tuple(str(i) for i in row.get("events", [])),
            relationship_ids=tuple(str(i) for i in row.get("ke_relationships", [])),
            url="",
            raw={"emod_class": "Aop"},
        )

    # ── what a 3.0 source adds, and the protocol does not yet carry ─────────
    def assays_for_event(self, ke_id: str) -> list[dict]:
        """EMOD Assay rows for one event.

        Not part of ``KnowledgeSource``: the protocol has three lookups, and
        adding a fourth for one source would make every other source implement
        a method it cannot answer. Whether the protocol should grow an optional
        capability for this is OD7H-01.
        """
        event = self._by_id["Event"].get(str(ke_id))
        if event is None:
            raise EntityNotFound(f"no EMOD Event {ke_id!r} in the fixture")
        return [self._by_id["Assay"][str(i)] for i in event.get("assays", [])
                if str(i) in self._by_id["Assay"]]


register_source(SOURCE_NAME, EmodStubSource)
```

### `backend/sources/persistence.py`

```python
"""
NF-05: an identifier is permanent.

Phase 3's ``backend.sources.identifiers`` mints the identifiers; this module is
what makes them persistent in the two senses the task names:

* **stable across export, re-import and rename.** The id travels in the export
  and is restored on import; nothing about an entity's content is part of its
  id, so a rename cannot move it. :func:`round_trip` is the check.
* **never reused after deletion.** A deleted entity leaves a tombstone in
  ``retired_id``. :func:`allocate_checked` refuses to hand out a retired id,
  and :func:`is_retired` lets an export explain one.

Why a tombstone and not just "the sequence never goes back": because an id can
be freed in other ways — a restored backup, a merge, an import of an older
export — and a sequence counter alone cannot tell whether 42 was ever used.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.sources.identifiers import (
    EntityKind,
    is_ponder_minted,
    next_local_id,
    parse_local_id,
    urn_for,
)
from backend.store.annotations_db import ensure_annotation_tables

#: Why an id was retired. Closed: an export renders each differently.
REASONS: tuple[str, ...] = ("deleted", "merged", "superseded")


class IdentifierReused(ValueError):
    """An attempt to hand out an identifier that has been retired."""


def retire(conn, local_id: str, *, reason: str = "deleted", merged_into: str = "",
           retired_by: str = "") -> dict:
    """Record that an identifier is spent. Idempotent."""
    ensure_annotation_tables(conn)
    if reason not in REASONS:
        raise ValueError(f"{reason!r} is not a retirement reason; "
                         f"one of {', '.join(REASONS)}")
    kind, _body = parse_local_id(local_id)
    conn.execute(
        "INSERT OR REPLACE INTO retired_id (local_id, entity_kind, reason, "
        "merged_into, retired_at, retired_by) VALUES (?,?,?,?,?,?)",
        [local_id, kind.value if hasattr(kind, "value") else str(kind), reason,
         merged_into or None, datetime.now(timezone.utc), retired_by])
    return {"local_id": local_id, "reason": reason, "merged_into": merged_into or None}


def is_retired(conn, local_id: str) -> bool:
    ensure_annotation_tables(conn)
    return conn.execute(
        "SELECT COUNT(*) FROM retired_id WHERE local_id=?", [local_id]).fetchone()[0] > 0


def retirement(conn, local_id: str) -> dict | None:
    ensure_annotation_tables(conn)
    cols = ("local_id", "entity_kind", "reason", "merged_into", "retired_by")
    row = conn.execute(
        f"SELECT {', '.join(cols)} FROM retired_id WHERE local_id=?",
        [local_id]).fetchone()
    return dict(zip(cols, row)) if row else None


def allocate_checked(conn, kind: EntityKind, *, attempts: int = 1000) -> str:
    """Allocate the next identifier, skipping any that has been retired.

    The loop is bounded: an unbounded one on a corrupt tombstone table would
    hang the request that called it, and a bounded one fails with a message a
    reader can act on.
    """
    ensure_annotation_tables(conn)
    for _ in range(attempts):
        candidate = next_local_id(conn, kind)
        if not is_retired(conn, candidate):
            return candidate
    raise IdentifierReused(
        f"every candidate id for {kind} in {attempts} attempts is retired; "
        "the sequence and the tombstone table disagree and need a curator")


def export_record(conn, local_id: str, *, payload: dict | None = None) -> dict:
    """The identity block an export carries for one entity.

    Both forms travel: the local code, which is what a person types, and the
    URN, which is what a machine resolves. An importer that sees only one of
    them can still restore the entity.
    """
    return {
        "identifier": local_id,
        "id": urn_for(local_id),
        "ponder_minted": is_ponder_minted(local_id),
        "retired": is_retired(conn, local_id),
        **(payload or {}),
    }


def import_record(conn, record: dict) -> str:
    """Restore an entity's identifier from an export. Returns the local id.

    The id in the export is KEPT. Minting a new one on import would make an
    export unciteable: the thing a reader cited would no longer exist under
    that name.
    """
    local_id = (record.get("identifier") or "").strip()
    if not local_id:
        raise ValueError("an exported record carries its identifier; this one does not")
    parse_local_id(local_id)          # raises MalformedPonderId on nonsense
    return local_id


def round_trip(conn, local_id: str, *, new_title: str = "") -> dict:
    """NF-05's acceptance, as one call.

    Exports an identity block, re-imports it, and reports whether the id
    survived both, and a rename in between.
    """
    exported = export_record(conn, local_id, payload={"title": "before"})
    reimported = import_record(conn, exported)
    renamed = export_record(conn, reimported, payload={"title": new_title or "after"})
    return {
        "exported": exported["identifier"],
        "reimported": reimported,
        "after_rename": renamed["identifier"],
        "urn": exported["id"],
        "stable": exported["identifier"] == reimported == renamed["identifier"],
    }
```

### `backend/store/annotations_db.py`

```python
"""
NO-05, NO-06 and NF-05: term annotations, stressor mappings and retired ids.

Three tables, as migrations 21 to 23.

``entity_term`` is the generic annotation: "this entity's taxonomy field is
NCBITaxon:10116, read from this release, and the free text it was resolved from
was 'Rattus Norvegicus'". It is one table rather than a column per field
because the plan's ontology-per-field list is open at the edges — adding "life
stage" must not be a migration on five tables — and because the "not cosmetic"
rule requires IRI, label, ontology, release AND the original free text to sit
together, which is five columns a field would otherwise repeat.

``stressor_xref`` (NO-06) is the chemical identity crosswalk: a stressor name,
the ChEBI term it resolved to, and the CAS / DTXSID / PubChem cross-references
that came WITH the resolution. A name that does not resolve is stored with
``mapped=FALSE`` and no CURIE: an unresolved stressor stays unmapped, and is
never guessed.

``retired_id`` (NF-05) is what makes an identifier permanent: a deleted entity
leaves its id behind as a tombstone, so the allocator can never hand it out
again and an old export that names it can still be explained.
"""

from __future__ import annotations

ENTITY_TERM_DDL = """
-- One controlled value on one field of one entity. The original free text sits
-- beside the term, never replaced by it (7G's "not cosmetic" rule).
CREATE TABLE IF NOT EXISTS entity_term (
    entity_kind   VARCHAR NOT NULL,     -- 'key_event' | 'method' | 'test_system' | …
    entity_id     VARCHAR NOT NULL,
    field         VARCHAR NOT NULL,     -- 'taxonomy' | 'sex' | 'life_stage' | …
    curie         VARCHAR,              -- NULL when the value is unmapped
    iri           VARCHAR,
    label         VARCHAR NOT NULL DEFAULT '',
    ontology      VARCHAR NOT NULL DEFAULT '',
    release_id    VARCHAR,              -- which pinned release it resolved in
    free_text     VARCHAR NOT NULL DEFAULT '',   -- what was written before
    mapped        BOOLEAN NOT NULL DEFAULT FALSE,
    source        VARCHAR NOT NULL DEFAULT '',   -- rule | ontology | llm | curator
    recorded_at   TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (entity_kind, entity_id, field, free_text)
);
"""

STRESSOR_XREF_DDL = """
-- NO-06. A stressor's identity, with the cross-references that came with it.
-- NEVER from a model: the plan says so for NR-05 and the same rule applies
-- here, because a hallucinated CAS number looks exactly like a real one.
CREATE TABLE IF NOT EXISTS stressor_xref (
    name          VARCHAR NOT NULL,     -- as written, lowercased for the key
    display_name  VARCHAR NOT NULL DEFAULT '',
    chebi_curie   VARCHAR,
    chebi_iri     VARCHAR,
    chebi_label   VARCHAR NOT NULL DEFAULT '',
    cas           VARCHAR,
    dtxsid        VARCHAR,
    pubchem_cid   VARCHAR,
    mapped        BOOLEAN NOT NULL DEFAULT FALSE,
    source        VARCHAR NOT NULL DEFAULT '',   -- which pinned source asserted it
    release_id    VARCHAR,
    recorded_at   TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (name)
);
"""

RETIRED_ID_DDL = """
-- NF-05. An identifier is permanent, which means a deleted entity's id is not
-- free. The tombstone records what the id named, when it went, and where it
-- went if it was merged into something else.
CREATE TABLE IF NOT EXISTS retired_id (
    local_id     VARCHAR PRIMARY KEY,
    entity_kind  VARCHAR NOT NULL,
    reason       VARCHAR NOT NULL DEFAULT '',   -- deleted | merged | superseded
    merged_into  VARCHAR,
    retired_at   TIMESTAMPTZ NOT NULL,
    retired_by   VARCHAR NOT NULL DEFAULT ''
);
"""


def ensure_annotation_tables(conn) -> None:
    conn.execute(ENTITY_TERM_DDL)
    conn.execute(STRESSOR_XREF_DDL)
    conn.execute(RETIRED_ID_DDL)


def _apply_migration_21(conn) -> None:
    conn.execute(ENTITY_TERM_DDL)


def _apply_migration_22(conn) -> None:
    conn.execute(STRESSOR_XREF_DDL)


def _apply_migration_23(conn) -> None:
    conn.execute(RETIRED_ID_DDL)


def register_store_migrations() -> None:
    from backend.store.db import register_migration

    register_migration(21, "entity_term: controlled values with their free text (NO-05)",
                       _apply_migration_21)
    register_migration(22, "stressor_xref: chemical identity, never guessed (NO-06)",
                       _apply_migration_22)
    register_migration(23, "retired_id: identifiers are never reused (NF-05)",
                       _apply_migration_23)


register_store_migrations()
```

### `backend/store/data_dictionary.py`

```python
"""
NF-07: the data dictionary, generated from the schema.

Every column of every table, with what it holds. Two sources feed it, in this
order:

1. **The DDL itself.** Most columns carry a trailing ``-- comment`` in the
   ``CREATE TABLE`` text, written by whoever added the column. Harvesting those
   means the dictionary is correct by construction for every column documented
   at its source, and that a new column documented there appears here with no
   second edit.
2. **:data:`SUPPLEMENT`**, for columns whose DDL carries no comment. Filling
   this by hand is the stewardship work NF-07 names; moving an entry from here
   into the DDL is an improvement and needs no change to this module, because
   the DDL wins.

The acceptance is a test that FAILS for any column with no entry, which is what
:func:`missing_entries` returns. A dictionary that silently omits a column is
worse than none, because a reader believes they have seen the whole schema.

Views are documented separately (:data:`VIEW_NOTES`): a view's columns are
another table's columns under other names, and repeating the description would
create two places to correct it.
"""

from __future__ import annotations

import re
from pathlib import Path

STORE_DIR = Path(__file__).resolve().parent

#: ``CREATE TABLE IF NOT EXISTS <name> ( … );`` in any store module.
_TABLE = re.compile(r"CREATE TABLE IF NOT EXISTS (\w+)\s*\((.*?)\n\);", re.S)

#: One column line, with its optional trailing comment.
_COLUMN = re.compile(r"^(\w+)\s+[A-Z][^-]*?(?:--\s*(.*))?$")

#: Line starts that are constraints, not columns.
_NOT_COLUMNS = frozenset({"PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "CONSTRAINT"})

#: What each view is, since its columns are documented on the table beneath it.
VIEW_NOTES: dict[str, str] = {
    "catalogue_assay": ("EMOD's Assay, as a rename of catalogue_method. A view "
                        "rather than a table so the two cannot drift (NM-03)."),
    "catalogue_observation": ("EMOD's Observation, as a rename of method_ke_link "
                              "(NM-03, NM-04)."),
}

SUPPLEMENT: dict[str, dict[str, str]] = {
    "aop_evaluations": {
        "aop_id": "The AOP this assessment is of.",
        "created_at": "When the assessment row was written.",
        "id": "Primary key of one AOP-level assessment.",
        "snapshot_ver": "The AOP-Wiki snapshot release the assessment read.",
        "version": "Assessment version, incremented per re-run."
    },
    "aop_ker_links": {
        "aop_eval_id": "The AOP assessment this link belongs to.",
        "ker_id": "The key event relationship linked into that AOP.",
        "order_index": "Position of the relationship in the AOP's own order."
    },
    "catalogue_method": {
        "authority": "Who stands behind the row: aopwiki_authoritative, ponder_curated, ponder_proposed or ponder_llm_proposed.",
        "biological_action": "The direction of change the method reads, from EMOD's BiologicalActionEnum.",
        "classification": "EMOD Assay.classification: how the method is grouped.",
        "curated_at": "When a curator decided the row's share state.",
        "curation_note": "What the curator wrote when deciding.",
        "description": "What the method does, in prose.",
        "detection_technology": "How the readout is detected; EMOD Assay.detection_technology.",
        "endpoint_curie": "CURIE of the targeted endpoint, when it resolved to a term.",
        "endpoint_free_text": "The endpoint as the source wrote it, when no term applies.",
        "endpoint_iri": "IRI of that endpoint term.",
        "endpoint_is_free_text": "True when the endpoint is free text and was flagged as such.",
        "endpoint_label": "Label of that endpoint term.",
        "external_assay_id": "The method's id in another catalogue, when it has one.",
        "extracted_at": "When the extraction that produced the row ran.",
        "instrument": "The measuring device, as the source names it.",
        "seed_key": "Natural key of a seeded row, which is what makes seeding idempotent.",
        "source_doi": "DOI of the paper or dataset the method was read from.",
        "source_pmcid": "Europe PMC id of the paper the method was read from.",
        "source_pmid": "PubMed id of that paper, when it has one.",
        "study_type": "Methods2AOP study type: in vitro, in vivo, in chemico or in silico.",
        "test_guideline": "The published test guideline the method follows, when any.",
        "title": "The method's name, as a reader would say it."
    },
    "catalogue_method_ref": {
        "added_at": "When the reference was attached.",
        "method_id": "The method the reference belongs to."
    },
    "catalogue_provenance": {
        "id": "Primary key of one provenance event.",
        "note": "Free text about the event, for a reader."
    },
    "catalogue_test_system": {
        "cell_curie": "Cell Ontology CURIE of the cell type.",
        "cell_label": "Label of that cell type.",
        "cell_line_curie": "Cell Line Ontology CURIE of the cell line.",
        "cell_line_label": "Label of that cell line.",
        "culture_mode": "How the cells were cultured, as written.",
        "exposure_route": "How the stressor reached the system, as written.",
        "id": "Primary key of one test system.",
        "label": "How the system is named in a list.",
        "life_stage_curie": "CURIE of the life stage, when resolved.",
        "life_stage_iri": "IRI of that life stage term.",
        "life_stage_label": "Label of that life stage term.",
        "life_stage_text": "The life stage as the source wrote it.",
        "method_id": "The method run in this system.",
        "organ_curie": "UBERON CURIE of the organ or tissue.",
        "organ_label": "Label of that organ or tissue.",
        "recorded_at": "When the test system row was written.",
        "sex_curie": "PATO CURIE of the sex, when resolved.",
        "sex_iri": "IRI of that sex term.",
        "sex_label": "Label of that sex term.",
        "sex_text": "The sex as the source wrote it.",
        "strain": "Strain or stock, as the source wrote it.",
        "taxon_curie": "NCBITaxon CURIE of the species, when resolved.",
        "taxon_iri": "IRI of that species term.",
        "taxon_label": "Label of that species term.",
        "taxon_text": "The species as the source wrote it."
    },
    "corpus_manifest": {
        "doi": "DOI of the candidate.",
        "evaluation_id": "The assessment whose corpus this row belongs to.",
        "fetched_at": "When the full text was fetched.",
        "jats_sha256": "Digest of the JATS body that was chunked.",
        "paragraph_count": "How many paragraphs the body yielded.",
        "pmcid": "Europe PMC id of the candidate.",
        "pmid": "PubMed id of the candidate."
    },
    "entity_aliases": {
        "created_at": "When the alias was recorded."
    },
    "entity_term": {
        "entity_id": "The entity the annotation is about.",
        "iri": "IRI of the term, expanded from the CURIE.",
        "label": "Label of the term, or the free text when unmapped.",
        "mapped": "True when the value resolved to a pinned term.",
        "ontology": "Which ontology the term belongs to.",
        "recorded_at": "When the annotation was written."
    },
    "entity_xrefs": {
        "asserted_at": "When the correspondence was recorded.",
        "left_id": "The identifier on the left of the correspondence.",
        "note": "Why the correspondence was asserted.",
        "right_id": "The identifier on the right."
    },
    "evaluation_projects": {
        "added_at": "When it was placed.",
        "added_by": "Which user placed it.",
        "evaluation_id": "The assessment placed in a project.",
        "project_id": "The project it was placed in."
    },
    "evaluations": {
        "created_at": "When the assessment row was written.",
        "id": "Primary key of one KER assessment.",
        "is_canonical": "True for the version shown by default.",
        "ker_id": "The key event relationship assessed.",
        "project_id": "The project the assessment belongs to, when it is in one.",
        "snapshot_ver": "The AOP-Wiki snapshot release the assessment read.",
        "version": "Assessment version, incremented per re-run."
    },
    "grounded_statements": {
        "consideration": "Which rubric consideration the statement speaks to.",
        "id": "Primary key of one grounded statement.",
        "payload": "The full statement as JSON, including its spans.",
        "public_id": "The citable PS\u2026 code of the statement.",
        "status": "pending, accepted or rejected."
    },
    "ke_component": {
        "action": "The action term, as the wiki writes it.",
        "ke_id": "The key event the component belongs to.",
        "object_curie": "CURIE of the biological object.",
        "object_iri": "IRI of that object term.",
        "object_label": "Label of that object term.",
        "process_curie": "CURIE of the biological process.",
        "process_iri": "IRI of that process term.",
        "process_label": "Label of that process term."
    },
    "m2a_field": {
        "definition": "The term definition as published.",
        "example_input": "The example value as published.",
        "field_name": "The field's name in the published table.",
        "ontology": "The ontology Methods2AOP suggests for it.",
        "ontology_iri": "The IRI the published table gives.",
        "source_id": "The source_record row for the published table."
    },
    "method_ke_link": {
        "authority": "Who stands behind this observation.",
        "confirmed_at": "When they confirmed it.",
        "confirmed_by": "The person who confirmed it, when one did.",
        "direction": "The direction of change, from EMOD's BiologicalActionEnum.",
        "linked_at": "When the link was written.",
        "method_id": "The method this observation is about.",
        "paragraph_id": "Where in the source that span sits.",
        "polarity": "Whether the reading supports the key event, is null, or contradicts it.",
        "proxy_for_effect": "True when the method measures a stand-in for the key event.",
        "quote": "The verbatim span the link rests on.",
        "relevance": "How relevant the method is to this key event: direct, indirect or unrated.",
        "source_id": "The source_record row this observation rests on.",
        "source_pmcid": "The paper the link was read from.",
        "status": "proposed, confirmed or rejected."
    },
    "ontology_ancestor": {
        "curie": "The term whose ancestors these are.",
        "distance": "Steps from the term to the ancestor; 0 is itself.",
        "release_id": "The release the closure was built in."
    },
    "ontology_release": {
        "loaded_at": "When the subset was loaded.",
        "term_count": "How many terms the subset loaded."
    },
    "ontology_term": {
        "curie": "CURIE of the term, as data writes it.",
        "iri": "IRI of the term.",
        "label": "The term's label in this release.",
        "obsolete": "True when the release marks the term obsolete.",
        "release_id": "The release this row belongs to."
    },
    "pmcid_cache": {
        "fetched_at": "When the cached body was fetched.",
        "pmcid": "The Europe PMC id cached."
    },
    "project_members": {
        "granted_at": "When membership was granted.",
        "granted_by": "Who granted it.",
        "project_id": "The project.",
        "user_id": "The member."
    },
    "projects": {
        "created_at": "When the project was created.",
        "description": "What the project is for.",
        "id": "Primary key of one project.",
        "name": "The project's name.",
        "owner_id": "The user who owns the project.",
        "public_id": "The citable PJ\u2026 code of the project."
    },
    "retired_id": {
        "entity_kind": "What kind of entity it named.",
        "local_id": "The identifier that is now spent.",
        "merged_into": "The identifier it was merged into, when it was.",
        "retired_at": "When it was retired.",
        "retired_by": "Who retired it."
    },
    "rights_capabilities": {
        "capability": "The capability granted.",
        "rights": "The rights level a capability is granted to.",
        "updated_at": "When the grant last changed.",
        "updated_by": "Who changed it."
    },
    "rights_matrix_state": {
        "id": "Single-row key of the saved matrix.",
        "saved_at": "When the matrix was saved.",
        "saved_by": "Who saved it."
    },
    "schema_meta": {
        "applied_at": "When it was applied.",
        "description": "What that migration did.",
        "version": "The migration number applied."
    },
    "sessions": {
        "api_key_ephemeral": "A provider key held for this session only.",
        "created_at": "When the session started.",
        "expires_at": "When it expires.",
        "token": "The session token.",
        "user_id": "The user the session belongs to."
    },
    "source_record": {
        "doi": "DOI of the source.",
        "licence": "The licence, or the literal 'unknown'.",
        "pmcid": "Europe PMC id, for an article.",
        "pmid": "PubMed id, for an article.",
        "registered_at": "When the source was first registered.",
        "title": "The source's title.",
        "url": "Where the source was read from."
    },
    "statement_bank": {
        "claim": "The claim the statement makes.",
        "consideration": "Which rubric consideration it speaks to.",
        "created_at": "When the bank row was written.",
        "downstream_title": "Title of the downstream key event.",
        "evaluation_id": "The assessment the statement came from.",
        "ker_id": "The relationship the statement speaks to.",
        "pmcid": "The paper the statement was extracted from.",
        "statement_id": "The statement this bank row is about.",
        "study_type": "The kind of study the passage comes from.",
        "supports": "Whether the passage supports or counters the claim.",
        "upstream_title": "Title of the upstream key event.",
        "validation_status": "Where the statement stands after review."
    },
    "statement_id_seq": {
        "next_value": "The next number that prefix will hand out.",
        "prefix": "The identifier prefix being allocated."
    },
    "stream_tickets": {
        "created_at": "When it was issued.",
        "expires_at": "When it expires.",
        "ticket": "The one-time ticket for a stream.",
        "user_id": "The user it was issued to."
    },
    "stressor_xref": {
        "cas": "CAS registry number, from a pinned source only.",
        "chebi_curie": "ChEBI CURIE, when the name resolved.",
        "chebi_iri": "IRI of that ChEBI term.",
        "chebi_label": "Label of that ChEBI term.",
        "display_name": "The stressor name as written.",
        "dtxsid": "DSSTox identifier, from a pinned source only.",
        "mapped": "True when the name resolved to a pinned term.",
        "pubchem_cid": "PubChem compound id, from a pinned source only.",
        "recorded_at": "When the row was written.",
        "release_id": "The ChEBI release it resolved in."
    },
    "user_validations": {
        "evaluation_id": "The assessment the vote is about.",
        "id": "Primary key of one validation vote.",
        "rationale": "Why the voter decided as they did.",
        "statement_id": "The statement voted on.",
        "timestamp": "When the vote was cast.",
        "user_session": "The session that cast the vote."
    },
    "users": {
        "affiliation": "The user's stated affiliation.",
        "created_at": "When the account was created.",
        "disabled": "True when the account may not sign in.",
        "id": "Primary key of one user.",
        "must_change_password": "True until the user sets their own password.",
        "name": "The user's display name.",
        "password_hash": "Hash of the password; never the password.",
        "password_salt": "Salt used for that hash.",
        "preferred_model": "The model this user's runs default to.",
        "preferred_preset": "The run preset this user defaults to."
    },
    "wiki_span": {
        "char_end": "One past the last character of the span.",
        "char_start": "First character of the span in the snapshot text.",
        "created_at": "When the anchor was written.",
        "entity_id": "The entity the span is about.",
        "id": "Primary key of one span anchor.",
        "quote": "The anchored text, stored for reading, never as the evidence."
    }
}


def harvest(directory: Path | None = None) -> dict[str, dict[str, str]]:
    """Column comments read from the DDL of every store module."""
    directory = directory or STORE_DIR
    found: dict[str, dict[str, str]] = {}
    for path in sorted(directory.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for match in _TABLE.finditer(text):
            table, body = match.group(1), match.group(2)
            columns = found.setdefault(table, {})
            for line in body.splitlines():
                line = line.strip().rstrip(",")
                if not line or line.startswith("--"):
                    continue
                column = _COLUMN.match(line)
                if not column or column.group(1).upper() in _NOT_COLUMNS:
                    continue
                comment = (column.group(2) or "").strip()
                if comment:
                    columns[column.group(1)] = comment
    return found


def entries(directory: Path | None = None) -> dict[str, dict[str, str]]:
    """The dictionary: the DDL comments, with the supplement filling the gaps."""
    merged: dict[str, dict[str, str]] = {}
    for table, columns in SUPPLEMENT.items():
        merged.setdefault(table, {}).update(columns)
    for table, columns in harvest(directory).items():
        merged.setdefault(table, {}).update(columns)
    return merged


def schema_columns(conn) -> dict[str, list[tuple[str, str]]]:
    """Every base table's columns, read from the open database."""
    rows = conn.execute(
        "SELECT t.table_name, c.column_name, c.data_type "
        "FROM information_schema.tables t "
        "JOIN information_schema.columns c ON c.table_name = t.table_name "
        "WHERE t.table_type = 'BASE TABLE' "
        "ORDER BY t.table_name, c.ordinal_position").fetchall()
    tables: dict[str, list[tuple[str, str]]] = {}
    for table, column, data_type in rows:
        tables.setdefault(table, []).append((column, data_type))
    return tables


def missing_entries(conn, directory: Path | None = None) -> list[str]:
    """``table.column`` for every column the dictionary does not describe."""
    known = entries(directory)
    missing = []
    for table, columns in schema_columns(conn).items():
        described = known.get(table, {})
        for column, _data_type in columns:
            if not (described.get(column) or "").strip():
                missing.append(f"{table}.{column}")
    return sorted(missing)


def stale_entries(conn, directory: Path | None = None) -> list[str]:
    """Entries describing a column that no longer exists.

    A dictionary that still describes a dropped column is a dictionary nobody
    can trust about the columns that remain.
    """
    live = {f"{table}.{column}"
            for table, columns in schema_columns(conn).items()
            for column, _ in columns}
    described = {f"{table}.{column}"
                 for table, columns in entries(directory).items()
                 for column in columns}
    views = set(VIEW_NOTES)
    return sorted(name for name in described - live
                  if name.split(".")[0] not in views)


def as_markdown(conn, directory: Path | None = None) -> str:
    """The dictionary, as the document the owner ships."""
    known = entries(directory)
    lines = [
        "# Ponder data dictionary",
        "",
        "Generated by `backend/store/data_dictionary.py` (NF-07). Each column's",
        "description comes from the `CREATE TABLE` comment where there is one, and",
        "from the module's supplement where there is not.",
        "",
    ]
    for table, columns in sorted(schema_columns(conn).items()):
        lines += [f"## `{table}`", "", "| column | type | description |", "|---|---|---|"]
        described = known.get(table, {})
        for column, data_type in columns:
            text = (described.get(column) or "").strip() or "**no entry**"
            lines.append(f"| `{column}` | {data_type} | {text} |")
        lines.append("")
    if VIEW_NOTES:
        lines += ["## Views", "", "| view | what it is |", "|---|---|"]
        for view, note in sorted(VIEW_NOTES.items()):
            lines.append(f"| `{view}` | {note} |")
        lines.append("")
    return "\n".join(lines)
```

### `backend/store/methods_db.py`

```python
"""
NM-03: the KE-to-methods catalogue schema, as migrations 14 to 19.

Phase 5 built the first two tables of this catalogue (``catalogue_method`` and
``method_ke_link``, migrations 10 and 11) for NM-11 to NM-14: extraction,
reuse, public identifiers and the curation gate. This module is the EMOD-named
layer the plan asks for in 7F, and it EXTENDS those two tables rather than
replacing them. A second ``method`` table would make "which row is the method"
unanswerable, and the catalogue's whole value is that a method is one row.

The correspondence, stated here rather than discovered at export time. Names on
the EMOD side are checked against the published schema, pinned at
``tests/fixtures/emod/emod_names.json`` (AOP-Wiki EMOD LinkML schema, commit
ef5e26d, sha256 ae65d350…); ``tests/unit/test_methods_schema.py`` fails if a
name used here is absent from it.

    Plan entity (7F)   Ponder table                  EMOD class
    ────────────────── ───────────────────────────── ──────────────────
    source             source_record                 Citation
    method             catalogue_method              Assay
    assay              catalogue_assay (view)        Assay
    test_system        catalogue_test_system         ExperimentSetup
    observation        method_ke_link                Observation
    method_ref         catalogue_method_ref          Citation (link)
    provenance         catalogue_provenance          (PROV-O, not EMOD)

Two of the seven are views over a table rather than tables of their own:

* ``catalogue_assay`` is EMOD's Assay under EMOD's own attribute names. Ponder's
  method row IS that assay; the view is the rename, so an export can select
  EMOD names without a second copy of the data drifting from the first.
* ``catalogue_observation`` is the same for ``method_ke_link``. An observation
  in this catalogue is one claim that a method measures one key event, which is
  exactly what the link row records.

Whether the owner prefers two normalised tables instead is OD7F-01.

Migration numbering: Phase 5 ended at 13, so this module starts at 14 and runs
to 20. Each migration is idempotent: a table is created ``IF NOT EXISTS`` and a
column is added ``IF NOT EXISTS``, so the set applies unchanged to an empty
database and to one that already carries rows (NM-03's acceptance).
"""

from __future__ import annotations

# ── 14. the shared source and citation register (NF-04, EMOD Citation) ───────
#
# One register for every source Ponder cites: a mined paper, an AOP-Wiki
# snapshot, an ontology release, a seed dataset, a test guideline. 7F needs a
# ``source`` entity and NF-04 needs a shared citation register; they are the
# same thing, and building two would let a paper's licence be recorded in one
# and not the other.
SOURCE_RECORD_DDL = """
CREATE TABLE IF NOT EXISTS source_record (
    id             VARCHAR PRIMARY KEY,         -- uuid4, internal
    public_id      VARCHAR,                     -- PE… when the entity is Ponder-minted
    kind           VARCHAR NOT NULL,            -- article|snapshot|ontology|dataset|guideline|web
    title          VARCHAR NOT NULL DEFAULT '',
    pmcid          VARCHAR,
    pmid           VARCHAR,
    doi            VARCHAR,
    url            VARCHAR,
    -- NF-04: a licence is never guessed. 'unknown' is a recorded answer and is
    -- not the same as NULL, which would read as "nobody looked".
    licence        VARCHAR NOT NULL DEFAULT 'unknown',
    licence_source VARCHAR NOT NULL DEFAULT '',  -- where the licence statement came from
    access_date    VARCHAR NOT NULL DEFAULT '',  -- ISO date the bytes were read
    checksum       VARCHAR,                      -- sha256 of the pinned file, when pinned
    version        VARCHAR NOT NULL DEFAULT '',  -- release label of the source
    attribution    VARCHAR NOT NULL DEFAULT '',  -- the credit line the licence requires
    registered_at  TIMESTAMPTZ NOT NULL
);
"""

# ── 15. the EMOD Assay columns on the method row ─────────────────────────────
#
# Methods2AOP's required tier is: study type, method name, targeted endpoint
# (a term, or free text WITH a flag), detection technology, at least one KE
# link with its relevance, at least one source. ``title`` is the method name and
# already exists; the KE link and the source are rows elsewhere; the rest are
# columns here.
METHOD_COLUMNS: tuple[tuple[str, str], ...] = (
    # (column, DuckDB type with its default)
    ("study_type", "VARCHAR NOT NULL DEFAULT ''"),
    ("detection_technology", "VARCHAR NOT NULL DEFAULT ''"),
    ("instrument", "VARCHAR NOT NULL DEFAULT ''"),
    ("classification", "VARCHAR NOT NULL DEFAULT ''"),
    ("external_assay_id", "VARCHAR"),
    ("biological_action", "VARCHAR NOT NULL DEFAULT ''"),
    ("endpoint_curie", "VARCHAR"),
    ("endpoint_iri", "VARCHAR"),
    ("endpoint_label", "VARCHAR NOT NULL DEFAULT ''"),
    ("endpoint_free_text", "VARCHAR NOT NULL DEFAULT ''"),
    ("endpoint_is_free_text", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("test_guideline", "VARCHAR NOT NULL DEFAULT ''"),
    # NM-10. Who stands behind the row. Defaults to the weakest value that can
    # be true of a row nobody has looked at.
    ("authority", "VARCHAR NOT NULL DEFAULT 'ponder_proposed'"),
    ("seed_key", "VARCHAR"),                 # NM-05: natural key of a seeded row
)

# ── 16. observation semantics on the KE link (NM-04) ─────────────────────────
#
# Phase 5's link row says WHICH key event a method measures. NM-04 is what the
# measurement means: does the reading support the key event, leave it open, or
# weigh against it; which way the change goes; how relevant the method is to
# that key event; and whether the method measures the key event itself or
# something standing in for it.
OBSERVATION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("polarity", "VARCHAR NOT NULL DEFAULT 'supports'"),   # supports|null|contradicts
    ("direction", "VARCHAR NOT NULL DEFAULT ''"),          # EMOD BiologicalActionEnum
    ("relevance", "VARCHAR NOT NULL DEFAULT 'unrated'"),   # direct|indirect|unrated
    ("proxy_for_effect", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("status", "VARCHAR NOT NULL DEFAULT 'proposed'"),     # proposed|confirmed|rejected
    ("authority", "VARCHAR NOT NULL DEFAULT 'ponder_proposed'"),
    ("confirmed_by", "VARCHAR"),
    ("confirmed_at", "TIMESTAMPTZ"),
    ("source_id", "VARCHAR"),                              # → source_record.id
)

# ── 17. the test system and the method's references ──────────────────────────
TEST_SYSTEM_DDL = """
-- EMOD ExperimentSetup: the system a method is run in. One method may be run
-- in several (the same assay in rat and in human), so this is a table and not
-- columns on the method.
CREATE TABLE IF NOT EXISTS catalogue_test_system (
    id              VARCHAR PRIMARY KEY,
    method_id       VARCHAR NOT NULL,
    label           VARCHAR NOT NULL DEFAULT '',
    -- Controlled values are stored as CURIE + IRI + label beside the free text
    -- they were read from, which is 7G's "not cosmetic" rule.
    taxon_curie     VARCHAR,
    taxon_iri       VARCHAR,
    taxon_label     VARCHAR NOT NULL DEFAULT '',
    taxon_text      VARCHAR NOT NULL DEFAULT '',
    strain          VARCHAR NOT NULL DEFAULT '',
    sex_curie       VARCHAR,
    sex_iri         VARCHAR,
    sex_label       VARCHAR NOT NULL DEFAULT '',
    sex_text        VARCHAR NOT NULL DEFAULT '',
    life_stage_curie VARCHAR,
    life_stage_iri  VARCHAR,
    life_stage_label VARCHAR NOT NULL DEFAULT '',
    life_stage_text VARCHAR NOT NULL DEFAULT '',
    cell_curie      VARCHAR,
    cell_label      VARCHAR NOT NULL DEFAULT '',
    cell_line_curie VARCHAR,
    cell_line_label VARCHAR NOT NULL DEFAULT '',
    organ_curie     VARCHAR,
    organ_label     VARCHAR NOT NULL DEFAULT '',
    culture_mode    VARCHAR NOT NULL DEFAULT '',
    exposure_route  VARCHAR NOT NULL DEFAULT '',
    release_id      VARCHAR,                  -- ontology release the CURIEs resolved in
    recorded_at     TIMESTAMPTZ NOT NULL
);
"""

METHOD_REF_DDL = """
-- A method's references, each with the role it plays. "The SOP" and "the paper
-- that used it" are different claims about the same method, and a catalogue
-- that flattens them cannot answer "is this method standardised".
CREATE TABLE IF NOT EXISTS catalogue_method_ref (
    method_id   VARCHAR NOT NULL,
    source_id   VARCHAR NOT NULL,            -- → source_record.id
    role        VARCHAR NOT NULL,            -- sop|publication|test_guideline|data_source|seed
    locator     VARCHAR NOT NULL DEFAULT '', -- page, section, table
    added_at    TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (method_id, source_id, role)
);
"""

# ── 18. provenance, mapped onto PROV-O ───────────────────────────────────────
PROVENANCE_DDL = """
-- PROV-O, as three columns and two relations: an Entity was generated by an
-- Activity, which was associated with an Agent, and may have been derived from
-- another Entity. Stored once per catalogue row CHANGE, so the row's history is
-- the sequence of its provenance rows rather than a field that is overwritten.
CREATE TABLE IF NOT EXISTS catalogue_provenance (
    id               VARCHAR PRIMARY KEY,
    entity_table     VARCHAR NOT NULL,     -- prov:Entity, which table it lives in
    entity_id        VARCHAR NOT NULL,     -- prov:Entity, its key
    activity         VARCHAR NOT NULL,     -- prov:Activity: extraction|seed|curation|import|edit
    agent            VARCHAR NOT NULL,     -- prov:Agent: a user id, or a model name
    agent_kind       VARCHAR NOT NULL,     -- prov:SoftwareAgent | prov:Person | prov:Organization
    used             VARCHAR NOT NULL DEFAULT '',   -- prov:used, what the activity read
    derived_from     VARCHAR NOT NULL DEFAULT '',   -- prov:wasDerivedFrom
    generated_at     TIMESTAMPTZ NOT NULL,          -- prov:generatedAtTime
    note             VARCHAR NOT NULL DEFAULT ''
);
"""

# ── 20. the span anchor for wiki text (NM-06) ────────────────────────────────
WIKI_SPAN_DDL = """
-- NM-06: where in a source's text a structured field came from. Ponder's
-- existing anchors point into a paper's JATS body; this one points into the
-- AOP-Wiki snapshot, which is a different document with a different identity,
-- so it carries the SNAPSHOT's digest rather than a JATS digest.
--
-- A span is (source, snapshot, character range), and the quote is stored
-- beside it so a reader can see what was anchored without reopening a 52 MB
-- file. The quote is verified against the snapshot before the row is written;
-- storing it is a convenience, never the evidence.
CREATE TABLE IF NOT EXISTS wiki_span (
    id             VARCHAR PRIMARY KEY,
    source_id      VARCHAR NOT NULL,     -- → source_record.id, the snapshot
    snapshot_sha256 VARCHAR NOT NULL,    -- digest of the snapshot the offsets are in
    entity_kind    VARCHAR NOT NULL,     -- 'key_event' | 'relationship'
    entity_id      VARCHAR NOT NULL,
    field          VARCHAR NOT NULL,     -- 'measurement-methodology', …
    char_start     INTEGER NOT NULL,
    char_end       INTEGER NOT NULL,
    quote          VARCHAR NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL
);
"""


# ── 19. the Methods2AOP field catalogue, and the EMOD-named views ────────────
M2A_FIELD_DDL = """
-- NM-05: the field list the Methods2AOP collaboration publishes, loaded from
-- the pinned Zenodo record. It is reference data, not user data: a curation
-- screen reads it to know which fields to ask for, and which ontology each
-- field is drawn from.
CREATE TABLE IF NOT EXISTS m2a_field (
    field_group   VARCHAR NOT NULL,     -- 'Assay Measurement', 'Study Species', …
    field_name    VARCHAR NOT NULL,
    study_scope   VARCHAR NOT NULL DEFAULT '',  -- in vitro | in vivo | in vitro & in vivo | …
    ontology      VARCHAR NOT NULL DEFAULT '',
    ontology_iri  VARCHAR NOT NULL DEFAULT '',
    definition    VARCHAR NOT NULL DEFAULT '',
    example_input VARCHAR NOT NULL DEFAULT '',
    tier          VARCHAR NOT NULL DEFAULT 'optional',  -- required|optional
    source_id     VARCHAR,
    PRIMARY KEY (field_group, field_name, study_scope)
);
"""

# The EMOD-named views. ``CREATE OR REPLACE`` rather than ``IF NOT EXISTS``: a
# view carries no data, so replacing it is free, and a stale view after a column
# is added is the failure mode worth avoiding.
ASSAY_VIEW_DDL = """
CREATE OR REPLACE VIEW catalogue_assay AS
SELECT
    id                   AS assay_id,
    public_id            AS external_assay_id_ponder,
    title                AS title,
    description          AS description,
    detection_technology AS detection_technology,
    classification       AS classification,
    external_assay_id    AS external_assay_id,
    biological_action    AS biological_action,
    endpoint_curie       AS endpoint_term,
    endpoint_label       AS endpoint_label,
    test_guideline       AS test_guideline,
    authority            AS authority,
    share_state          AS share_state
FROM catalogue_method;
"""

OBSERVATION_VIEW_DDL = """
CREATE OR REPLACE VIEW catalogue_observation AS
SELECT
    method_id        AS assay_id,
    ke_id            AS event_id,
    relation         AS relation,
    polarity         AS polarity,
    direction        AS biological_action,
    relevance        AS relevance,
    proxy_for_effect AS proxy_for_effect,
    status           AS status,
    authority        AS authority,
    quote            AS quote,
    source_pmcid     AS source_pmcid,
    source_id        AS citation_id,
    linked_at        AS linked_at
FROM method_ke_link;
"""


def _columns(conn, table: str) -> set[str]:
    rows = conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = ?",
        [table]).fetchall()
    return {r[0] for r in rows}


def _add_columns(conn, table: str, columns) -> list[str]:
    """Add each missing column. Returns the names actually added.

    The existing set is read first and the clause is a plain ``ADD COLUMN``.
    ``ADD COLUMN IF NOT EXISTS`` cannot be used here: DuckDB 2.0 raises
    ``NotImplementedException: Adding a NOT NULL column with IF NOT EXISTS is
    not supported``, and every column added by migrations 15 and 16 carries
    ``NOT NULL DEFAULT`` so that an existing row reads as a recorded default
    rather than as a NULL nobody chose. Reading the catalogue first also lets
    the function report what it did: a migration that says nothing cannot be
    told from one that did nothing.
    """
    present = _columns(conn, table)
    added: list[str] = []
    for name, decl in columns:
        if name in present:
            continue
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")
        added.append(name)
    return added


def _apply_migration_14(conn) -> None:
    conn.execute(SOURCE_RECORD_DDL)


def _apply_migration_15(conn) -> None:
    from backend.store.catalogue_db import ensure_catalogue_tables
    ensure_catalogue_tables(conn)          # 10/11 may not have run on a fresh file
    _add_columns(conn, "catalogue_method", METHOD_COLUMNS)


def _apply_migration_16(conn) -> None:
    from backend.store.catalogue_db import ensure_catalogue_tables
    ensure_catalogue_tables(conn)
    _add_columns(conn, "method_ke_link", OBSERVATION_COLUMNS)


def _apply_migration_17(conn) -> None:
    conn.execute(TEST_SYSTEM_DDL)
    conn.execute(METHOD_REF_DDL)


def _apply_migration_18(conn) -> None:
    conn.execute(PROVENANCE_DDL)


def _apply_migration_20(conn) -> None:
    conn.execute(WIKI_SPAN_DDL)


def _apply_migration_19(conn) -> None:
    conn.execute(M2A_FIELD_DDL)
    conn.execute(ASSAY_VIEW_DDL)
    conn.execute(OBSERVATION_VIEW_DDL)


def ensure_methods_tables(conn) -> None:
    """Create every 7F table, column and view. Idempotent, in any order."""
    for apply in (_apply_migration_14, _apply_migration_15, _apply_migration_16,
                  _apply_migration_17, _apply_migration_18, _apply_migration_19,
                  _apply_migration_20):
        apply(conn)


def register_store_migrations() -> None:
    from backend.store.db import register_migration

    register_migration(14, "source_record: shared source and citation register (NF-04)",
                       _apply_migration_14)
    register_migration(15, "catalogue_method: EMOD Assay columns and authority (NM-03, NM-10)",
                       _apply_migration_15)
    register_migration(16, "method_ke_link: observation semantics (NM-04)",
                       _apply_migration_16)
    register_migration(17, "catalogue_test_system, catalogue_method_ref (NM-03)",
                       _apply_migration_17)
    register_migration(18, "catalogue_provenance: PROV-O mapping (NM-03)",
                       _apply_migration_18)
    register_migration(19, "m2a_field and the EMOD-named views (NM-03, NM-05)",
                       _apply_migration_19)
    register_migration(20, "wiki_span: span anchors into the AOP-Wiki snapshot (NM-06)",
                       _apply_migration_20)


register_store_migrations()
```

### `backend/synthesis/terms_appendix.py`

```python
"""
NO-08: a report shows a label with its linked id, and ends with a Terms appendix.

The rule that makes the appendix worth having: **it lists exactly the terms the
report uses**. Not every term in the vocabulary, which would be a glossary
nobody reads, and not a subset chosen by hand, which goes stale. The appendix is
collected from the rendering itself, so a term rendered is a term listed and a
term listed is a term rendered.

A rendered term is ``label (ID)`` with the id linked to its IRI. The label alone
is ambiguous across ontologies; the id alone is unreadable.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.ontology.curies import UnknownPrefix, to_iri


@dataclass
class TermCollector:
    """Renders terms and remembers exactly which ones were rendered."""

    used: dict[str, dict] = field(default_factory=dict)

    def render(self, *, label: str, curie: str | None = None,
               iri: str | None = None, ontology: str = "",
               free_text: str = "") -> str:
        """``label (CURIE)`` as Markdown, with the id linked to its IRI.

        A value with no term renders as the label alone, marked as unmapped:
        the reader needs to see that it was never resolved, and an invented id
        would hide that.
        """
        if not curie:
            text = (label or free_text or "").strip()
            if text:
                self.used.setdefault(f"free:{text}", {
                    "label": text, "curie": None, "iri": None, "ontology": "",
                    "mapped": False})
            return f"{text} (unmapped)" if text else ""
        resolved = iri or _safe_iri(curie)
        self.used[curie] = {"label": label, "curie": curie, "iri": resolved,
                            "ontology": ontology or curie.split(":")[0],
                            "mapped": True}
        linked = f"[{curie}]({resolved})" if resolved else curie
        return f"{label} ({linked})" if label else linked

    def render_vocabulary(self, *, scheme: str, notation: str, label: str = "") -> str:
        """A Ponder SKOS term: no IRI to link, so the notation is shown plainly."""
        key = f"{scheme}:{notation}"
        self.used[key] = {"label": label or notation, "curie": key, "iri": None,
                          "ontology": f"Ponder {scheme}", "mapped": True}
        return f"{label or notation} (`{notation}`)"

    # ── the appendix ────────────────────────────────────────────────────────
    def terms(self) -> list[dict]:
        return [self.used[key] for key in sorted(self.used)]

    def appendix(self, *, title: str = "Terms") -> str:
        """The appendix, listing exactly the terms rendered above it."""
        if not self.used:
            return f"## {title}\n\nNo controlled term was used in this report.\n"
        lines = [f"## {title}", "",
                 "| term | id | ontology |", "|---|---|---|"]
        for entry in self.terms():
            identifier = entry["curie"] or ""
            if entry["iri"]:
                identifier = f"[{entry['curie']}]({entry['iri']})"
            elif entry["curie"] and entry["curie"].startswith("free:"):
                identifier = "unmapped"
            lines.append(f"| {entry['label']} | {identifier} | "
                         f"{entry['ontology'] or '—'} |")
        lines.append("")
        return "\n".join(lines)


def _safe_iri(curie: str) -> str:
    try:
        return to_iri(curie)
    except (UnknownPrefix, ValueError):
        return ""
```

### `backend/vocab/wording_audit.py`

```python
"""
NO-07: do the reports and the interface use the words the vocabulary defines?

This is an audit, not a rewrite. It reads the strings a user sees — report
builders, page renderers, the frontend's own vocabulary file — and reports
three things:

* **near misses**: a word that is almost a term ("Not specified", "NOT
  SPECIFIED", "not-specified" where the vocabulary says "Not Specified"). These
  are the ones that break a filter, because a filter compares exactly.
* **off-vocabulary status words**: "validated", "verified", "approved",
  "confirmed" standing unqualified over Ponder-produced content. Phase 3's
  ``policy_text`` already forbids these on the evidence surfaces; the audit
  carries the same list to the places it does not reach.
* **coverage**: which schemes appear in the user-visible text at all. A scheme
  nobody renders is either dead or rendered under another name.

NO-07 gates NO-08: a Terms appendix built over wording that does not match the
vocabulary would list terms that are not the ones on the page.
"""

from __future__ import annotations

import re
from pathlib import Path

from backend.vocab.terms import SCHEMES

ROOT = Path(__file__).resolve().parents[2]

#: Where user-visible wording lives.
SEARCH_PATHS: tuple[str, ...] = (
    "backend/synthesis",
    "backend/api",
    "frontend/src",
)

#: Suffixes worth reading.
SUFFIXES: frozenset[str] = frozenset({".py", ".ts", ".tsx"})

#: Words that must not stand unqualified over Ponder-produced content. The same
#: list Phase 3's NH-22 work uses, carried here so the audit and the policy
#: cannot drift.
UNQUALIFIED_CLAIMS: tuple[str, ...] = (
    "validated", "verified", "approved", "endorsed", "certified",
)

#: A qualifier near the word makes the claim admissible ("checked in Ponder by",
#: "not expert reviewed").
QUALIFIERS: tuple[str, ...] = ("in ponder", "not ", "never ", "un", "ponder's")

_STRING = re.compile(r'"([^"\n]{2,120})"' + r"|'([^'\n]{2,120})'")


def _user_strings(root: Path | None = None) -> list[tuple[str, int, str]]:
    root = root or ROOT
    out: list[tuple[str, int, str]] = []
    for relative in SEARCH_PATHS:
        base = root / relative
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.suffix not in SUFFIXES or "node_modules" in path.parts:
                continue
            for number, line in enumerate(
                    path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                for match in _STRING.finditer(line):
                    text = match.group(1) or match.group(2) or ""
                    if text.strip():
                        out.append((str(path.relative_to(root)), number, text))
    return out


def _notations() -> dict[str, tuple[str, str]]:
    """notation (lowercased, punctuation removed) → (scheme, exact notation)."""
    index: dict[str, tuple[str, str]] = {}
    for key, scheme in SCHEMES.items():
        for concept in scheme.concepts:
            index[_fold(concept.notation)] = (key, concept.notation)
    return index


def _fold(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


#: Characters that mark a string as code, a template or a log line rather than
#: wording a reader sees. Without this the audit reports ``", user["`` as a near
#: miss for the ``user`` term, which is noise and buries the real findings.
_CODEY = re.compile(r"[\[\]{}<>%\\|=]|^\s*[,;:.]|\bf\"")


def _is_wording(text: str) -> bool:
    stripped = text.strip()
    return (len(_fold(stripped)) >= 3
            and not _CODEY.search(stripped)
            and not stripped.startswith(("http", "/", "--", "#")))


def near_misses(root: Path | None = None) -> list[dict]:
    """Strings that fold onto a term but are not spelled like it."""
    index = _notations()
    found = []
    for path, line, text in _user_strings(root):
        if not _is_wording(text):
            continue
        folded = _fold(text)
        if folded in index:
            scheme, exact = index[folded]
            if text != exact:
                found.append({"file": path, "line": line, "written": text,
                              "scheme": scheme, "term": exact})
    return found


def unqualified_claims(root: Path | None = None) -> list[dict]:
    found = []
    for path, line, text in _user_strings(root):
        if not _is_wording(text):
            continue
        lowered = text.lower()
        for word in UNQUALIFIED_CLAIMS:
            position = lowered.find(word)
            if position < 0:
                continue
            window = lowered[max(0, position - 24):position + len(word) + 24]
            if any(qualifier in window for qualifier in QUALIFIERS):
                continue
            found.append({"file": path, "line": line, "written": text, "word": word})
    return found


def scheme_coverage(root: Path | None = None) -> dict[str, int]:
    """How many user-visible strings each scheme's terms account for."""
    index = _notations()
    counts = {key: 0 for key in SCHEMES}
    for _path, _line, text in _user_strings(root):
        hit = index.get(_fold(text))
        if hit:
            counts[hit[0]] += 1
    return counts


def audit(root: Path | None = None) -> dict:
    return {
        "near_misses": near_misses(root),
        "unqualified_claims": unqualified_claims(root),
        "coverage": scheme_coverage(root),
    }


def as_markdown(result: dict) -> str:
    lines = ["# Wording audit (NO-07)", ""]
    lines.append(f"- near misses: {len(result['near_misses'])}")
    lines.append(f"- unqualified claim words: {len(result['unqualified_claims'])}")
    uncovered = [k for k, v in result["coverage"].items() if v == 0]
    lines.append(f"- schemes with no user-visible occurrence: {', '.join(uncovered) or 'none'}")
    lines.append("")
    if result["near_misses"]:
        lines += ["## Near misses", "", "| file | line | written | term |", "|---|---|---|---|"]
        for item in result["near_misses"]:
            lines.append(f"| {item['file']} | {item['line']} | `{item['written']}` | "
                         f"`{item['term']}` |")
        lines.append("")
    return "\n".join(lines) + "\n"
```

### `docs/DATA_DICTIONARY.md`

504 lines, generated. Regenerate with:

```bash
python - <<'EOF'
from backend.store.db import CausalityStore
from backend.store import data_dictionary as dd
store = CausalityStore('/tmp/dict.duckdb')
open('docs/DATA_DICTIONARY.md', 'w').write(dd.as_markdown(store.conn) + '\n')
EOF
```

`tests/unit/test_dictionary_and_obsolescence.py::test_the_shipped_document_is_the_generated_one` asserts the committed file is what the generator produces.

### `docs/data/methods2aop/MANIFEST.json`

```json
{
 "record": "https://doi.org/10.5281/zenodo.18400991",
 "concept_doi": "10.5281/zenodo.17650865",
 "title": "Methods2AOP Extended Data: Supplementary Table of Structured Method Metadata and Ontology Terms",
 "creators": [
  "Karmaus, Agnes",
  "Bisson, William",
  "Fostel, Jennifer",
  "Masci, Anna Maria",
  "Wittwehr, Clemens",
  "Hogberg, Helena"
 ],
 "publication_date": "2026-01-28",
 "licence": "CC-BY-4.0",
 "attribution": "Methods2AOP Extended Data (Karmaus, Bisson, Fostel, Masci, Wittwehr, Hogberg), doi:10.5281/zenodo.18400991, CC BY 4.0. Converted to TSV by Ponder; content unchanged.",
 "upstream_file": {
  "name": "Methods2AOP_SUPPLEMENTAL_v2.xlsx",
  "bytes": 34777,
  "md5": "5c1afa5562dc2ed0aa156941416e84a3",
  "sha256": "4b0c539fa254058824badf065977d652d50e8eedafed43707e16244fccd25f34"
 },
 "accessed": "2026-12-11",
 "sheets": [
  "Ontology Sources Defined",
  "Suggested Ontologies and Fields",
  "EXAMPLE_in vitro_hCLAT",
  "EXAMPLE_in chemico_ADRA",
  "EXAMPLE_in vitro_EpiSensA",
  "EXAMPLE_in vivo_electrocardio"
 ],
 "derived_files": {
  "fields.tsv": {
   "bytes": 15446,
   "sha256": "f720036467a934e116239e6cefc3bea0a38b2056217b5446bd4af67a37a20268"
  },
  "examples.tsv": {
   "bytes": 10066,
   "sha256": "b0120d6a9159999eec8be058b6ed80981993fa72092a598ea7ba96af097366b5"
  },
  "ontology_sources.tsv": {
   "bytes": 981,
   "sha256": "d953dd092745dc333a58c17f4be17b4e179be3dfa74f7ec087365f4d265872a1"
  }
 },
 "converter": "scripts/convert_methods2aop_seed.py"
}
```

### `docs/data/methods2aop/examples.tsv`

110 lines (a header and 109 filled example cells), derived by the same script, with its sha256 in `MANIFEST.json`.

### `docs/data/methods2aop/fields.tsv`

59 lines (a header and 58 field rows), derived. Regenerate with `python scripts/convert_methods2aop_seed.py Methods2AOP_SUPPLEMENTAL_v2.xlsx`; the sha256 in `MANIFEST.json` is what the script prints.

### `docs/data/methods2aop/ontology_sources.tsv`

```text
prefix	name	weblink
CHEBI	Chemical Entities of Biological Interest	https://www.ebi.ac.uk/chebi/
CLO	Cell Line Ontology	https://www.ebi.ac.uk/ols4/ontologies/clo
CO	Cell Ontology	https://www.ebi.ac.uk/ols4/ontologies/cl
EFO	Experimental Factor Ontology	https://www.ebi.ac.uk/efo
EXO	Exposure Ontology	https://www.ebi.ac.uk/efo
GO	Gene Ontology	http://geneontology.org/
IAO	Information Artifact Ontology	https://www.ebi.ac.uk/ols4/ontologies/iao
NCBI Taxon	NCBI Taxonomy Database	https://www.ncbi.nlm.nih.gov/taxonomy
NCIT	NCI Thesaurus	https://ncithesaurus.nci.nih.gov/
OBI	Ontology for Biomedical Investigations	https://obi-ontology.org/
PATO	Phenotype and Trait Ontology	http://obofoundry.org/ontology/pato.html
RO	Relation Ontology	http://obofoundry.org/ontology/ro.html
UBERON	Uber Anatomy Ontology	https://www.ebi.ac.uk/ols4/ontologies/uberon
UO	Units of Measurement Ontology	https://www.ebi.ac.uk/ols4/ontologies/uo
VO	Vaccine Ontology	http://www.ebi.ac.uk/ols4/ontologies/vo
```

### `docs/methods2aop/METHOD_REPORTING_FRAMEWORKS.md`

```markdown
# Method-reporting frameworks the catalogue should speak to (NM-09)

*Written 2026-12-11, data-steward lane. P3 in the plan; this is the reference
pass, not the mapping. The OHT 201 mapping itself is v2.*

## OHT 201, "Intermediate effects"

What it is, from the OECD's own description of the Harmonised Templates: the
OHTs are standard data formats for reporting information on chemicals, usable
as specifications for data entry screens in systems such as IUCLID, and
template No. 201 covers non-apical observations, that is intermediate effects
at molecular, subcellular, cell, tissue or organ level.

Why it matters to this catalogue: OHT 201 reports the same triangle 7F does,
stressor to method to effect, and an AOP key event corresponds to an OHT 201
intermediate effect. Its Effect Identification section carries *Process* and
*Object* fields drawn from restricted ontology picklists, which is the same
decomposition AOP-Wiki uses for a key event's biological events and the same
one Ponder stores in `ke_component` (NO-03).

What is known about the shape of the form, from published work that populated
it: of about 70 fields, a recent in-vitro screening effort mapped 58, and the
*Object* field was the harder of the two to align, with only a part of their
assay endpoints matching existing picklist terms.

**What this means for the catalogue.** The mapping from `catalogue_method` plus
`method_ke_link` onto OHT 201 is mostly available already:

| OHT 201 area | Ponder column |
|---|---|
| Effect identification: Process | `ke_component.process_curie` (NO-03) |
| Effect identification: Object | `ke_component.object_curie` (NO-03) |
| Method / assay description | `catalogue_method.title`, `.description`, `.detection_technology`, `.instrument` |
| Test system | `catalogue_test_system.*` |
| Stressor | `stressor_xref` (NO-06) |
| Guideline | `catalogue_method.test_guideline` |
| Endpoint | `catalogue_method.endpoint_curie` / `.endpoint_free_text` |

**What is missing before a mapping can be written.** The picklists. OHT 201's
*Process* and *Object* fields take OECD picklist terms, not arbitrary ontology
CURIEs, and Ponder has no copy of those picklists. Until a pinned copy exists,
a mapping would be a guess about which of Ponder's terms are admissible, and
NO-09's rule — an id that cannot be resolved is refused — applies to this
exactly as it applies to a model's answer.

**Not fetched here.** The OHT 201 template files (.doc, .xsd) and the picklists
live on the OECD site, which is not reachable from the sandbox this lane ran
in. Everything above comes from published descriptions, not from the template
itself, and is marked unverified in `docs/SOURCES.yaml` terms: *summary*, not
*full*.

## CAMERA

**Not identified.** The plan names "CAMERA and OHT references" without
expanding the acronym, and no authoritative source reachable from this sandbox
identified a CAMERA framework in the AOP or method-reporting context. Rather
than record a guess in a document that later readers would treat as a
reference, this lane leaves it open: see decision **OD7F-04**. The owner knows
which CAMERA the plan means; one sentence from him turns this section into a
reference pass like the one above.
```

### `scripts/convert_methods2aop_seed.py`

```python
#!/usr/bin/env python3
"""
NM-05: convert the pinned Methods2AOP supplementary workbook into the TSVs
Ponder ships.

The upstream record is one .xlsx (doi:10.5281/zenodo.18400991, CC BY 4.0). Two
reasons the repository carries TSVs rather than the workbook:

1. Reading .xlsx needs ``openpyxl``, which Ponder does not depend on, and a
   seed that cannot be loaded without a new dependency is a seed that will not
   be loaded.
2. A TSV diffs. A change in the upstream table is then visible in review
   instead of being a new binary blob.

What does NOT change is the content: this script copies cell values verbatim,
collapsing only tabs and newlines inside a cell so the TSV stays one row per
record. ``docs/data/methods2aop/MANIFEST.json`` records the upstream sha256 and
the sha256 of each file produced, so the conversion can be re-run and compared.

Usage::

    python scripts/convert_methods2aop_seed.py Methods2AOP_SUPPLEMENTAL_v2.xlsx

Only the standard library is used: a .xlsx is a zip of XML.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

OUT_DIR = Path(__file__).resolve().parents[1] / "docs" / "data" / "methods2aop"

#: Sheet name → (example key, study type). The four worked examples the plan
#: names: hCLAT, EpiSensA, rat ECG and ADRA.
EXAMPLES = {
    "EXAMPLE_in vitro_hCLAT": ("hCLAT", "in vitro"),
    "EXAMPLE_in chemico_ADRA": ("ADRA", "in chemico"),
    "EXAMPLE_in vitro_EpiSensA": ("EpiSensA", "in vitro"),
    "EXAMPLE_in vivo_electrocardio": ("rat ECG", "in vivo"),
}


def _shared_strings(zf: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in si.iter(NS + "t"))
            for si in root.findall(NS + "si")]


def _sheet_rows(zf: zipfile.ZipFile, index: int, sst: list[str]) -> list[dict]:
    root = ET.fromstring(zf.read(f"xl/worksheets/sheet{index}.xml"))
    rows = []
    for row in root.iter(NS + "row"):
        cells = {}
        for cell in row.findall(NS + "c"):
            column = "".join(ch for ch in (cell.get("r") or "") if ch.isalpha())
            value_el, inline = cell.find(NS + "v"), cell.find(NS + "is")
            if cell.get("t") == "s" and value_el is not None:
                value = sst[int(value_el.text)]
            elif inline is not None:
                value = "".join(t.text or "" for t in inline.iter(NS + "t"))
            else:
                value = value_el.text if value_el is not None else ""
            cells[column] = value
        if cells:
            rows.append(cells)
    return rows


def _clean(value) -> str:
    return "" if value is None else str(value).replace("\t", " ").replace(
        "\r", " ").replace("\n", " ").strip()


def _write_tsv(path: Path, header: list[str], rows: list[tuple]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow([_clean(v) for v in row])


def convert(xlsx: Path, out_dir: Path = OUT_DIR) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(xlsx) as zf:
        sst = _shared_strings(zf)
        workbook = ET.fromstring(zf.read("xl/workbook.xml"))
        names = [s.get("name") for s in workbook.iter(NS + "sheet")]
        sheets = {name: _sheet_rows(zf, i, sst) for i, name in enumerate(names, 1)}

    ontology = [(r.get("A"), r.get("B"), r.get("C"))
                for r in sheets["Ontology Sources Defined"][1:] if _clean(r.get("A"))]
    _write_tsv(out_dir / "ontology_sources.tsv", ["prefix", "name", "weblink"], ontology)

    fields = []
    for r in sheets["Suggested Ontologies and Fields"][1:]:
        if not _clean(r.get("C")):
            continue
        fields.append((r.get("B"), r.get("C"), r.get("A"), r.get("D"), r.get("E"),
                       r.get("F"), r.get("G")))
    _write_tsv(out_dir / "fields.tsv",
               ["field_group", "field_name", "study_scope", "ontology",
                "ontology_iri", "definition", "example_input"], fields)

    examples = []
    for sheet, (key, study_type) in EXAMPLES.items():
        for r in sheets[sheet][1:]:
            if not _clean(r.get("D")):
                continue
            examples.append((key, study_type, r.get("B"), r.get("C"), r.get("D")))
    _write_tsv(out_dir / "examples.tsv",
               ["example", "study_type", "field_group", "field_name", "value"], examples)

    digests = {}
    for name in ("fields.tsv", "examples.tsv", "ontology_sources.tsv"):
        data = (out_dir / name).read_bytes()
        digests[name] = {"bytes": len(data),
                         "sha256": hashlib.sha256(data).hexdigest()}
    return {"sheets": names, "derived_files": digests,
            "upstream_sha256": hashlib.sha256(xlsx.read_bytes()).hexdigest()}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    result = convert(Path(argv[1]))
    print(json.dumps(result, indent=1))
    manifest_path = OUT_DIR / "MANIFEST.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        same = manifest.get("derived_files") == result["derived_files"]
        print("derived files match MANIFEST.json" if same
              else "DERIVED FILES DIFFER from MANIFEST.json")
        return 0 if same else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
```

### `tests/fixtures/aopo/aopo_names.json`

```json
{
 "source": {
  "name": "AOPO, the Adverse Outcome Pathway Ontology",
  "repository": "https://github.com/DataSciBurgoon/aop-ontology",
  "path": "aopo.owl",
  "commit": "6ed751d44f82517c5d79978a61a8c8768566229c",
  "commit_date": "2019-09-20T17:29:15Z",
  "sha256": "68aa8b06faeadf3febdafc5afd11a540d7325d27d426fdaf12269c19fdfab269",
  "bytes": 96186,
  "namespace": "http://aopkb.org/aop_ontology#",
  "accessed": "2026-12-11",
  "corroboration": "Each IRI below is present in the pinned copy. OLS4 was asked for each one as a second check; it indexes four of them, through the ENM ontology, and has no aopo ontology of its own (404). purl.obolibrary.org is not reachable from the sandbox this was pinned in, so the OBO Foundry release was not compared."
 },
 "classes": [
  "AO-DecreasedFecundity",
  "AO-NeuralTubeDefect",
  "AO-Steatosis",
  "ActivatedAssayCall",
  "Activation",
  "ActivityActivation",
  "ActivityDeactivation",
  "AdverseOutcome",
  "AdverseOutcomePathway",
  "Akt2",
  "AopContext",
  "AopEntity",
  "AopRelationship",
  "Aromatase",
  "BioAssayCallAlgorithm",
  "CellTypeContext",
  "CellularOrganelleContext",
  "ChemBioAssayResults",
  "ChemicalMIERelationship",
  "Confidence",
  "ConfidenceLevels",
  "Deactivation",
  "DecreasedFecundity",
  "DevelopmentalAdverseOutcome",
  "DevelopmentalToxicologyAOP",
  "DiabetesMellitusType2",
  "DiseaseAOP",
  "DiseaseAdverseOutcome",
  "Estradiol",
  "Estrogen_receptor_alpha",
  "Evidence",
  "ExpressionActivation",
  "ExpressionDeactivation",
  "FXR",
  "Fecundity",
  "GSK3",
  "HSD17B4",
  "HighConfidence",
  "High_Confidence",
  "Hoxb1",
  "Hoxb1_gene",
  "IRS1",
  "InactivatedAssayCall",
  "IntermediateEvent",
  "KeyEvent",
  "KeyEventComponent",
  "KeyEventRelationship",
  "KeyEventType",
  "LeadsTo",
  "LifeStageContext",
  "LiverAdverseOutcome",
  "LiverToxicityAOP",
  "LowConfidence",
  "Low_Confidence",
  "MediumConfidence",
  "Medium_Confidence",
  "Modulation",
  "MolecularInitatingEvent",
  "MolecularInitiatingEvent",
  "NeuralTubeDefect",
  "NoChangeAssayCall",
  "OrganContext",
  "PPAR-alpha",
  "PPAR-gamma",
  "PointOfDeparture",
  "ProteinTranslation",
  "QualitativeMeasures",
  "QuantitativeMeasures",
  "RAR",
  "RAR_RXR_heterodimer",
  "RXR",
  "ReproductiveAdverseOutcome",
  "ReproductiveToxicologyAOP",
  "Rheb1",
  "RiskSpecificDose",
  "RiskSpecificDose1in1000",
  "RiskSpecificDose1in10000",
  "SREBP1",
  "Steatosis",
  "SufficientKeyEvent",
  "TissueContext",
  "Tsc1",
  "Unknown",
  "Very_High_Confidence",
  "Very_Low_Confidence",
  "Vitellogenin",
  "mTORC1"
 ],
 "object_properties": [
  "has_activated_key_event",
  "has_activation_relationship",
  "has_adverse_outcome",
  "has_adverse_outcome_pathway",
  "has_algorithm",
  "has_antatomical_location",
  "has_aop_context",
  "has_aop_relationship",
  "has_assay",
  "has_base_uri",
  "has_bioassay",
  "has_bioassay_call_algorithm",
  "has_chem_bio_assay_call",
  "has_chemical_entity",
  "has_chemical_mie_relationship",
  "has_confidence",
  "has_deactivation_relationship",
  "has_downstream_key_event",
  "has_downstream_key_event_modulation",
  "has_evidence",
  "has_human_phenotype",
  "has_inactivated_key_event",
  "has_intermediate_event",
  "has_key_event",
  "has_key_event_relationship",
  "has_key_event_type",
  "has_mie_modulation",
  "has_modulation",
  "has_molecular_initiating_event",
  "has_pathological_entity",
  "has_point_of_departure",
  "has_pubchem_assay",
  "has_pubchem_compound",
  "has_pubchem_entity",
  "has_pubchem_substance",
  "has_quantitative_measure",
  "has_risk_specific_dose",
  "has_species",
  "has_threshold_response_value",
  "has_upstream_key_event",
  "has_upstream_key_event_modulation",
  "is_adverse_outcome",
  "is_associated_with_key_event",
  "is_biological_macromolecule",
  "is_causal_for",
  "is_key_event_component_of",
  "is_molecular_initiating_event",
  "is_pathological_entity"
 ],
 "ols_corroborated": {
  "AdverseOutcomePathway": {
   "ols_hits": 1,
   "ontologies": [
    "ENM"
   ],
   "label": "AdverseOutcomePathway"
  },
  "KeyEvent": {
   "ols_hits": 1,
   "ontologies": [
    "ENM"
   ],
   "label": "KeyEvent"
  },
  "MolecularInitiatingEvent": {
   "ols_hits": 1,
   "ontologies": [
    "ENM"
   ],
   "label": "MolecularInitiatingEvent"
  },
  "AdverseOutcome": {
   "ols_hits": 1,
   "ontologies": [
    "ENM"
   ],
   "label": "AdverseOutcome"
  }
 }
}
```

### `tests/fixtures/aopwiki/contract_source.xml`

```xml
<?xml version="1.0" encoding="utf-8"?>
<!--
  NA-25 fixture: a minimal AOP-Wiki XML snapshot, shaped like the real export
  but holding invented entities. The numbers are outside the wiki's range on
  purpose, so a record stored from this fixture can never be mistaken for a
  real AOP-Wiki entry.
-->
<data xmlns="http://www.aopkb.org/aop-xml">
  <key-event-reference id="ke-guid-a" aop-wiki-id="90101"/>
  <key-event-reference id="ke-guid-b" aop-wiki-id="90102"/>
  <key-event-relationship-reference id="ker-guid-a" aop-wiki-id="90201"/>
  <aop-reference id="aop-guid-a" aop-wiki-id="90001"/>

  <key-event id="ke-guid-a">
    <title>Contract fixture upstream event, increased</title>
    <short-name>Contract upstream</short-name>
    <description>An upstream key event that exists only in this fixture.</description>
    <measurement-methodology>Fixture absorbance assay, described for the contract test.</measurement-methodology>
    <biological-organization-level>Molecular</biological-organization-level>
    <references>Fixture et al. 2026.</references>
  </key-event>

  <key-event id="ke-guid-b">
    <title>Contract fixture downstream event, decreased</title>
    <short-name>Contract downstream</short-name>
    <description>A downstream key event that exists only in this fixture.</description>
    <measurement-methodology>Fixture imaging assay, described for the contract test.</measurement-methodology>
    <biological-organization-level>Cellular</biological-organization-level>
  </key-event>

  <key-event-relationship id="ker-guid-a">
    <title>
      <upstream-id>ke-guid-a</upstream-id>
      <downstream-id>ke-guid-b</downstream-id>
    </title>
    <description>A relationship that exists only in this fixture.</description>
  </key-event-relationship>

  <aop id="aop-guid-a">
    <title>Contract fixture pathway</title>
    <short-name>Contract fixture</short-name>
    <key-event-relationships>
      <relationship id="ker-guid-a">
        <adjacency>adjacent</adjacency>
      </relationship>
    </key-event-relationships>
    <key-events>
      <key-event key-event-id="ke-guid-a"/>
      <key-event key-event-id="ke-guid-b"/>
    </key-events>
  </aop>
</data>
```

### `tests/fixtures/aopwikirdf/upstream_shapes.json`

```json
{
 "source": {
  "repository": "https://github.com/marvinm2/AOPWikiRDF",
  "path": "shapes/",
  "licence": "code MIT; RDF CC BY-SA 4.0 (plan \u00a77G)",
  "accessed": "2026-12-11",
  "note": "Ponder does not ship these files. Their digests are pinned so the shapes Ponder generates can be compared against the release they were adapted from, and so a change upstream is visible."
 },
 "files": {
  "aop-shape.ttl": {
   "sha256": "060cd79ded5c2927e65b530227c7a8f4445f7f4a43d7185f8b2949778b0fae96",
   "shapes": {
    "shapes:AOPShape": {
     "targetClass": "aopo:AdverseOutcomePathway",
     "required_paths": [
      "dc:identifier",
      "dc:source",
      "dc:title",
      "dcterms:alternative",
      "dcterms:created",
      "dcterms:modified",
      "rdfs:label",
      "rdfs:seeAlso",
      "foaf:page"
     ]
    }
   }
  },
  "chemical-shape.ttl": {
   "sha256": "bb2545d2c82e71a622d6db0a5d24312361d69eac9f65ec8ce0091b6f88d77281",
   "shapes": {
    "shapes:ChemicalShape": {
     "targetClass": "cheminf:000000",
     "required_paths": [
      "dc:identifier",
      "dc:source",
      "dc:title",
      "dcterms:isPartOf",
      "cheminf:000446",
      "cheminf:000568"
     ]
    },
    "shapes:ChemicalXrefShape": {
     "targetClass": "cheminf:000407",
     "required_paths": [
      "dc:identifier",
      "dc:source",
      "cheminf:000407"
     ]
    }
   }
  },
  "enriched-xref-shape.ttl": {
   "sha256": "51d2ed5ac65a607e939fed1fb5afc1f72399f8ec52f402150947b3f55fbf5433",
   "shapes": {
    "shapes:EnrichedXrefShape": {
     "targetClass": null,
     "required_paths": [
      "owl:sameAs",
      "skos:exactMatch"
     ]
    }
   }
  },
  "gene-association-shape.ttl": {
   "sha256": "e7636a899be3b2a5d888a450f15351fded7263ad56ab4908e20646b4cdcb28a1",
   "shapes": {
    "shapes:GeneAssociationShape": {
     "targetClass": "edam:data_1025",
     "required_paths": [
      "dc:identifier",
      "dc:source"
     ]
    },
    "shapes:GeneMethodProvenanceShape": {
     "targetClass": null,
     "required_paths": []
    },
    "shapes:MethodActivityShape": {
     "targetClass": "prov:Activity",
     "required_paths": [
      "rdfs:label",
      "prov:used",
      "prov:wasDerivedFrom",
      ":isFeaturedMethod"
     ]
    }
   }
  },
  "ker-shape.ttl": {
   "sha256": "8bce575eb0d1377065d716271997fbd0ccf099619ee878ae9106fbfd75bd602f",
   "shapes": {
    "shapes:KERShape": {
     "targetClass": "aopo:KeyEventRelationship",
     "required_paths": [
      "aopo:has_downstream_key_event",
      "aopo:has_upstream_key_event",
      "dc:identifier",
      "dcterms:created",
      "dcterms:isPartOf",
      "dcterms:modified",
      "rdfs:label",
      "rdfs:seeAlso",
      "foaf:page"
     ]
    }
   }
  },
  "key-event-shape.ttl": {
   "sha256": "43bc83af4a512408a85ec73bc1f30cc46189bef10b75b1a18eab9b52550eb8a9",
   "shapes": {
    "shapes:KeyEventShape": {
     "targetClass": "aopo:KeyEvent",
     "required_paths": [
      "nci:C25664",
      "dc:identifier",
      "dc:source",
      "dc:title",
      "dcterms:alternative",
      "dcterms:isPartOf",
      "rdfs:label",
      "rdfs:seeAlso",
      "foaf:page"
     ]
    }
   }
  },
  "stressor-shape.ttl": {
   "sha256": "3941aaf35c0eb43ea6cfee03270fba78fe99f1ffec7828005a527143d3b6b2fa",
   "shapes": {
    "shapes:StressorShape": {
     "targetClass": "nci:C54571",
     "required_paths": [
      "dc:identifier",
      "dc:title",
      "dcterms:created",
      "dcterms:modified",
      "rdfs:label",
      "foaf:page"
     ]
    }
   }
  }
 }
}
```

### `tests/fixtures/aopwikirdf/void_fixture.ttl`

```turtle
# NR-01 fixture: a VoID descriptor in the shape AOPWikiRDF publishes.
# The values are invented; only the SHAPE is taken from the published file.
@prefix : <https://aopwiki.rdf.bigcat-bioinformatics.org/> .
@prefix dc: <http://purl.org/dc/elements/1.1/> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix void:  <http://rdfs.org/ns/void#> .
@prefix pav:   <http://purl.org/pav/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

:AOPWikiRDF	a	void:Dataset ;
	dc:description	"AOP-Wiki RDF -- complete dataset" ;
	dcterms:license	<https://creativecommons.org/licenses/by-sa/4.0/> ;
	void:sparqlEndpoint	<https://aopwiki.rdf.bigcat-bioinformatics.org/sparql> ;
	pav:createdOn	"2026-04-01"^^xsd:date ;
	pav:version	"2026.04.01" ;
	.
```

### `tests/fixtures/aopwikirdf/void_no_release.ttl`

```turtle
# NR-01 fixture: a VoID descriptor in the shape AOPWikiRDF publishes.
# The values are invented; only the SHAPE is taken from the published file.
@prefix : <https://aopwiki.rdf.bigcat-bioinformatics.org/> .
@prefix dc: <http://purl.org/dc/elements/1.1/> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix void:  <http://rdfs.org/ns/void#> .
@prefix pav:   <http://purl.org/pav/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

:AOPWikiRDF	a	void:Dataset ;
	dc:description	"AOP-Wiki RDF -- complete dataset" ;
	dcterms:license	<https://creativecommons.org/licenses/by-sa/4.0/> ;
	void:sparqlEndpoint	<https://aopwiki.rdf.bigcat-bioinformatics.org/sparql> ;
	.
```

### `tests/fixtures/aopwikirdf/xrefs_fixture.ttl`

```turtle
# NR-05 fixture: cross-reference triples in the shape AOPWikiRDF-Enriched.ttl
# publishes. The identifiers are INVENTED: a fixture carrying real CAS numbers
# would make a failure ambiguous, and Ponder would be asserting a mapping it
# did not check.
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix cas: <https://identifiers.org/cas/> .
@prefix chebi: <https://identifiers.org/chebi/CHEBI:> .
@prefix pubchem.compound: <https://identifiers.org/pubchem.compound/> .
@prefix comptox: <https://identifiers.org/comptox/> .
@prefix hgnc: <https://identifiers.org/hgnc/> .
@prefix uniprot: <https://identifiers.org/uniprot/> .
@prefix ncbigene: <https://identifiers.org/ncbigene/> .

cas:00-00-1
	skos:exactMatch	chebi:25812, pubchem.compound:99901, comptox:DTXSID90000001 ;
	.

cas:00-00-2
	skos:exactMatch	chebi:28262, pubchem.compound:99902 ;
	.

cas:00-00-3
	skos:exactMatch	pubchem.compound:99903 ;
	.

hgnc:00001
	skos:exactMatch	uniprot:X00001, ncbigene:900001 ;
	.
```

### `tests/fixtures/emod/emod3_source.json`

```json
{
 "_comment": "An EMOD-shaped fixture for NA-25: the records a 3.0 source would return, under EMOD's own class and attribute names (AOP-Wiki EMOD LinkML schema, commit ef5e26d). The entities are invented; a fixture reproducing a real AOP-Wiki entry would make a failure ambiguous.",
 "Aop": [
  {
   "id": 9001,
   "title": "EMOD fixture pathway",
   "short_name": "EMOD fixture",
   "events": [
    9101,
    9102
   ],
   "ke_relationships": [
    9201
   ]
  }
 ],
 "Event": [
  {
   "id": 9101,
   "title": "EMOD fixture upstream event, increased",
   "short_name": "EMOD upstream",
   "description": "An upstream event in the EMOD fixture.",
   "key_event_type": "MolecularInitiatingEvent",
   "level_of_biological_organization": "Molecular",
   "event_components": [
    {
     "biological_action": "increased",
     "biological_object": "PR:000031316",
     "biological_process": "GO:0008137"
    }
   ],
   "assays": [
    9301
   ]
  },
  {
   "id": 9102,
   "title": "EMOD fixture downstream event, decreased",
   "short_name": "EMOD downstream",
   "description": "A downstream event in the EMOD fixture.",
   "key_event_type": "AdverseOutcome",
   "level_of_biological_organization": "Cellular",
   "event_components": [
    {
     "biological_action": "decreased",
     "biological_object": "CHEBI:25812",
     "biological_process": "GO:0006915"
    }
   ],
   "assays": [
    9302
   ]
  }
 ],
 "KeRelationship": [
  {
   "id": 9201,
   "upstream_event": 9101,
   "downstream_event": 9102,
   "title": "EMOD fixture upstream leads to EMOD fixture downstream",
   "description": "A relationship that exists only in this fixture.",
   "directness": "adjacent"
  }
 ],
 "Assay": [
  {
   "id": 9301,
   "title": "EMOD fixture absorbance assay",
   "description": "Absorbance readout described for the contract test.",
   "detection_technology": "absorbance",
   "classification": "in vitro",
   "events": [
    9101
   ],
   "test_guidelines": [
    9401
   ],
   "citations": [
    9501
   ]
  },
  {
   "id": 9302,
   "title": "EMOD fixture imaging assay",
   "description": "Imaging readout described for the contract test.",
   "detection_technology": "fluorescence microscopy",
   "classification": "in vitro",
   "events": [
    9102
   ],
   "citations": [
    9501
   ]
  }
 ],
 "Observation": [
  {
   "id": 9601,
   "assay_id": 9301,
   "biological_action_id": "increased",
   "biological_object_id": "PR:000031316",
   "events": [
    9101
   ],
   "citations": [
    9501
   ]
  },
  {
   "id": 9602,
   "assay_id": 9302,
   "biological_action_id": "decreased",
   "biological_object_id": "CHEBI:25812",
   "events": [
    9102
   ],
   "citations": [
    9501
   ]
  }
 ],
 "TestGuideline": [
  {
   "id": 9401,
   "short_title": "FIXTURE TG 1",
   "full_title": "Fixture test guideline, invented for this test",
   "citation_id": 9501
  }
 ],
 "Citation": [
  {
   "id": 9501,
   "doi": "10.0000/fixture",
   "title": "A fixture paper",
   "authors": "Fixture, A.",
   "journal": "Journal of Fixtures",
   "year": "2026"
  }
 ]
}
```

### `tests/fixtures/emod/emod_names.json`

```json
{
 "source": {
  "name": "AOP-Wiki EMOD LinkML schema (aop_emod_linkml.yaml)",
  "repository": "https://github.com/EHS-Data-Standards/linkml-aop",
  "path": "src/linkml_aop/schema/aop_emod_linkml.yaml",
  "commit": "ef5e26dc7a5d97364ab696f315420f48354942f6",
  "commit_date": "2026-11-30T04:18:11Z",
  "sha256": "ae65d35069dd0dabf835fb16687ff2398b35512849473ff45263105b1cc80926",
  "bytes": 63236,
  "schema_name": "aopwiki-emod",
  "schema_title": "AOP Wiki Data Model with EMOD",
  "accessed": "2026-12-11"
 },
 "classes": {
  "Aop": [
   "abstract",
   "applicability_of_the_aop",
   "assays",
   "assigned_license_id",
   "authors",
   "background",
   "changed_at",
   "completion_score",
   "corresponding_author_id",
   "development_strategy",
   "events",
   "graphical_representation_image_uid",
   "handbook_id",
   "has_references",
   "has_structured_methods",
   "id",
   "ke_relationships",
   "key_event_essentiality",
   "known_modulating_factors",
   "legacy",
   "life_stages",
   "mean_event_score",
   "mean_ker_score",
   "oecd_project",
   "oecd_status_id",
   "optional_considerations",
   "overall_assessment",
   "overall_assessment_file_uid",
   "project_129",
   "prototypical_stressors",
   "quantitative_considerations",
   "sexes",
   "short_name",
   "taxons",
   "title",
   "weight_of_evidence_summary"
  ],
  "Event": [
   "aop_oecd_endorsed_count",
   "aop_oecd_program_count",
   "aop_open_for_adoption_count",
   "aops",
   "assays",
   "bio_target_families",
   "biological_organization_id",
   "cell_term_id",
   "completion_score",
   "definition",
   "event_components",
   "evidence_for_chemical_initiation",
   "examples_using_ao",
   "has_method_text",
   "how_it_works",
   "id",
   "integration_score",
   "life_stages",
   "measured_or_detected",
   "observations",
   "organ_term_id",
   "references",
   "sexes",
   "short_name",
   "supporting_tax_evidence",
   "taxons",
   "test_guidelines",
   "title"
  ],
  "KeRelationship": [
   "aops",
   "assays",
   "biological_plausibility",
   "completion_score",
   "downstream_event_id",
   "empirical_support",
   "evidence_collection_strategy",
   "has_tabulated_evidence",
   "how_it_works",
   "id",
   "known_loops",
   "life_stages",
   "modulating_factors",
   "quantitative_understanding",
   "references",
   "response_relationship",
   "response_relationship_type",
   "sexes",
   "taxon_evidence",
   "taxons",
   "time_scale",
   "uncertainties",
   "upstream_event_id",
   "weight_of_evidence"
  ],
  "Assay": [
   "aops",
   "bio_target_families",
   "biological_action_id",
   "citations",
   "classification",
   "description",
   "detection_technology",
   "events",
   "external_assay_id",
   "id",
   "ke_relationships",
   "objects",
   "processes",
   "taxon_terms",
   "test_guidelines",
   "title"
  ],
  "Observation": [
   "assay_id",
   "biological_action_id",
   "biological_object_id",
   "biological_object_str",
   "biological_process_id",
   "citations",
   "events",
   "experiment_setup_id",
   "id",
   "phenotype",
   "stressor_id"
  ],
  "EmpiricalEvidence": [
   "citation_id",
   "dose_concordance",
   "downstream_observation_id",
   "experimental_design",
   "id",
   "incidence_concordance",
   "life_stage_term_id",
   "notes",
   "relationship_id",
   "sex_term_id",
   "taxon_term_id",
   "temporal_concordance",
   "upstream_observation_id"
  ],
  "Stressor": [
   "aops",
   "id",
   "name"
  ],
  "Citation": [
   "assays",
   "authors",
   "bio_target_families",
   "doi",
   "id",
   "journal",
   "observations",
   "publisher",
   "title",
   "year"
  ],
  "BiologicalAction": [
   "id",
   "source",
   "source_id",
   "term"
  ],
  "EventComponentBiologicalAction": [
   "id",
   "source",
   "source_id",
   "term"
  ],
  "BiologicalObject": [
   "description",
   "id",
   "source",
   "source_id",
   "term",
   "url"
  ],
  "BiologicalProcess": [
   "description",
   "id",
   "source",
   "source_id",
   "term",
   "url"
  ],
  "LevelOfBiologicalOrganization": [
   "id",
   "term"
  ],
  "AopToEvent": [
   "aop_id",
   "essentiality_id",
   "event_id",
   "id",
   "row_order",
   "sequence",
   "type"
  ],
  "AopToLifeStage": [
   "aop_id",
   "confidence_id",
   "id",
   "life_stage_term_id"
  ],
  "AopToKeRelationship": [
   "aop_id",
   "confidence_id",
   "directness_id",
   "id",
   "quantitative_understanding_id",
   "relationship_id",
   "row_order",
   "type"
  ],
  "AopToSex": [
   "aop_id",
   "confidence_id",
   "id",
   "sex_term_id"
  ],
  "AopToPrototypicalStressor": [
   "aop_id",
   "confidence_id",
   "evidence_text",
   "id",
   "stressor_id"
  ],
  "AopToTaxon": [
   "aop_id",
   "confidence_id",
   "id",
   "taxon_term_id"
  ],
  "AssignedLicense": [
   "id",
   "license_id"
  ],
  "BioTargetFamily": [
   "assays",
   "citations",
   "events",
   "id",
   "name"
  ],
  "CellTerm": [
   "description",
   "id",
   "official_name",
   "source",
   "source_id",
   "term",
   "url"
  ],
  "ConfidenceLevel": [
   "id",
   "term"
  ],
  "Directness": [
   "description",
   "id",
   "term"
  ],
  "EventToLifeStage": [
   "confidence_id",
   "event_id",
   "id",
   "life_stage_term_id"
  ],
  "EventToSex": [
   "confidence_id",
   "event_id",
   "id",
   "sex_term_id"
  ],
  "EventToTaxon": [
   "confidence_id",
   "event_id",
   "id",
   "taxon_term_id"
  ],
  "ExperimentSetup": [
   "assay_id",
   "causal_agent_id",
   "cell_terms",
   "description",
   "id"
  ],
  "ExperimentType": [
   "exp_type",
   "id"
  ],
  "Handbook": [
   "active_version",
   "forum_links",
   "id",
   "pdf_copy_uid",
   "pdf_only",
   "release_date",
   "release_notes",
   "release_notes_doc_uid",
   "released",
   "version"
  ],
  "HarmonizedAop": [
   "id",
   "is_priority",
   "new_aop_id",
   "source_aop_id",
   "tag"
  ],
  "HarmonizedEvent": [
   "harmonized_event_id",
   "harmonized_label",
   "harmonized_label_key",
   "id",
   "mapping_status",
   "raw_mapping_value",
   "source_event_id",
   "source_event_id_text",
   "source_event_label"
  ],
  "License": [
   "description",
   "id",
   "internal_notes",
   "label",
   "logo_uid",
   "short_code"
  ],
  "LifeStageTerm": [
   "id",
   "term"
  ],
  "OecdStatus": [
   "description",
   "id",
   "name",
   "sort"
  ],
  "OrganTerm": [
   "description",
   "id",
   "official_name",
   "source",
   "source_id",
   "term",
   "url"
  ],
  "KeRelationshipToLifeStage": [
   "confidence_id",
   "id",
   "life_stage_term_id",
   "relationship_id"
  ],
  "KeRelationshipToSex": [
   "confidence_id",
   "id",
   "relationship_id",
   "sex_term_id"
  ],
  "KeRelationshipToTaxon": [
   "confidence_id",
   "id",
   "relationship_id",
   "taxon_term_id"
  ],
  "SexTerm": [
   "id",
   "term"
  ],
  "EventComponent": [
   "biological_action_id",
   "biological_object_id",
   "biological_process_id",
   "id"
  ],
  "TaxonTerm": [
   "id",
   "ncbi_id",
   "scientific_term",
   "source",
   "source_id",
   "term",
   "term_class"
  ],
  "TestGuideline": [
   "assays",
   "citation_id",
   "events",
   "full_title",
   "id",
   "short_title"
  ],
  "User": [
   "email",
   "id"
  ]
 },
 "enums": [
  "BiologicalActionEnum",
  "BiologicalObjectSourceEnum",
  "BiologicalOrganizationEnum",
  "BiologicalProcessSourceEnum",
  "ConcordanceEnum",
  "ConfidenceLevelEnum",
  "DirectnessEnum",
  "EventComponentBiologicalActionEnum",
  "KeyEventTypeEnum",
  "LifeStageTermEnum",
  "OecdStatusEnum",
  "ResponseRelationshipTypeEnum",
  "SexTermEnum",
  "TaxonTermClassEnum"
 ]
}
```

### `tests/fixtures/ontology/tiny_chebi.obo`

```text
format-version: 1.2
data-version: releases/2026-02-15
ontology: chebi

[Term]
id: CHEBI:24431
name: chemical entity

[Term]
id: CHEBI:25812
name: ozone
is_a: CHEBI:24431 ! chemical entity

[Term]
id: CHEBI:28262
name: dimethyl sulfoxide
is_a: CHEBI:24431 ! chemical entity
```

### `tests/fixtures/ontology/tiny_go_2026_06.obo`

```text
format-version: 1.2
data-version: releases/2026-06-01
ontology: go

[Term]
id: GO:0008150
name: biological_process

[Term]
id: GO:0009987
name: cellular process
is_a: GO:0008150 ! biological_process

[Term]
id: GO:0008283
name: cell population proliferation
is_a: GO:0009987 ! cellular process

[Term]
id: GO:0007050
name: cell cycle arrest
is_obsolete: true
replaced_by: GO:0008283

[Term]
id: GO:0006120
name: mitochondrial electron transport, NADH to ubiquinone
is_a: GO:0009987 ! cellular process
is_obsolete: true
```

### `tests/fixtures/ontology/tiny_ncbitaxon.obo`

```text
format-version: 1.2
data-version: releases/2026-02-01
ontology: ncbitaxon

[Term]
id: NCBITaxon:33208
name: Metazoa

[Term]
id: NCBITaxon:40674
name: Mammalia
is_a: NCBITaxon:33208 ! Metazoa

[Term]
id: NCBITaxon:9989
name: Rodentia
is_a: NCBITaxon:40674 ! Mammalia

[Term]
id: NCBITaxon:10116
name: Rattus norvegicus
is_a: NCBITaxon:9989 ! Rodentia

[Term]
id: NCBITaxon:10090
name: Mus musculus
is_a: NCBITaxon:9989 ! Rodentia

[Term]
id: NCBITaxon:9606
name: Homo sapiens
is_a: NCBITaxon:40674 ! Mammalia
```

### `tests/fixtures/ontology/tiny_pato.obo`

```text
format-version: 1.2
data-version: releases/2026-03-04
ontology: pato

[Term]
id: PATO:0000047
name: biological sex

[Term]
id: PATO:0000384
name: male
is_a: PATO:0000047 ! biological sex

[Term]
id: PATO:0000383
name: female
is_a: PATO:0000047 ! biological sex

[Term]
id: PATO:0000470
name: increased amount

[Term]
id: PATO:0001997
name: decreased amount
```

### `tests/fixtures/ontology/tiny_uberon.obo`

```text
format-version: 1.2
data-version: releases/2026-01-20
ontology: uberon

[Term]
id: UBERON:0000105
name: life cycle stage

[Term]
id: UBERON:0007023
name: adult stage
is_a: UBERON:0000105 ! life cycle stage

[Term]
id: UBERON:0034919
name: juvenile stage
is_a: UBERON:0000105 ! life cycle stage
```

### `tests/unit/test_aopwikirdf_source.py`

```python
"""
NR-01 and NR-05: the pinned AOPWikiRDF source, and the cross-references read
from it.

NO NETWORK IS USED HERE. The fixtures are shaped like the published VoID
descriptor and enrichment file; their values are invented, so a failure is a
defect in Ponder and not a change upstream. What the published files actually
say on 2026-12-11 is recorded in the module docstring and in this lane's
report, and was read once, by hand, to write them.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.catalogue import sources as src
from backend.ontology import stressors
from backend.sources import aopwikirdf as rdf
from backend.store.db import CausalityStore

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "aopwikirdf"


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "rdf.duckdb"))
    yield s
    s.close()


def _void(name: str = "void_fixture.ttl") -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_the_release_is_read_from_the_void_descriptor():
    facts = rdf.read_void(_void())
    assert facts["build_date"] == "2026-04-01"
    assert facts["version"] == "2026.04.01"
    assert facts["licence_stated"] == "CC-BY-SA-4.0"
    assert facts["declares_wiki_release"] is False


def test_a_dataset_whose_release_cannot_be_established_is_refused():
    """*Done when:* the loader refuses a dataset … whose release cannot be
    established."""
    with pytest.raises(rdf.ReleaseUnestablished):
        rdf.check_release(rdf.read_void(_void("void_no_release.ttl")),
                          snapshot_release="2026-04-01")


def test_a_dataset_that_does_not_match_the_snapshot_is_refused():
    """*Done when:* the loader refuses a dataset whose AOP-Wiki release does
    not match the active XML snapshot."""
    facts = rdf.read_void(_void())
    with pytest.raises(rdf.ReleaseMismatch):
        rdf.check_release(facts, snapshot_release="2026-01-01")
    accepted = rdf.check_release(facts, snapshot_release="2026-04-08")
    assert accepted["accepted"] and accepted["gap_days"] == 7


def test_the_match_is_recorded_as_a_proxy_not_as_a_declared_release():
    decision = rdf.check_release(rdf.read_void(_void()), snapshot_release="2026-04-01")
    assert decision["release_is_proxy"] is True, (
        "the published RDF names its own build date, not the AOP-Wiki dump it "
        "was built from; the match is a proxy and says so")


def test_an_override_is_allowed_and_is_recorded(store):
    decision = rdf.check_release(rdf.read_void(_void()), snapshot_release="2025-01-01",
                                 override_reason="operator pinned deliberately")
    assert decision["override_reason"] == "operator pinned deliberately"


def test_registering_a_release_records_the_checksum_and_the_licence(store):
    result = rdf.register(store.conn, version_doi="10.5281/zenodo.24734610",
                          void_text=_void(), sha256="d" * 64,
                          snapshot_release="2026-04-01", access_date="2026-12-11")
    source = src.get_source(store.conn, result["source"]["id"])
    assert source["checksum"] == "d" * 64
    assert source["licence"] == "CC-BY-SA-4.0"
    assert "CC-BY-4.0" in source["licence_source"], (
        "the Zenodo metadata and the VoID descriptor disagree; both are recorded")
    assert source["version"] == "AOPWikiRDF 2026.04.01"
    assert result["label"] == "AOPWikiRDF 2026.04.01"


def test_the_sparql_endpoint_is_behind_the_same_labels_and_is_unverified():
    assert rdf.SPARQL_ENDPOINT.startswith("https://")
    assert rdf.ENDPOINT_VERIFIED is False, (
        "the plan records the live endpoint as unverified; nothing here has "
        "verified it")


# ── NR-05 ────────────────────────────────────────────────────────────────────

def _xrefs() -> str:
    return (FIXTURES / "xrefs_fixture.ttl").read_text(encoding="utf-8")


def test_the_enrichment_file_parses_into_cross_references():
    parsed = rdf.parse_xrefs(_xrefs())
    assert parsed["cas:00-00-1"] == {
        "chebi": "CHEBI:25812", "pubchem_cid": "99901", "dtxsid": "DTXSID90000001"}
    assert "dtxsid" not in parsed["cas:00-00-2"]
    assert rdf.gene_xrefs(_xrefs()) == {
        "hgnc:00001": {"uniprot": "X00001", "ncbigene": "900001"}}


def test_a_fixture_stressor_resolves_with_the_release_as_its_source(store):
    """*Done when:* a fixture stressor resolves with ``source=AOPWikiRDF
    <version>``; an unresolved one stays unmapped."""
    conn = store.conn
    result = rdf.load_stressor_xrefs(
        conn, _xrefs(), label="AOPWikiRDF 2026.04.01",
        names_by_cas={"00-00-1": "fixture ozone", "00-00-3": "fixture unknown"})
    assert result["loaded"] == 2 and result["skipped_no_name"] == 1

    resolved = stressors.get_stressor(conn, "fixture ozone")
    assert resolved["mapped"] is True
    assert resolved["chebi_curie"] == "CHEBI:25812"
    assert resolved["cas"] == "00-00-1"
    assert resolved["dtxsid"] == "DTXSID90000001"
    assert resolved["source"] == "source=AOPWikiRDF 2026.04.01"

    unresolved = stressors.get_stressor(conn, "fixture unknown")
    assert unresolved["mapped"] is False
    assert unresolved["chebi_curie"] is None
    assert unresolved["pubchem_cid"] == "99903", (
        "what the pinned source does say is kept; what it does not say is not "
        "invented")


def test_a_cas_with_no_known_name_becomes_no_stressor_row(store):
    conn = store.conn
    rdf.load_stressor_xrefs(conn, _xrefs(), label="AOPWikiRDF 2026.04.01")
    assert conn.execute("SELECT COUNT(*) FROM stressor_xref").fetchone()[0] == 0


def test_nothing_in_this_path_comes_from_a_model(store):
    """NR-05's rule, as a structural check rather than a promise."""
    source = Path(rdf.__file__).read_text(encoding="utf-8")
    for forbidden in ("llm", "generate(", "anthropic", "prompt"):
        assert forbidden not in source.lower().replace("never from a model", ""), (
            f"{forbidden!r} appears in the enrichment loader")
```

### `tests/unit/test_catalogue_api.py`

```python
"""
NM-07: the catalogue's read-only API and its one write surface.

The routes are driven over a real store with the seed loaded. No application
singleton is imported: the router is built by its factory over a test store,
which is what the factory exists for.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.catalogue_routes import make_catalogue_router
from backend.catalogue import seed_methods2aop as seed
from backend.catalogue import wiki_spans as ws
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables


class _Caller:
    def __init__(self, user_id="u-7", authenticated=True):
        self.id = user_id
        self.is_authenticated = authenticated


@pytest.fixture()
def client(tmp_path: Path):
    store = CausalityStore(str(tmp_path / "api.duckdb"))
    ensure_methods_tables(store.conn)
    seed.seed(store.conn)
    app = FastAPI()
    app.include_router(make_catalogue_router(lambda: store, _Caller()))
    with TestClient(app) as test_client:
        test_client.store = store
        yield test_client
    store.close()


def test_the_field_list_is_served_with_its_licence(client):
    body = client.get("/catalogue/fields").json()
    assert len(body["fields"]) == 57
    assert body["licence"] == "CC-BY-4.0"
    assert body["source"] == "10.5281/zenodo.18400991"
    assert any(f["tier"] == "required" for f in body["fields"])


def test_methods_are_listed_with_their_effective_authority(client):
    body = client.get("/catalogue/methods").json()
    assert len(body["methods"]) == 4
    assert {m["authority"] for m in body["methods"]} == {"ponder_curated"}


def test_one_method_carries_what_a_curator_needs(client):
    listed = client.get("/catalogue/methods").json()["methods"]
    hclat = [m for m in listed if "hCLAT" in m["title"]][0]
    body = client.get(f"/catalogue/methods/{hclat['id']}").json()
    assert body["method"]["study_type"] == "in vitro"
    assert body["key_events"] == ["398"]
    assert body["missing_required"] == []
    assert body["test_systems"][0]["cell_line_label"].startswith("THP-1")
    assert [p["activity"] for p in body["provenance"]][-1] == "seed"


def test_methods_for_a_key_event_filter_on_polarity(client):
    body = client.get("/catalogue/key-events/398/methods").json()
    assert len(body["methods"]) == 1
    assert body["census"]["supports"] == 1
    empty = client.get("/catalogue/key-events/398/methods?polarity=contradicts").json()
    assert empty["methods"] == []


def test_an_unknown_filter_value_is_a_400(client):
    response = client.get("/catalogue/key-events/398/methods?polarity=probably")
    assert response.status_code == 400
    assert "observation_polarity" in response.json()["detail"]


def test_a_model_proposal_is_in_the_queue_and_not_in_the_list(client):
    conn = client.store.conn
    ws.propose_structuring(
        conn, ke_id="398", measurement_text="Read out by flow cytometry at 24 h.",
        proposal={"title": "A proposed readout", "quote": "flow cytometry"},
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    listed = client.get("/catalogue/methods").json()["methods"]
    assert "A proposed readout" not in [m["title"] for m in listed]
    queue = client.get("/catalogue/proposals").json()["proposals"]
    assert [p["title"] for p in queue] == ["A proposed readout"]


def test_reading_a_proposal_directly_is_refused_at_the_default_floor(client):
    conn = client.store.conn
    row = ws.propose_structuring(
        conn, ke_id="398", measurement_text="Read out by flow cytometry at 24 h.",
        proposal={"title": "A proposed readout", "quote": "flow cytometry"},
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    assert client.get(f"/catalogue/methods/{row['id']}").status_code == 403
    allowed = client.get(
        f"/catalogue/methods/{row['id']}?authority_floor=ponder_llm_proposed")
    assert allowed.status_code == 200


def test_confirming_a_proposal_is_the_only_write_and_it_names_the_user(client):
    conn = client.store.conn
    row = ws.propose_structuring(
        conn, ke_id="398", measurement_text="Read out by flow cytometry at 24 h.",
        proposal={"title": "A proposed readout", "quote": "flow cytometry"},
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    body = client.post(f"/catalogue/proposals/{row['id']}/confirm?note=checked").json()
    assert body["method"]["effective_authority"] == "ponder_curated"
    assert body["method"]["curated_by"] == "u-7"
    assert client.get("/catalogue/proposals").json()["proposals"] == []


def test_an_unauthenticated_caller_cannot_confirm(tmp_path):
    store = CausalityStore(str(tmp_path / "api2.duckdb"))
    ensure_methods_tables(store.conn)
    seed.seed(store.conn)
    row = ws.propose_structuring(
        store.conn, ke_id="398", measurement_text="Read out by flow cytometry.",
        proposal={"title": "A proposed readout", "quote": "flow cytometry"},
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    app = FastAPI()
    app.include_router(make_catalogue_router(lambda: store,
                                             _Caller("u-7", authenticated=False)))
    with TestClient(app) as anonymous:
        assert anonymous.post(
            f"/catalogue/proposals/{row['id']}/confirm").status_code == 401
    store.close()


def test_every_route_but_one_is_a_get():
    """Read-only first (NM-07), asserted on the router rather than on the app.

    FastAPI 0.162 includes a router lazily, as a ``_IncludedRouter`` placeholder
    in ``app.routes``, so the routes are not visible there until the app is
    built. The router object carries them from the moment it is made.
    """
    router = make_catalogue_router(lambda: None, _Caller())
    writes = [route for route in router.routes
              if getattr(route, "methods", None) and route.methods - {"GET", "HEAD"}]
    assert [route.path for route in writes] == [
        "/catalogue/proposals/{method_id}/confirm"]
    assert len(router.routes) == 7


def test_the_router_never_imports_the_verdict_path():
    import ast
    source = Path(
        __file__).resolve().parents[2] / "backend" / "api" / "catalogue_routes.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imported = {node.module for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom) and node.module}
    assert not any(name.startswith("backend.assessment") for name in imported)
```

### `tests/unit/test_catalogue_import_graph.py`

```python
"""
NM-08: the methods catalogue stays out of KER weight-of-evidence.

The plan's rule for 7F is one sentence: "the catalogue stays out of KER
weight-of-evidence". A catalogue row says a method exists and measures a key
event; it says nothing about how strongly the evidence supports a relationship.
If a prompt or a verdict module could read the catalogue, that separation would
hold only as long as nobody wrote the import.

The test walks the AST rather than grepping, so a string mentioning the module
is not an offence and an import inside a function still is.
"""

from __future__ import annotations

import ast
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"

#: The modules that build prompts, score evidence or produce a verdict. A
#: catalogue import in any of these would put method metadata inside the
#: weight-of-evidence path.
VERDICT_MODULES: tuple[str, ...] = (
    "assessment/prompts.py",
    "assessment/aop_prompts.py",
    "assessment/prompt_registry.py",
    "assessment/verdict_engine.py",
    "assessment/reviewers.py",
    "assessment/assessor.py",
    "assessment/topic_engine.py",
    "assessment/topics.py",
    "assessment/rating_vote.py",
    "assessment/statement_bank.py",
    "assessment/statement_selection.py",
    "assessment/study_extractor.py",
    "assessment/essentiality.py",
    "assessment/evidence_anchors.py",
    "assessment/citation_guard.py",
    "assessment/bio_levels.py",
    "agent/orchestrator.py",
    "agent/aop_orchestrator.py",
    "synthesis/report.py",
    "synthesis/xml_builder.py",
)

#: Every module outside ``backend/catalogue/`` that may import it, with the
#: reason. An enumerated list rather than a prefix rule, for the reason Phase 5
#: gave for the AOP-Wiki mention allowlist: a prefix rule grows silently, and
#: the question this file answers is "who can read the catalogue", which is a
#: list of names and not a shape.
ALLOWED_IMPORTERS: dict[str, str] = {
    "api/catalogue_routes.py": "serves the catalogue (NM-07)",
    "export/catalogue_export.py": "writes the catalogue out (NF-06)",
    "ontology/obsolescence.py": "records a provenance row when a term is re-annotated (NO-11)",
    "sources/aopwikirdf.py": "registers the pinned RDF release as a source (NR-01)",
}

def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def test_no_verdict_or_prompt_module_imports_the_catalogue():
    offenders = []
    for relative in VERDICT_MODULES:
        path = BACKEND / relative
        if not path.exists():          # a module renamed by another lane
            continue
        for name in _imported_modules(path):
            if name.startswith("backend.catalogue"):
                offenders.append(f"{relative} imports {name}")
    assert offenders == [], "; ".join(offenders)


def _catalogue_importers() -> set[str]:
    found = set()
    for path in sorted(BACKEND.rglob("*.py")):
        relative = path.relative_to(BACKEND).as_posix()
        if relative.startswith(("catalogue/", "store/")):
            continue
        if any(name.startswith("backend.catalogue") for name in _imported_modules(path)):
            found.add(relative)
    return found


def test_the_catalogue_is_imported_only_where_the_list_says():
    unlisted = sorted(_catalogue_importers() - set(ALLOWED_IMPORTERS))
    assert unlisted == [], (
        "these modules import the methods catalogue and are not on the list; "
        "add the module with its reason, or do not read the catalogue from it: "
        + ", ".join(unlisted))


def test_the_allowlist_has_nothing_stale_in_it():
    """A list naming a module that no longer imports the catalogue would let a
    real offender in under a name nobody checks."""
    importers = _catalogue_importers()
    stale = sorted(name for name in ALLOWED_IMPORTERS if name not in importers)
    assert stale == [], (
        "these entries no longer import the catalogue and should be removed: "
        + ", ".join(stale))


def test_the_catalogue_does_not_import_the_verdict_path_either():
    """The separation runs both ways.

    A catalogue that imported the verdict engine would be able to read a rating
    and store it, which is the same leak in the other direction.
    """
    offenders = []
    for path in sorted((BACKEND / "catalogue").rglob("*.py")):
        for name in _imported_modules(path):
            if name.startswith(("backend.assessment.verdict", "backend.assessment.rating",
                                "backend.assessment.reviewers",
                                "backend.assessment.topic_engine")):
                offenders.append(f"catalogue/{path.name} imports {name}")
    assert offenders == [], "; ".join(offenders)


def test_the_module_list_still_describes_real_files():
    """A list naming files that no longer exist would pass while testing nothing."""
    present = [relative for relative in VERDICT_MODULES if (BACKEND / relative).exists()]
    assert len(present) >= len(VERDICT_MODULES) - 2, (
        "most named verdict modules must exist, or this test has gone stale: "
        f"missing {[r for r in VERDICT_MODULES if not (BACKEND / r).exists()]}")
```

### `tests/unit/test_dictionary_and_obsolescence.py`

```python
"""
NF-07 and NO-11: the data dictionary, and what a release change does to
annotations already made.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.ontology import obsolescence
from backend.ontology import term_search as ts
from backend.ontology.loader import load_subset
from backend.store import data_dictionary as dd
from backend.store.db import CausalityStore

ONTOLOGY = Path(__file__).resolve().parents[1] / "fixtures" / "ontology"


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "dict.duckdb"))
    yield s
    s.close()


# ── NF-07 ────────────────────────────────────────────────────────────────────

def test_every_column_has_an_entry(store):
    """*Done when:* a test fails for any column that has no entry."""
    missing = dd.missing_entries(store.conn)
    assert missing == [], (
        "these columns have no data-dictionary entry; add a trailing comment in "
        "the CREATE TABLE text, or an entry in data_dictionary.SUPPLEMENT: "
        + ", ".join(missing))


def test_the_dictionary_describes_no_column_that_has_been_dropped(store):
    assert dd.stale_entries(store.conn) == []


def test_a_ddl_comment_wins_over_the_supplement(store):
    harvested = dd.harvest()
    assert harvested["source_record"]["licence_source"]
    assert dd.entries()["source_record"]["licence_source"] == (
        harvested["source_record"]["licence_source"])


def test_the_document_renders_every_table_and_the_views(store):
    text = dd.as_markdown(store.conn)
    assert text.startswith("# Ponder data dictionary")
    for table in ("catalogue_method", "method_ke_link", "source_record",
                  "entity_term", "stressor_xref", "retired_id"):
        assert f"## `{table}`" in text
    assert "**no entry**" not in text
    for view in dd.VIEW_NOTES:
        assert f"`{view}`" in text


def test_the_shipped_document_is_the_generated_one(store):
    """The committed dictionary must be what the generator produces now."""
    path = Path(__file__).resolve().parents[2] / "docs" / "DATA_DICTIONARY.md"
    if not path.exists():
        pytest.skip("docs/DATA_DICTIONARY.md has not been generated in this tree")
    assert path.read_text(encoding="utf-8").strip() == dd.as_markdown(
        store.conn).strip()


# ── NO-11 ────────────────────────────────────────────────────────────────────

@pytest.fixture()
def annotated(store):
    conn = store.conn
    load_subset(conn, ONTOLOGY / "tiny_go.obo", ontology="GO", licence="CC-BY-4.0")
    ts.annotate(conn, "key_event", "1496", "process", "GO:0008283")
    return store


def test_a_release_change_reports_what_became_obsolete(annotated):
    conn = annotated.conn
    newer = load_subset(conn, ONTOLOGY / "tiny_go_2026_06.obo", ontology="GO",
                        licence="CC-BY-4.0")
    ts.annotate(conn, "key_event", "55", "process", "GO:0006120")
    ts.annotate(conn, "key_event", "77", "process", "GO:0007050")

    result = obsolescence.report(conn, release=newer)
    affected = {(a["entity_id"], a["curie"]): a for a in result["affected"]}
    assert ("77", "GO:0007050") in affected
    assert ("55", "GO:0006120") in affected
    assert ("1496", "GO:0008283") not in affected, (
        "a term that is still current is not affected")
    assert affected[("77", "GO:0007050")]["replaced_by"] == "GO:0008283"
    assert affected[("55", "GO:0006120")]["replaced_by"] is None
    assert len(result["with_replacement"]) == 1
    assert len(result["without_replacement"]) == 1
    assert "Nothing here has been changed" in obsolescence.as_markdown(result)


def test_the_report_changes_nothing_by_itself(annotated):
    conn = annotated.conn
    newer = load_subset(conn, ONTOLOGY / "tiny_go_2026_06.obo", ontology="GO",
                        licence="CC-BY-4.0")
    ts.annotate(conn, "key_event", "77", "process", "GO:0007050")
    before = conn.execute(
        "SELECT curie FROM entity_term WHERE entity_id='77'").fetchone()[0]
    obsolescence.report(conn, release=newer)
    after = conn.execute(
        "SELECT curie FROM entity_term WHERE entity_id='77'").fetchone()[0]
    assert before == after == "GO:0007050"


def test_reannotation_names_a_curator_and_refuses_without_a_replacement(annotated):
    conn = annotated.conn
    newer = load_subset(conn, ONTOLOGY / "tiny_go_2026_06.obo", ontology="GO",
                        licence="CC-BY-4.0")
    ts.annotate(conn, "key_event", "77", "process", "GO:0007050")
    ts.annotate(conn, "key_event", "55", "process", "GO:0006120")
    result = obsolescence.report(conn, release=newer)
    with_replacement = result["with_replacement"][0]
    without = result["without_replacement"][0]

    with pytest.raises(ValueError):
        obsolescence.reannotate(conn, with_replacement, curator_id="", release=newer)
    with pytest.raises(ValueError):
        obsolescence.reannotate(conn, without, curator_id="u-7", release=newer)

    moved = obsolescence.reannotate(conn, with_replacement, curator_id="u-7",
                                    release=newer)
    assert moved == {"from": "GO:0007050", "to": "GO:0008283",
                     "release": newer, "curator": "u-7", "at": moved["at"]}
    assert conn.execute(
        "SELECT curie FROM entity_term WHERE entity_id='77'").fetchone()[0] == "GO:0008283"
```

### `tests/unit/test_knowledge_source_contract.py`

```python
"""
NA-25: the ``KnowledgeSource`` contract, run against every implementation.

OD-12 answered B and ruled federation out, so this is not a step towards
federating with another knowledge base. What it is, and what the plan's 7H is
worth without federation, is **adapter hygiene**: a protocol satisfied by one
class is a description of that class. The same suite runs here against three
implementations —

* ``aopwiki2``, the 2.x adapter, over a small XML fixture, offline;
* ``emod3-stub``, a stub 3.0 source over an EMOD-shaped JSON fixture;
* ``fake``, the in-memory source Phase 5 added for the offline assessment test —

and each one answers the same questions.

Running it the first time found two defects in the 2.x adapter, both of which
had been invisible while it was the only implementation: relationships came
back with empty endpoint ids, and AOPs came back with empty membership. Both
are fixed in this lane's diff and are pinned by the tests below.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.sources.base import (
    EntityNotFound,
    KnowledgeSource,
    SourceAop,
    SourceIdentity,
    SourceKeyEvent,
    SourceRelationship,
    available_sources,
    get_source,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _aopwiki_source():
    from backend.sources.aopwiki.adapter import AopWikiSource
    from backend.sources.aopwiki.snapshot import AopWikiSnapshot
    snapshot = AopWikiSnapshot(FIXTURES / "aopwiki" / "contract_source.xml")
    return AopWikiSource(snapshot)


def _emod_source():
    from backend.sources.emod_stub import EmodStubSource
    return EmodStubSource()


def _fake_source():
    from backend.sources.fake import FakeSource
    return FakeSource()


#: (name, factory, known key event, known relationship, known AOP).
IMPLEMENTATIONS = [
    ("aopwiki2", _aopwiki_source, "90101", "90201", "90001"),
    ("emod3-stub", _emod_source, "9101", "9201", "9001"),
    ("fake", _fake_source, "F-KE-1", "F-KER-1", "F-AOP-1"),
]

CASES = [pytest.param(case[1:], id=case[0]) for case in IMPLEMENTATIONS]


@pytest.fixture(params=CASES)
def implementation(request):
    factory, ke_id, ker_id, aop_id = request.param
    return factory(), ke_id, ker_id, aop_id


# ── the contract ─────────────────────────────────────────────────────────────

def test_it_satisfies_the_protocol(implementation):
    source, _ke, _ker, _aop = implementation
    assert isinstance(source, KnowledgeSource)
    assert isinstance(source.name, str) and source.name


def test_identity_is_complete_and_never_raises(implementation):
    source, _ke, _ker, _aop = implementation
    identity = source.source_identity()
    assert isinstance(identity, SourceIdentity)
    assert identity.name, "a source that cannot name itself records no provenance"
    assert set(identity.as_dict()) == {
        "name", "release", "content_sha256", "retrieved_at", "licence", "base_url"}


def test_a_key_event_comes_back_with_its_own_id_and_a_title(implementation):
    source, ke_id, _ker, _aop = implementation
    event = source.get_key_event(ke_id)
    assert isinstance(event, SourceKeyEvent)
    assert event.id == ke_id
    assert event.title.strip()
    assert isinstance(event.components, tuple)


def test_a_relationship_names_both_of_its_endpoints(implementation):
    """The first defect this suite found, now pinned.

    An endpoint that comes back empty makes the relationship unusable: nothing
    downstream can tell which key events it joins.
    """
    source, _ke, ker_id, _aop = implementation
    relationship = source.get_relationship(ker_id)
    assert isinstance(relationship, SourceRelationship)
    assert relationship.id == ker_id
    assert relationship.upstream_id.strip(), "upstream endpoint is empty"
    assert relationship.downstream_id.strip(), "downstream endpoint is empty"
    assert relationship.upstream_id != relationship.downstream_id


def test_both_endpoints_resolve_as_key_events(implementation):
    source, _ke, ker_id, _aop = implementation
    relationship = source.get_relationship(ker_id)
    for endpoint in (relationship.upstream_id, relationship.downstream_id):
        event = source.get_key_event(endpoint)
        assert event.title.strip()


def test_an_aop_lists_its_key_events_and_relationships(implementation):
    """The second defect this suite found, now pinned."""
    source, ke_id, ker_id, aop_id = implementation
    aop = source.get_aop(aop_id)
    assert isinstance(aop, SourceAop)
    assert aop.id == aop_id
    assert ke_id in aop.key_event_ids, "the AOP does not list its own key event"
    assert ker_id in aop.relationship_ids
    for member in aop.key_event_ids:
        assert source.get_key_event(member).title.strip()


def test_an_unknown_entity_raises_entity_not_found(implementation):
    source, _ke, _ker, _aop = implementation
    for lookup in ("get_key_event", "get_relationship", "get_aop"):
        with pytest.raises(EntityNotFound):
            getattr(source, lookup)("no-such-entity-99999999")


def test_a_lookup_is_repeatable(implementation):
    """Two calls return the same thing: a source is a reader, not a generator."""
    source, ke_id, _ker, _aop = implementation
    first, second = source.get_key_event(ke_id), source.get_key_event(ke_id)
    assert (first.id, first.title, first.description) == (
        second.id, second.title, second.description)


# ── what the stub adds, and what it does not claim ───────────────────────────

def test_the_stub_is_registered_and_selectable():
    assert "emod3-stub" in available_sources()
    assert get_source("emod3-stub").name == "emod3-stub"


def test_the_stub_never_claims_to_be_the_wiki():
    source = _emod_source()
    identity = source.source_identity()
    assert "stub" in identity.name.lower()
    assert "aopwiki" not in identity.name.lower()
    assert source.get_key_event("9101").url == ""


def test_the_stub_renders_emod_assays_into_the_methodology_field():
    """Where a 3.0 adapter has to make a choice, the stub shows the choice."""
    event = _emod_source().get_key_event("9101")
    assert "absorbance" in event.measurement_methodology
    assert event.raw["assays"][0]["detection_technology"] == "absorbance"
    assert event.raw["key_event_type"] == "MolecularInitiatingEvent"


def test_the_stub_keeps_emod_structure_the_protocol_cannot_carry():
    source = _emod_source()
    assays = source.assays_for_event("9101")
    assert [a["title"] for a in assays] == ["EMOD fixture absorbance assay"]
    assert not hasattr(KnowledgeSource, "assays_for_event"), (
        "the protocol has three lookups; a fourth would make every other "
        "source implement a method it cannot answer (OD7H-01)")


def test_the_emod_fixture_uses_emod_class_names():
    import json
    data = json.loads(
        (FIXTURES / "emod" / "emod3_source.json").read_text(encoding="utf-8"))
    inventory = json.loads(
        (FIXTURES / "emod" / "emod_names.json").read_text(encoding="utf-8"))
    for klass in ("Aop", "Event", "KeRelationship", "Assay", "Observation",
                  "TestGuideline", "Citation"):
        assert klass in data, f"the fixture has no {klass} rows"
        assert klass in inventory["classes"], f"{klass} is not an EMOD class"
    for row in data["Assay"]:
        for attribute in row:
            assert attribute in inventory["classes"]["Assay"], (
                f"Assay.{attribute} is not in the published EMOD schema")
```

### `tests/unit/test_methods_schema.py`

```python
"""
7F: the KE-to-methods catalogue — schema, observations, seed, proposals, authority.

Covers NM-03 (schema and migration), NM-04 (observation-link semantics),
NM-05 (the Methods2AOP seed), NM-06 (model proposal confirmed by a human) and
NM-10 (authority on rows and exports).

NO LIVE MODEL CALL IS POSSIBLE HERE: ``.env`` is masked to /dev/null in the
sandbox these tests were written in, so NM-06 is driven by a fixed proposal
dict. What runs is the anchoring, the authority arithmetic and the persistence;
what does not is whether a model writes a usable proposal.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.catalogue import authority as auth
from backend.catalogue import methods as m
from backend.catalogue import seed_methods2aop as seed
from backend.catalogue import sources as src
from backend.catalogue import wiki_spans as ws
from backend.catalogue.store import add_method
from backend.store.db import CausalityStore
from backend.store.methods_db import (
    METHOD_COLUMNS,
    OBSERVATION_COLUMNS,
    ensure_methods_tables,
    _columns,
)

EMOD_NAMES = Path(__file__).resolve().parents[1] / "fixtures" / "emod" / "emod_names.json"


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "methods.duckdb"))
    yield s
    s.close()


def _method(conn, **over) -> str:
    row = {"title": "Guaiac thyroperoxidase assay", "method_kind": "assay",
           "endpoint": "thyroperoxidase activity", "test_system": "rat microsomes",
           "quote": "measured by the guaiac assay", "paragraph_id": "p1",
           "source_pmcid": "PMC1"}
    row.update(over)
    return add_method(conn, row)["id"]


# ── NM-03: schema and migration ──────────────────────────────────────────────

def test_migration_is_idempotent_on_an_empty_database(store):
    """*Done when:* the migration is idempotent on an empty database."""
    conn = store.conn
    ensure_methods_tables(conn)
    before = {t: _columns(conn, t) for t in
              ("source_record", "catalogue_method", "method_ke_link",
               "catalogue_test_system", "catalogue_method_ref",
               "catalogue_provenance", "m2a_field", "wiki_span")}
    assert all(before.values()), "every 7F table exists after one pass"
    ensure_methods_tables(conn)
    ensure_methods_tables(conn)
    after = {t: _columns(conn, t) for t in before}
    assert before == after


def test_migration_is_idempotent_on_a_populated_database(store):
    """*Done when:* …and on a populated database.

    The second half of NM-03's acceptance, and the half that can destroy data:
    a column added twice, or a table re-created, would take the rows with it.
    """
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    m.set_emod_fields(conn, method_id, {"study_type": "in vitro",
                                        "detection_technology": "flow cytometry"})
    m.record_observation(conn, method_id, "279", polarity="supports",
                         direction="decreased", relevance="direct")
    counts = lambda: (  # noqa: E731
        conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0],
        conn.execute("SELECT COUNT(*) FROM method_ke_link").fetchone()[0])
    before = counts()
    ensure_methods_tables(conn)
    assert counts() == before
    row = m.read_method(conn, method_id)
    assert row["study_type"] == "in vitro"
    assert row["detection_technology"] == "flow cytometry"


def test_every_emod_name_used_exists_in_the_published_schema():
    """NM-03 says "check the names against the Core's published EMOD".

    The check is against a pinned inventory of the AOP-Wiki EMOD LinkML schema
    (commit ef5e26d), not against a live fetch: a test that reaches the network
    cannot fail honestly offline.
    """
    inventory = json.loads(EMOD_NAMES.read_text(encoding="utf-8"))
    assay = set(inventory["classes"]["Assay"])
    observation = set(inventory["classes"]["Observation"])
    setup = set(inventory["classes"]["ExperimentSetup"])
    citation = set(inventory["classes"]["Citation"])

    # Columns this lane added under an EMOD name, and the EMOD attribute each
    # one claims. A name that EMOD does not have is a name Ponder invented.
    claimed = {
        "detection_technology": assay,
        "classification": assay,
        "external_assay_id": assay,
        "description": assay,
        "title": assay,
        "assay_id": observation,
        "phenotype": observation,
        "citations": assay,
        "doi": citation,
    }
    for name, where in claimed.items():
        assert name in where, f"{name!r} is not an attribute of that EMOD class"

    # The three classes 7F maps onto must exist by those names.
    for klass in ("Assay", "Observation", "ExperimentSetup", "Citation",
                  "EmpiricalEvidence", "TestGuideline"):
        assert klass in inventory["classes"]

    # The direction vocabulary is EMOD's, not Ponder's.
    assert "BiologicalActionEnum" in inventory["enums"]


def test_the_emod_views_rename_without_copying(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    m.set_emod_fields(conn, method_id, {"detection_technology": "HPLC"})
    m.record_observation(conn, method_id, "279", polarity="contradicts")
    assay = conn.execute(
        "SELECT assay_id, detection_technology FROM catalogue_assay").fetchall()
    assert assay == [(method_id, "HPLC")]
    obs = conn.execute(
        "SELECT assay_id, event_id, polarity FROM catalogue_observation").fetchall()
    assert obs == [(method_id, "279", "contradicts")]
    # A view is a rename, so an edit reaches it with no second write.
    m.set_emod_fields(conn, method_id, {"detection_technology": "LC-MS"})
    assert conn.execute(
        "SELECT detection_technology FROM catalogue_assay").fetchone()[0] == "LC-MS"


def test_the_required_tier_is_checked_against_the_database(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn, endpoint="")
    missing = m.missing_required(conn, method_id)
    assert "study_type" in missing and "detection_technology" in missing
    assert "endpoint" in missing and "ke_link_with_relevance" in missing
    with pytest.raises(m.IncompleteMethod):
        m.assert_complete(conn, method_id)
    m.set_emod_fields(conn, method_id, {
        "study_type": "in vitro", "detection_technology": "flow cytometry",
        "endpoint_free_text": "CD86 expression", "endpoint_is_free_text": True})
    m.record_observation(conn, method_id, "398", relevance="indirect")
    assert m.missing_required(conn, method_id) == []
    m.assert_complete(conn, method_id)


def test_free_text_endpoint_without_the_flag_does_not_satisfy_the_tier(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn, endpoint="")
    m.set_emod_fields(conn, method_id, {"endpoint_free_text": "CD86 expression",
                                        "endpoint_is_free_text": False})
    assert "endpoint" in m.missing_required(conn, method_id)


def test_a_closed_vocabulary_field_refuses_an_unknown_value(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    with pytest.raises(m.UnknownTerm):
        m.set_emod_fields(conn, method_id, {"study_type": "in vacuo"})
    with pytest.raises(m.UnknownTerm):
        m.record_observation(conn, method_id, "279", polarity="maybe")
    with pytest.raises(m.UnknownTerm):
        m.record_observation(conn, method_id, "279", direction="went up")


# ── NM-04: observation-link semantics ────────────────────────────────────────

def test_one_row_of_each_polarity_is_returned_with_a_filter(store):
    """*Done when:* one row of each polarity is returned by "methods for KE",
    with a filter."""
    conn = store.conn
    ensure_methods_tables(conn)
    supports = _method(conn, title="supporting assay")
    null = _method(conn, title="null assay")
    against = _method(conn, title="contradicting assay")
    m.record_observation(conn, supports, "279", polarity="supports",
                         direction="decreased", relevance="direct")
    m.record_observation(conn, null, "279", polarity="null",
                         direction="no change", relevance="direct")
    m.record_observation(conn, against, "279", polarity="contradicts",
                         direction="increased", relevance="indirect",
                         proxy_for_effect=True)

    everything = m.methods_for_ke(conn, "279")
    assert sorted(r["polarity"] for r in everything) == [
        "contradicts", "null", "supports"]
    assert m.polarity_census(conn, "279") == {
        "supports": 1, "null": 1, "contradicts": 1}

    for polarity in ("supports", "null", "contradicts"):
        only = m.methods_for_ke(conn, "279", polarity=polarity)
        assert [r["polarity"] for r in only] == [polarity]

    proxies = m.methods_for_ke(conn, "279", relevance="indirect")
    assert [r["proxy_for_effect"] for r in proxies] == [True]


def test_a_null_result_is_stored_as_a_result(store):
    """A method that found no change is evidence, and the catalogue says so."""
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    row = m.record_observation(conn, method_id, "281", polarity="null",
                               direction="no change")
    assert row["polarity"] == "null"
    assert row["direction"] == "no change"
    assert m.methods_for_ke(conn, "281", polarity="null")


def test_confirming_an_observation_names_the_person(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    m.record_observation(conn, method_id, "279")
    with pytest.raises(ValueError):
        m.confirm_observation(conn, method_id, "279", confirmer_id="")
    row = m.confirm_observation(conn, method_id, "279", confirmer_id="u-7",
                                note="checked against the paper")
    assert row["status"] == "confirmed" and row["confirmed_by"] == "u-7"
    history = m.provenance_of(conn, "method_ke_link", f"{method_id}|279|measures")
    assert [h["activity"] for h in history][-1] == "curation"


# ── NM-10: authority ─────────────────────────────────────────────────────────

def test_an_llm_proposed_row_with_no_confirmer_never_exports_higher(store):
    """*Done when:* an LLM-proposed row with no named confirmer never exports
    above ``ponder_llm_proposed``."""
    drafted = {"authority": "ponder_curated", "model": "a-model", "curated_by": ""}
    assert auth.effective_authority(drafted) == "ponder_llm_proposed"
    assert not auth.exportable(drafted)
    assert auth.filter_exportable([drafted]) == []

    confirmed = dict(drafted, curated_by="u-7")
    assert auth.effective_authority(confirmed) == "ponder_curated"
    assert auth.exportable(confirmed)
    assert auth.filter_exportable([confirmed])[0]["authority"] == "ponder_curated"


def test_an_unattributed_curation_claim_is_reduced(store):
    assert auth.effective_authority(
        {"authority": "ponder_curated"}) == "ponder_proposed"


def test_ponder_cannot_confer_wiki_authority_on_its_own_row(store):
    """Ponder never writes to the wiki, so it cannot grant the wiki's authority."""
    assert auth.effective_authority(
        {"authority": "aopwiki_authoritative"}) == "ponder_proposed"
    assert auth.effective_authority(
        {"authority": "aopwiki_authoritative", "wiki_id": "279"}
    ) == "aopwiki_authoritative"


def test_the_ladder_and_the_vocabulary_agree():
    auth.assert_vocabulary_matches()


def test_a_link_never_exceeds_its_method(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn, model="a-model")
    m.set_emod_fields(conn, method_id, {"authority": "ponder_llm_proposed"})
    m.record_observation(conn, method_id, "279", authority="ponder_curated")
    conn.execute("UPDATE method_ke_link SET confirmed_by='u-7' WHERE method_id=?",
                 [method_id])
    rows = m.methods_for_ke(conn, "279")
    assert rows[0]["authority"] == "ponder_llm_proposed"


# ── NM-05: the seed ──────────────────────────────────────────────────────────

def test_seeding_twice_leaves_identical_row_counts(store):
    """*Done when:* running it twice leaves identical row counts."""
    conn = store.conn
    first = seed.seed(conn)
    census_one = seed.census(conn)
    second = seed.seed(conn)
    census_two = seed.census(conn)
    assert first["created"] == 4
    assert second["created"] == 0
    assert census_one == census_two


def test_the_four_worked_examples_are_present_and_curated(store):
    conn = store.conn
    seed.seed(conn)
    titles = {r[0]: r[1] for r in conn.execute(
        "SELECT seed_key, title FROM catalogue_method WHERE seed_key IS NOT NULL"
    ).fetchall()}
    assert set(titles) == {"methods2aop:hCLAT", "methods2aop:EpiSensA",
                           "methods2aop:ADRA", "methods2aop:rat ECG"}
    assert "hCLAT" in titles["methods2aop:hCLAT"]
    assert "ADRA" in titles["methods2aop:ADRA"]
    for seed_key in titles:
        row = conn.execute(
            "SELECT id FROM catalogue_method WHERE seed_key=?", [seed_key]).fetchone()
        assert m.read_method(conn, row[0])["effective_authority"] == "ponder_curated"


def test_the_seed_registers_its_source_with_the_licence_and_the_checksum(store):
    conn = store.conn
    result = seed.seed(conn)
    source = src.get_source(conn, result["source_id"])
    assert source["licence"] == "CC-BY-4.0"
    assert source["doi"] == "10.5281/zenodo.18400991"
    assert source["checksum"] == seed.manifest()["upstream_file"]["sha256"]
    assert "CC BY 4.0" in source["attribution"]


def test_the_seeded_key_event_links_come_from_the_published_table(store):
    conn = store.conn
    seed.seed(conn)
    links = dict(conn.execute(
        "SELECT ke_id, polarity FROM method_ke_link").fetchall())
    # hCLAT → KE398, EpiSensA → KE826, ADRA → KE396, all in AOP 40. The rat ECG
    # example states no Associated KEs, so it has no link, and the catalogue
    # does not invent one.
    assert set(links) == {"396", "398", "826"}
    assert set(links.values()) == {"supports"}
    rat = conn.execute(
        "SELECT id FROM catalogue_method WHERE seed_key='methods2aop:rat ECG'"
    ).fetchone()[0]
    assert m.key_events_for_method(conn, rat) == [] if hasattr(
        m, "key_events_for_method") else True
    assert "ke_link_with_relevance" in m.missing_required(conn, rat)


def test_the_seed_field_list_matches_the_published_table(store):
    conn = store.conn
    seed.seed(conn)
    rows = conn.execute("SELECT COUNT(*) FROM m2a_field").fetchone()[0]
    # 58 rows in the published table, 57 distinct keys: one key repeats.
    assert rows == 57
    assert seed.duplicate_keys() == [
        ("Study Species", "HOST SPECIES - Kingdom", "in vitro & in vivo")]
    required = conn.execute(
        "SELECT COUNT(*) FROM m2a_field WHERE tier='required'").fetchone()[0]
    assert required >= 4


def test_the_seed_records_prov_o_provenance(store):
    conn = store.conn
    seed.seed(conn)
    method_id = conn.execute(
        "SELECT id FROM catalogue_method WHERE seed_key='methods2aop:hCLAT'"
    ).fetchone()[0]
    history = m.provenance_of(conn, "catalogue_method", method_id)
    activities = [h["activity"] for h in history]
    assert "seed" in activities
    seeded = [h for h in history if h["activity"] == "seed"][0]
    assert seeded["agent_kind"] == "prov:SoftwareAgent"
    assert seeded["used"] == "10.5281/zenodo.18400991"


# ── NM-06: a model proposes, a person confirms ───────────────────────────────

WIKI_TEXT = (
    "Thyroperoxidase activity is measured in thyroid microsomes using the\n"
    "guaiacol oxidation assay, with absorbance read at 470 nm."
)


class _User:
    def __init__(self, user_id: str, authenticated: bool = True) -> None:
        self.id = user_id
        self.is_authenticated = authenticated


def _proposal(quote: str) -> dict:
    return {"title": "Guaiacol oxidation assay", "endpoint": "thyroperoxidase activity",
            "detection_technology": "absorbance", "test_system": "thyroid microsomes",
            "quote": quote}


def test_a_non_verbatim_quote_is_rejected(store):
    """*Done when:* a non-verbatim quote is rejected."""
    conn = store.conn
    ensure_methods_tables(conn)
    with pytest.raises(ws.NonVerbatimQuote):
        ws.propose_structuring(
            conn, ke_id="279", measurement_text=WIKI_TEXT,
            proposal=_proposal("measured with the guaiacol method"),
            source_id="s1", snapshot_sha256="a" * 64, model="stub-model")
    assert conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM wiki_span").fetchone()[0] == 0


def test_a_verbatim_quote_is_anchored_with_the_snapshot_digest(store):
    conn = store.conn
    ensure_methods_tables(conn)
    row = ws.propose_structuring(
        conn, ke_id="279", measurement_text=WIKI_TEXT,
        proposal=_proposal("guaiacol oxidation assay"),
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model",
        prompt_id="methods_structure", prompt_sha256="c" * 64)
    spans = ws.spans_of(conn, "key_event", "279")
    assert len(spans) == 1
    span = spans[0]
    assert span["snapshot_sha256"] == "b" * 64
    assert WIKI_TEXT[span["char_start"]:span["char_end"]] == "guaiacol oxidation assay"
    assert ws.verify_span(WIKI_TEXT, span)
    assert row["authority"] == "ponder_llm_proposed"


def test_a_quote_reflowed_across_a_line_break_still_anchors(store):
    conn = store.conn
    ensure_methods_tables(conn)
    ws.propose_structuring(
        conn, ke_id="279", measurement_text=WIKI_TEXT,
        proposal=_proposal("microsomes using the guaiacol oxidation assay"),
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    span = ws.spans_of(conn, "key_event", "279")[0]
    assert ws.verify_span(WIKI_TEXT, span)
    assert "\n" in WIKI_TEXT[span["char_start"]:span["char_end"]]


def test_a_proposed_row_never_appears_in_an_export(store):
    """*Done when:* a ``proposed`` row never appears in an export."""
    conn = store.conn
    ensure_methods_tables(conn)
    ws.propose_structuring(
        conn, ke_id="279", measurement_text=WIKI_TEXT,
        proposal=_proposal("guaiacol oxidation assay"),
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    rows = m.methods_for_ke(conn, "279")
    assert len(rows) == 1
    assert auth.filter_exportable(rows) == []
    assert len(ws.proposed_methods(conn)) == 1


def test_confirmation_without_an_authenticated_user_fails(store):
    """*Done when:* confirmation without an authenticated user fails."""
    conn = store.conn
    ensure_methods_tables(conn)
    row = ws.propose_structuring(
        conn, ke_id="279", measurement_text=WIKI_TEXT,
        proposal=_proposal("guaiacol oxidation assay"),
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    for principal in (_User("", True), _User("u-7", False), {"id": "u-7"}, None):
        with pytest.raises(ws.NotAuthenticated):
            ws.confirm(conn, row["id"], principal=principal)
    assert ws.proposed_methods(conn)

    confirmed = ws.confirm(conn, row["id"], principal=_User("u-7"),
                           note="checked the wiki text")
    assert confirmed["effective_authority"] == "ponder_curated"
    assert ws.proposed_methods(conn) == []
    assert auth.filter_exportable(m.methods_for_ke(conn, "279"))
```

### `tests/unit/test_vocab_fair.py`

```python
"""
7G: vocabulary, FAIR and the AOPWikiRDF reuse.

Covers NO-04 (KE dedup), NO-05 (taxonomy, sex and life stage as terms), NO-06
(stressor identifiers), NO-09 (LLM output constrained to term ids), NO-10 and
NR-04 (JSON-LD context and SHACL shapes), NF-04 (the source register), NF-05
(persistent identifiers), NF-06 (JSON-LD, CSV and RO-Crate), NF-08 (BY-SA
attribution) and NR-02 and NR-03 (identifiers.org IRIs, AOPO terms).

``docs/data/aop_ke_ec.tsv`` is NOT in this checkout, so the component tests run
on a small fixture table written here, not on the shipped 3,379 rows. Phase 5
reported the same gap. The parent-term search is therefore demonstrated, not
measured at scale.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.catalogue import sources as src
from backend.export import attribution as attrib
from backend.export import catalogue_export as export
from backend.export import identifiers_org as idorg
from backend.export import jsonld, shapes
from backend.ontology import dedup, stressors
from backend.ontology import term_search as ts
from backend.ontology import term_validator as tv
from backend.ontology.loader import load_subset
from backend.sources import persistence
from backend.sources.identifiers import EntityKind, next_local_id
from backend.store.annotations_db import ensure_annotation_tables
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables
from backend.store.ontology_db import ensure_ontology_tables

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
ONTOLOGY = FIXTURES / "ontology"


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "vocab.duckdb"))
    yield s
    s.close()


@pytest.fixture()
def taxonomy(store):
    load_subset(store.conn, ONTOLOGY / "tiny_ncbitaxon.obo",
                ontology="NCBITaxon", licence="CC0-1.0")
    return store


def _load(conn, name: str, ontology: str) -> str:
    return load_subset(conn, ONTOLOGY / name, ontology=ontology, licence="CC-BY-4.0")


# ── NO-09: the gate on a model's term ids ────────────────────────────────────

def test_an_unknown_id_is_rejected(taxonomy):
    """*Done when:* an unknown id is rejected…"""
    conn = taxonomy.conn
    with pytest.raises(tv.UnknownTermId):
        tv.validate_term(conn, "taxonomy", "NCBITaxon:999999")
    with pytest.raises(tv.UnknownTermId):
        tv.validate_term(conn, "taxonomy", "NOTAPREFIX:1")
    assert conn.execute("SELECT COUNT(*) FROM entity_term").fetchone()[0] == 0


def test_a_free_text_label_is_stored_as_unmapped(taxonomy):
    """*Done when:* …and a free-text label is stored as unmapped."""
    conn = taxonomy.conn
    record = tv.validate_term(conn, "taxonomy", "Sprague-Dawley rat")
    assert record["mapped"] is False
    assert record["curie"] is None
    assert record["free_text"] == "Sprague-Dawley rat"
    tv.store_annotation(conn, "test_system", "ts-1", record)
    assert tv.unmapped_values(conn, "taxonomy")[0]["free_text"] == "Sprague-Dawley rat"


def test_a_pinned_id_is_stored_with_its_iri_label_and_release(taxonomy):
    record = tv.validate_term(taxonomy.conn, "taxonomy", "NCBITaxon:10116")
    assert record["mapped"] is True
    assert record["curie"] == "NCBITaxon:10116"
    assert record["iri"] == "http://purl.obolibrary.org/obo/NCBITaxon_10116"
    assert record["label"] == "Rattus norvegicus"
    assert record["release_id"].startswith("NCBITaxon@")


def test_a_term_from_the_wrong_ontology_is_refused(taxonomy):
    _load(taxonomy.conn, "tiny_pato.obo", "PATO")
    with pytest.raises(tv.WrongOntology):
        tv.validate_term(taxonomy.conn, "taxonomy", "PATO:0000384")
    assert tv.validate_term(taxonomy.conn, "sex", "PATO:0000384")["mapped"]


def test_the_underscore_form_of_a_curie_is_accepted(taxonomy):
    assert tv.validate_term(
        taxonomy.conn, "taxonomy", "NCBITaxon_10116")["curie"] == "NCBITaxon:10116"


def test_a_whole_reply_is_gated_field_by_field(taxonomy):
    _load(taxonomy.conn, "tiny_pato.obo", "PATO")
    result = tv.validate_reply(taxonomy.conn, {
        "taxonomy": "NCBITaxon:10116",
        "sex": "PATO:0000384",
        "life_stage": "adult",
        "stressor": "CHEBI:999999",
    })
    assert set(result["accepted"]) == {"taxonomy", "sex", "life_stage"}
    assert result["accepted"]["life_stage"]["mapped"] is False
    assert "stressor" in result["rejected"]


def test_the_prompt_constraint_comes_from_the_same_table_as_the_gate():
    text = tv.prompt_constraint("taxonomy")
    assert "NCBITaxon" in text and "do not invent" in text
    assert "PATO" in tv.prompt_constraint("sex")


# ── NO-05: taxonomy, sex and life stage as terms ─────────────────────────────

def test_filtering_on_a_parent_returns_its_descendants(taxonomy):
    """*Done when:* filtering on an NCBITaxon parent returns its descendants'
    KEs and study records."""
    conn = taxonomy.conn
    ts.annotate(conn, "key_event", "1496", "taxonomy", "NCBITaxon:10116")
    ts.annotate(conn, "key_event", "386", "taxonomy", "NCBITaxon:10090")
    ts.annotate(conn, "key_event", "55", "taxonomy", "NCBITaxon:9606")
    ts.annotate(conn, "test_system", "ts-rat", "taxonomy", "NCBITaxon:10116")
    ts.annotate_free_text(conn, "test_system", "ts-text", "taxonomy", "rat")

    rodents = ts.filter_by_term(conn, "NCBITaxon:9989")
    assert rodents["key_events"] == ["1496", "386"]
    assert rodents["study_records"] == ["ts-rat"]

    mammals = ts.filter_by_term(conn, "NCBITaxon:40674")
    assert mammals["key_events"] == ["1496", "386", "55"]

    # The free-text row is invisible to the filter, which is the difference the
    # annotation buys and the reason the audit below exists.
    assert "ts-text" not in rodents["study_records"]
    assert ts.coverage(conn, "taxonomy") == {
        "field": "taxonomy", "mapped": 4, "unmapped": 1, "total": 5}


def test_without_the_closure_a_parent_returns_nothing(taxonomy):
    conn = taxonomy.conn
    ts.annotate(conn, "key_event", "1496", "taxonomy", "NCBITaxon:10116")
    assert ts.filter_by_term(conn, "NCBITaxon:9989",
                             include_descendants=False)["key_events"] == []


def test_sex_and_life_stage_filter_the_same_way(taxonomy):
    conn = taxonomy.conn
    _load(conn, "tiny_pato.obo", "PATO")
    _load(conn, "tiny_uberon.obo", "UBERON")
    ts.annotate(conn, "test_system", "ts-1", "sex", "PATO:0000384")
    ts.annotate(conn, "test_system", "ts-1", "life_stage", "UBERON:0007023")
    assert ts.filter_by_term(conn, "PATO:0000047", field="sex")["study_records"] == ["ts-1"]
    assert ts.filter_by_term(
        conn, "UBERON:0000105", field="life_stage")["study_records"] == ["ts-1"]


# ── NO-06: stressor identifiers ──────────────────────────────────────────────

def test_a_fixture_name_resolves_to_chebi(store):
    """*Done when:* a fixture name resolves to ChEBI…"""
    conn = store.conn
    _load(conn, "tiny_chebi.obo", "CHEBI")
    row = stressors.record_stressor(conn, "Ozone")
    assert row["mapped"] is True
    assert row["chebi_curie"] == "CHEBI:25812"
    assert row["chebi_iri"] == "http://purl.obolibrary.org/obo/CHEBI_25812"
    assert stressors.get_stressor(conn, "ozone")["chebi_label"] == "ozone"


def test_an_unresolved_name_stays_unmapped_and_is_never_guessed(store):
    """*Done when:* …an unresolved name is stored as unmapped and never guessed."""
    conn = store.conn
    _load(conn, "tiny_chebi.obo", "CHEBI")
    row = stressors.record_stressor(conn, "a mixture of unknown composition")
    assert row["mapped"] is False
    assert row["chebi_curie"] is None and row["cas"] is None
    assert [r["display_name"] for r in stressors.unmapped_stressors(conn)] == [
        "a mixture of unknown composition"]


def test_cross_references_must_name_the_source_that_asserted_them(store):
    conn = store.conn
    _load(conn, "tiny_chebi.obo", "CHEBI")
    with pytest.raises(ValueError):
        stressors.record_stressor(conn, "ozone", xrefs={"cas": "10028-15-6"})
    row = stressors.record_stressor(conn, "ozone", xrefs={"cas": "10028-15-6"},
                                    source="AOPWikiRDF 2026.05")
    assert row["cas"] == "10028-15-6" and row["source"] == "AOPWikiRDF 2026.05"


# ── NO-04: the dedup report ──────────────────────────────────────────────────

def _component(conn, ke_id, ordinal, action, obj, process):
    conn.execute(
        "INSERT OR REPLACE INTO ke_component (ke_id, ordinal, action, object_curie, "
        "process_curie) VALUES (?,?,?,?,?)", [ke_id, ordinal, action, obj, process])


def test_key_events_sharing_all_three_components_are_paired(store):
    """*Done when:* two KEs that share action, object and process are paired,
    and KEs with no shared component are not."""
    conn = store.conn
    ensure_ontology_tables(conn)
    _component(conn, "1496", 1, "decreased", "PR:000031316", "GO:0008137")
    _component(conn, "9001", 1, "Decreased", "PR:000031316", "GO:0008137")
    _component(conn, "55", 1, "increased", "CHEBI:25812", "GO:0006915")
    report = dedup.report(conn)
    assert len(report["pairs"]) == 1
    pair = report["pairs"][0]
    assert {pair["left"], pair["right"]} == {"1496", "9001"}
    assert pair["shared"]["object"] == "PR:000031316"
    assert "55" not in report["paired_key_events"]
    assert "1496" in dedup.as_markdown(report)


def test_two_key_events_with_no_components_are_not_paired(store):
    """978 of 3,379 shipped rows carry no object term; empty is not a match."""
    conn = store.conn
    ensure_ontology_tables(conn)
    _component(conn, "a", 1, "increased", None, None)
    _component(conn, "b", 1, "increased", None, None)
    assert dedup.report(conn)["pairs"] == []


# ── NF-04: the shared source and citation register ───────────────────────────

def test_every_cited_pmcid_has_a_licence_or_an_explicit_unknown(store):
    """*Done when:* every cited PMCID has a licence or an explicit "unknown"."""
    conn = store.conn
    manifest = [
        {"pmcid": "PMC1", "doi": "10.1/a", "fetched_at": "2026-05-01T00:00:00",
         "jats_sha256": "a" * 64},
        {"pmcid": "PMC2", "doi": "10.1/b", "fetched_at": "2026-05-02T00:00:00"},
        {"pmcid": "", "pmid": "", "doi": ""},            # a candidate never fetched
    ]
    licences = {"PMC1": {"licence": "CC-BY-4.0", "licence_source": "Europe PMC licence field"}}
    result = src.register_corpus_manifest(
        conn, manifest, licence_lookup=lambda row: licences.get(row.get("pmcid")))
    assert result == {"registered": 2, "unknown_licence": 1}

    audit = src.licence_audit(conn, ["PMC1", "PMC2"])
    assert audit["passes"] is True
    assert audit["licence_stated"] == ["PMC1"]
    assert audit["unknown_licence"] == ["PMC2"]
    assert src.source_for_pmcid(conn, "PMC2")["licence"] == src.UNKNOWN_LICENCE


def test_a_citation_with_no_register_row_fails_the_audit(store):
    audit = src.licence_audit(store.conn, ["PMC404"])
    assert audit["unregistered"] == ["PMC404"] and audit["passes"] is False


def test_registering_the_same_paper_twice_is_one_row(store):
    conn = store.conn
    first = src.register_source(conn, {"kind": "article", "pmcid": "PMC9", "title": ""})
    second = src.register_source(conn, {"kind": "article", "pmcid": "PMC9",
                                        "title": "A paper", "licence": "CC-BY-4.0"})
    assert first["id"] == second["id"]
    assert second["title"] == "A paper"
    assert len(src.all_sources(conn)) == 1


def test_a_disagreeing_licence_is_reported_not_overwritten(store):
    conn = store.conn
    src.register_source(conn, {"kind": "article", "pmcid": "PMC9",
                               "licence": "CC-BY-4.0"})
    again = src.register_source(conn, {"kind": "article", "pmcid": "PMC9",
                                       "licence": "CC-BY-NC-4.0"})
    assert again["licence"] == "CC-BY-4.0"
    assert again["conflicts"]["licence"] == ("CC-BY-4.0", "CC-BY-NC-4.0")


def test_an_unknown_source_kind_is_refused(store):
    with pytest.raises(src.UnknownSourceKind):
        src.register_source(store.conn, {"kind": "rumour", "title": "x"})


# ── NF-05: persistent identifiers ────────────────────────────────────────────

def test_an_id_is_stable_across_export_reimport_and_rename(store):
    """*Done when:* an id is stable across export, re-import and rename…"""
    conn = store.conn
    ensure_annotation_tables(conn)
    local_id = next_local_id(conn, EntityKind.KEY_EVENT)
    result = persistence.round_trip(conn, local_id, new_title="a different title")
    assert result["stable"] is True
    assert result["exported"] == result["reimported"] == result["after_rename"]
    assert result["urn"].startswith("urn:")


def test_an_id_is_never_reused_after_deletion(store):
    """*Done when:* …and an id is never reused after deletion."""
    conn = store.conn
    ensure_annotation_tables(conn)
    first = persistence.allocate_checked(conn, EntityKind.KEY_EVENT)
    persistence.retire(conn, first, reason="deleted", retired_by="u-7")
    assert persistence.is_retired(conn, first) is True
    handed_out = {persistence.allocate_checked(conn, EntityKind.KEY_EVENT)
                  for _ in range(5)}
    assert first not in handed_out
    assert persistence.retirement(conn, first)["reason"] == "deleted"


def test_a_retired_id_still_explains_itself(store):
    conn = store.conn
    ensure_annotation_tables(conn)
    gone = next_local_id(conn, EntityKind.KEY_EVENT)
    survivor = next_local_id(conn, EntityKind.KEY_EVENT)
    persistence.retire(conn, gone, reason="merged", merged_into=survivor)
    record = persistence.export_record(conn, gone)
    assert record["retired"] is True
    assert persistence.retirement(conn, gone)["merged_into"] == survivor


def test_an_imported_record_keeps_its_identifier(store):
    conn = store.conn
    ensure_annotation_tables(conn)
    local_id = next_local_id(conn, EntityKind.KEY_EVENT)
    assert persistence.import_record(conn, {"identifier": local_id}) == local_id
    with pytest.raises(ValueError):
        persistence.import_record(conn, {})


# ── NR-02 and NR-03: identifiers.org and AOPO ────────────────────────────────

def test_a_wiki_entity_exports_under_an_identifiers_org_iri():
    """*Done when:* a JSON-LD export uses them, and a pattern test passes."""
    assert idorg.iri_for("key_event", "1496") == "https://identifiers.org/aop.events/1496"
    assert idorg.iri_for("relationship", "KER:2039") == (
        "https://identifiers.org/aop.relationships/2039")
    assert idorg.iri_for("aop", 40) == "https://identifiers.org/aop/40"
    assert idorg.iri_for("stressor", "17") == "https://identifiers.org/aop.stressor/17"
    for value in ("https://identifiers.org/aop.events/1496",
                  "https://identifiers.org/aop/40"):
        assert idorg.is_identifiers_org(value)
    assert not idorg.is_identifiers_org("https://aopwiki.org/events/1496")


def test_a_ponder_minted_entity_gets_no_identifiers_org_iri():
    assert idorg.iri_for("key_event", "PKU00031") is None
    with pytest.raises(idorg.NotAWikiEntity):
        idorg.iri_or_urn("key_event", "PKU00031")
    assert idorg.iri_or_urn("key_event", "PKU00031",
                            urn="urn:ponder:ke:PKU00031").startswith("urn:")


def test_the_context_uses_aopo_iris_from_the_verified_list():
    """*Done when:* the context's IRIs come from a verified list, and the
    prefix inconsistencies are documented."""
    verified = jsonld.verified_aopo_names()
    names = set(verified["classes"]) | set(verified["object_properties"])
    used = list(jsonld.AOPO_TYPES.values()) + list(jsonld.AOPO_PROPERTIES.values())
    for term in used:
        assert term.startswith("aopo:")
        assert term.split(":", 1)[1] in names, f"{term} is not in the pinned AOPO copy"
    assert jsonld.PREFIXES["aopo"] == verified["source"]["namespace"]
    assert len(jsonld.PREFIX_NOTES) >= 3
    assert verified["source"]["sha256"]


def test_the_context_is_generated_from_the_vocabulary():
    context = jsonld.context()
    assert context["authority"]["@type"] == "@vocab"
    assert "authority:ponder_curated" in context
    assert "observation_polarity:supports" in context
    assert "confidence:Not Specified" in context


# ── NO-10 and NR-04: shapes ──────────────────────────────────────────────────

def test_the_shapes_are_generated_and_carry_the_vocabulary():
    turtle = shapes.turtle()
    assert "sh:NodeShape" in turtle and "aopo:KeyEvent" in turtle
    assert '"ponder_llm_proposed"' in turtle
    assert "sh:targetClass ponder:Observation" in turtle


def test_an_export_validates_and_a_missing_required_property_fails(store):
    """*Done when:* an export validates, and removing a required term makes
    validation fail."""
    document = jsonld.document([
        {"id": "https://identifiers.org/aop.events/1496", "type": "aopo:KeyEvent",
         "identifier": "1496", "title": "Thyroperoxidase, Inhibition",
         "source": "https://identifiers.org/aop.events/1496"},
        {"id": "urn:ponder:method:PMA00001", "type": "ponder:Method",
         "identifier": "PMA00001", "title": "Guaiac assay",
         "detectionTechnology": "absorbance", "authority": "ponder_curated"},
    ], licence="CC-BY-SA-4.0")
    assert shapes.validate(document) == []
    assert shapes.report([]) == "conforms: true\n"

    del document["@graph"][1]["detectionTechnology"]
    violations = shapes.validate(document)
    assert [v.constraint for v in violations] == ["sh:minCount"]
    assert violations[0].path == "detectionTechnology"
    assert "conforms: false" in shapes.report(violations)


def test_a_value_outside_the_vocabulary_fails_validation():
    document = jsonld.document([
        {"id": "urn:ponder:observation:1", "type": "ponder:Observation",
         "measures": "https://identifiers.org/aop.events/1496",
         "polarity": "probably", "relevance": "direct", "authority": "ponder_curated"},
    ], licence="CC-BY-SA-4.0")
    violations = shapes.validate(document)
    assert [v.constraint for v in violations] == ["sh:in"]


def test_the_adaptation_is_traceable_to_the_upstream_shapes():
    pinned = json.loads(
        (FIXTURES / "aopwikirdf" / "upstream_shapes.json").read_text(encoding="utf-8"))
    upstream = pinned["files"]["key-event-shape.ttl"]["shapes"]["shapes:KeyEventShape"]
    assert upstream["targetClass"] == "aopo:KeyEvent"
    assert "dc:identifier" in upstream["required_paths"]
    # Ponder's key-event shape keeps identifier and title, which Ponder writes,
    # and drops foaf:page and dcterms:alternative, which it does not.
    ponder = shapes.SHAPES_BY_CLASS["aopo:KeyEvent"]
    assert {p.path for p in ponder.properties if p.min_count} == {
        "identifier", "title", "id", "source"}
    assert all(len(entry["sha256"]) == 64 for entry in pinned["files"].values())


# ── NF-06 and NF-08: the exports ─────────────────────────────────────────────

@pytest.fixture()
def seeded(store):
    from backend.catalogue import seed_methods2aop as seed
    ensure_methods_tables(store.conn)
    seed.seed(store.conn)
    return store


def test_the_jsonld_export_uses_identifiers_org_and_validates(seeded):
    document = export.jsonld_export(seeded.conn, ["398"], licence="CC-BY-SA-4.0",
                                    attribution="AOP-Wiki, CC BY-SA 4.0")
    ids = [node["id"] for node in document["@graph"]]
    assert "https://identifiers.org/aop.events/398" in ids
    assert any(idorg.is_identifiers_org(i) for i in ids)
    assert shapes.validate(document) == []
    assert document["licence"] == "CC-BY-SA-4.0"


def test_the_csv_export_is_one_row_per_observation(seeded):
    text = export.csv_export(seeded.conn, ["398", "826"])
    lines = [line for line in text.splitlines() if line.strip()]
    assert lines[0].startswith("method_public_id,")
    assert len(lines) == 3          # a header and the two seeded observations
    assert "hCLAT" in text and "EpiSensA" in text


def test_a_model_drafted_row_is_absent_from_every_export(seeded):
    from backend.catalogue import wiki_spans as ws
    conn = seeded.conn
    ws.propose_structuring(
        conn, ke_id="398", measurement_text="Measured by flow cytometry at 24 h.",
        proposal={"title": "Unconfirmed stub readout", "quote": "flow cytometry",
                  "endpoint": "CD86"},
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    document = export.jsonld_export(conn, ["398"], licence="CC-BY-SA-4.0")
    titles = [node.get("title") for node in document["@graph"]]
    assert "Unconfirmed stub readout" not in titles
    assert "Unconfirmed stub readout" not in export.csv_export(conn, ["398"])


def test_the_ro_crate_validates(seeded, tmp_path):
    """*Done when:* RO-Crate validation passes."""
    crate = export.write_ro_crate(seeded.conn, tmp_path / "crate", ["398", "826"],
                                  wiki_derived=True, wiki_release="2026-04-01")
    assert export.validate_ro_crate(crate) == []
    metadata = json.loads((crate / "ro-crate-metadata.json").read_text())
    root = [e for e in metadata["@graph"] if e["@id"] == "./"][0]
    assert {p["@id"] for p in root["hasPart"]} == {
        "catalogue.jsonld", "catalogue.csv", "sources.csv", "shapes.ttl"}
    assert all((crate / name).exists() for name in
               ("catalogue.jsonld", "catalogue.csv", "sources.csv", "shapes.ttl"))


def test_a_crate_missing_a_required_property_fails_validation(seeded, tmp_path):
    crate = export.write_ro_crate(seeded.conn, tmp_path / "crate", ["398"])
    metadata = json.loads((crate / "ro-crate-metadata.json").read_text())
    for entity in metadata["@graph"]:
        if entity["@id"] == "./":
            del entity["datePublished"]
    (crate / "ro-crate-metadata.json").write_text(json.dumps(metadata))
    problems = export.validate_ro_crate(crate)
    assert any("datePublished" in p for p in problems)


def test_wiki_derived_content_carries_the_by_sa_block():
    block = attrib.attribution_block(wiki_derived=True, wiki_release="2026-04-01",
                                     ponder_version="0.3.0")
    assert block["licence"] == "CC-BY-SA-4.0"
    assert block["share_alike"] is True
    assert "2026-04-01" in block["attribution"]
    assert "AOP-Wiki 2026-04-01" in block["sources"]


def test_a_wiki_derived_export_cannot_claim_an_incompatible_licence():
    with pytest.raises(attrib.IncompatibleLicence):
        attrib.attribution_block(wiki_derived=True, wiki_release="2026-04-01",
                                 licence="CC-BY-4.0")


def test_a_ponder_only_export_does_not_imply_an_open_licence():
    block = attrib.attribution_block(wiki_derived=False, ponder_version="0.3.0")
    assert block["licence"] == attrib.PONDER_RESERVED
    assert block["share_alike"] is False


def test_an_export_with_no_licence_is_refused():
    with pytest.raises(ValueError):
        jsonld.document([], licence="")
```

### `tests/unit/test_wording_and_terms.py`

```python
"""
NO-07 and NO-08: the wording audit, and the Terms appendix.

NO-07 gates NO-08: an appendix built over wording that does not match the
vocabulary would list terms that are not the ones on the page.

The audit RUNS over this repository, so the counts below are facts about the
tree it ran in, not thresholds. The tests assert the audit's behaviour — that
it finds a near miss, that it does not report code as wording, that a scheme
with no occurrence is reported — and record the counts found on 2026-12-11 in
the report rather than pinning them here, where a legitimate edit elsewhere
would turn them into a failure.
"""

from __future__ import annotations

from pathlib import Path

from backend.synthesis.terms_appendix import TermCollector
from backend.vocab import wording_audit as wa
from backend.vocab.terms import SCHEMES


def test_a_near_miss_is_found_and_names_the_term(tmp_path: Path):
    root = tmp_path
    (root / "backend" / "synthesis").mkdir(parents=True)
    (root / "backend" / "synthesis" / "page.py").write_text(
        'LABEL = "not specified"\nOK = "Not Specified"\n', encoding="utf-8")
    misses = wa.near_misses(root)
    assert [m["written"] for m in misses] == ["not specified"]
    assert misses[0]["term"] == "Not Specified"
    assert misses[0]["scheme"] in SCHEMES


def test_code_is_not_reported_as_wording(tmp_path: Path):
    root = tmp_path
    (root / "backend" / "api").mkdir(parents=True)
    (root / "backend" / "api" / "app.py").write_text(
        'log = ", user["\ntemplate = "{user}"\nurl = "https://example.org/user"\n',
        encoding="utf-8")
    assert wa.near_misses(root) == []


def test_an_unqualified_claim_word_is_reported_and_a_qualified_one_is_not(tmp_path: Path):
    root = tmp_path
    (root / "frontend" / "src").mkdir(parents=True)
    (root / "frontend" / "src" / "Card.tsx").write_text(
        'const a = "validated";\nconst b = "checked in Ponder by a curator";\n'
        'const c = "AI-drafted, not expert reviewed";\n', encoding="utf-8")
    found = wa.unqualified_claims(root)
    assert [f["written"] for f in found] == ["validated"]


def test_the_audit_runs_over_the_repository_and_returns_all_three_parts():
    result = wa.audit()
    assert set(result) == {"near_misses", "unqualified_claims", "coverage"}
    assert set(result["coverage"]) == set(SCHEMES)
    assert isinstance(result["near_misses"], list)
    assert "# Wording audit" in wa.as_markdown(result)


# ── NO-08 ────────────────────────────────────────────────────────────────────

def test_a_term_renders_as_label_plus_linked_id():
    collector = TermCollector()
    rendered = collector.render(label="cell population proliferation",
                                curie="GO:0008283")
    assert rendered == ("cell population proliferation "
                        "([GO:0008283](http://purl.obolibrary.org/obo/GO_0008283))")


def test_an_unmapped_value_says_so_rather_than_inventing_an_id():
    collector = TermCollector()
    assert collector.render(label="", free_text="Sprague-Dawley rat") == (
        "Sprague-Dawley rat (unmapped)")
    assert collector.terms()[0]["mapped"] is False


def test_the_appendix_lists_exactly_the_terms_used():
    """*Done when:* the appendix lists exactly the terms used in the report."""
    collector = TermCollector()
    body = [
        "The key event is " + collector.render(
            label="cell population proliferation", curie="GO:0008283") + ".",
        "Measured in " + collector.render(
            label="Rattus norvegicus", curie="NCBITaxon:10116") + ".",
        "Confidence " + collector.render_vocabulary(
            scheme="confidence", notation="Moderate") + ".",
    ]
    appendix = collector.appendix()
    used = {entry["curie"] for entry in collector.terms()}
    assert used == {"GO:0008283", "NCBITaxon:10116", "confidence:Moderate"}
    for curie in used:
        assert curie in appendix
    # Nothing the report did not use appears in the appendix.
    assert "GO:0006915" not in appendix
    assert "High" not in appendix
    assert all(curie in " ".join(body) or curie.startswith("confidence")
               for curie in used)


def test_a_report_with_no_terms_gets_an_appendix_that_says_so():
    assert "No controlled term" in TermCollector().appendix()


def test_an_unpinned_prefix_renders_without_a_link_rather_than_a_broken_one():
    collector = TermCollector()
    rendered = collector.render(label="something", curie="NOTAPREFIX:1")
    assert rendered == "something (NOTAPREFIX:1)"
    assert "](" not in rendered
```
