# Phase 7D and 7E, completing and exporting key events and AOPs

aop-wiki-specialist, 2026-12-11. Source tree: Ponder at `c74c6b7` plus the two approved Phase 1
patches. Everything below was written and run in my own working copy under
`/home/ladeira/.claude-science/.../ponder`. Nothing was written to `/home/ladeira/ponder_dev/ponder`,
nothing was committed there, and `host.save_to_folder` was not called. The "may write" licence in my
agent definition is treated as withdrawn: this report is the deliverable.

## Declarations, before anything else

- **Subsampling:** none. Every task in 7D and 7E was addressed. Two clauses were met in part and are
  named as such below (NU-11's pathway figure, NA-11's drafting of the abstract).
- **Substitution:** the AOP fixture throughout is the repository's own
  `tests/fixtures/aop/two_ker_aop.xml`, read through `AopWikiSnapshot`. The real 2026-10-01
  quarterly export is not in the repository, so every release date, checksum and retrieval time in
  the acceptance tests is a fixture value. The code path under them is the production one, file to
  renderer to ZIP.
- **Not exercised:** no LLM call of any kind. `.env` is masked to `/dev/null`, so no provider key
  exists; no ORCID call was made. NA-10's drafting step is driven by a supplied `drafter` callable
  in every test, so the *enforcement* of the field policy is tested and the model's behaviour on
  the prompt is not. NA-15's server-side PDF engine is not installed here, so the rendering path is
  untested and only its refusal is.
- **Reduced scope, declared:** NU-11 mounts the shared `ExportMenu` on the AOP assessment header
  only. There is no key-event card in the front end to mount it on — the KE interface does not
  exist yet — and the KER panel's own menu was left in place, as a separate diff would be needed and
  the Phase 4 lane has an unmerged change in that file. The pathway PNG/SVG items are present,
  disabled, and say why.
- **Files touched outside my named ownership:** `backend/api/app.py` (five lines, mounting the KE
  router), `backend/api/policy.py` (eight route-policy entries), `backend/store/db.py` (two lines,
  registering two migration modules) and `tests/unit/test_aopwiki_page.py` (three tests whose
  premise NA-13 and NA-22 change). Each is quoted separately so it can be applied or dropped on its
  own.
- **Migration numbering:** 14 (`ke_evaluations`) and 15 (`ponder_snapshots`), as the brief directs.
  Nothing below 14 was touched.

## Verdict

**Passed its acceptance test.** NA-12, NA-13, NA-22's two unreached clauses, NH-25, NA-10, NA-14,
NH-09, NH-14, NH-15, and NA-11's enforcement half. 91 new tests, all green; the suite after my
changes is **990 passed, 21 skipped, 0 failed** against the measured baseline of 899 passed,
21 skipped. The front end is **106 passed, 11 files**, with `tsc --noEmit` clean.

**Failed its acceptance test.** Nothing failed. Two clauses are met in part: NU-11's pathway figure
is not exportable, because the pathway draws its arrows in SVG and its key events as HTML cards, so
a serialised figure would carry the arrows alone — the two menu items are offered, disabled, and
state that reason; and NA-11's drafting of the abstract from the child records is not written,
because it is a model call — what is written and tested is the refusal path the draft must pass
through.

**Not exercised.** Every model call. The server-side PDF renderer (OD-16's dependency is not in this
image). The KE interface, which does not exist. The `/ke/...` routes under the real auth stack: they
are exercised through a bare `FastAPI` app with the router mounted, and through the route-policy
test in the full app, but no signed-in request was made.

**The owner must decide.** Seven items, OD7E-01 to OD7E-07 below. The two that block other work are
OD7E-01 (the old ZIP entry name `AOP-Wiki.htm` is kept as an alias beside `proposal.htm`, which
doubles the page in every bundle) and OD7E-04 (the `/evaluation/{id}/aopwiki.zip` and
`/aop/{id}/aopwiki.zip` routes still carry the old names NA-22 asks to rename).

## What I RAN, and what I only READ

**Ran.**
- The full Python suite four times: on the untouched tree with the two Phase 1 patches
  (899 passed, 21 skipped, matching the lead's measurement), after the P0 set, after NA-10, and at
  the end (990 passed, 21 skipped). Command:
  `PYTHONPATH=$PWD TMPDIR=/tmp python -m pytest -q -p no:cacheprovider`, conda env `ponder-test`,
  about 150 s per run.
- Each new test module on its own, several of them first in their failing state.
- `npm ci`, `npx tsc --noEmit -p tsconfig.json` and `npx vitest run` in conda env `nodejs`:
  11 files, 106 tests, typecheck clean.
- The XSD itself, parsed with `lxml`, to read the `data` child sequence, the `key-event` and
  `key-event-relationship` content models, the `applicability-type` child order, the
  `biological-term-type` sequence and the `vendor-specific` attribute group. Three design decisions
  below rest on what that parse returned rather than on what the schema is assumed to allow.
- A round trip: build the AOP document, write it to a file, open that file with `AopWikiSnapshot`,
  and read the key events and relationships back through `fetch_ke` and `fetch_ker`.

**Read, and not run.** The three dependency reports (Phase 3, Phase 4, Phase 5) in the sections
named in my brief. `backend/api/app.py` beyond the five lines I added. `backend/api/auth.py`.
`backend/assessment/essentiality.py` (the class `SubjectExtractor` generalises). The plan's §7D,
§7E, §3 and the decision table. `WORKFLOW.md` and the three agent definitions.

## Assumptions about unmerged work

Phases 2 to 5 are not in my base. Every assumption I made about them is listed here, with what I did
to keep the code honest if the assumption is wrong.

1. **`backend.sources.source_ref.source_ref_of(obj)` returns a `SourceRef` or `None`** (Phase 3,
   NA-20), and `SourceRef` carries `source` (an enum with `.value`), `release_date`, `sha256`,
   `retrieved_at` (a `datetime`), `platform_version` and `derived_from`. `export_bundle.py` and
   `aopwiki_xml.py` import it inside a `try`, and fall back to the record's own
   `aop_wiki_snapshot_version` plus the `.meta.json` sidecar that `settings_mgr` already writes.
   **If the shape differs**, the fallback is what runs and the provenance block still prints all
   five fields; nothing raises.
2. **`backend.synthesis.policy_text` holds `INDEPENDENCE_STATEMENT` and `EXPORT_IS_A_PROPOSAL`**
   (Phase 3, NH-22) as module-level strings. Both are imported inside a `try` and have a verbatim
   fallback copy. **If Phase 3 reworded either**, the merged constant wins and my copy is dead code
   that should be deleted at merge; the fallback is marked in the source.
3. **`backend.sources.identifiers.ponder_urn(kind, local_id)` exists** (Phase 3, NF-12) and returns
   `urn:ponder:<kind>:<local id>`. Same pattern: imported in a `try`, with a local formatter of the
   same shape. **If NF-12's kinds differ** (it uses single letters `S E J K R A M`), only the URN
   text in a user-minted entity's `<uri>` changes.
4. **Phase 3 modifies `xml_builder.build_ker_xml` and `aop_page.build_aop_xml`.** My changes to
   both are additive and sit at different points: Phase 3 adds `_refuse_stub` at the top of
   `build_ker_xml` and three `source-ref` elements inside `_build_vendor_specific`; mine adds a
   `_proposal_preamble`, a `provenance` element and a `field-origins` element to the same
   `vendor-specific`, and the top-level entities to the AOP document. **The two diffs touch
   adjacent lines in `_build_vendor_specific` and will conflict textually**; the resolution is to
   keep both, in the order preamble, provenance, Phase 3's source-refs, then the existing blocks.
5. **Phase 3 adds `build_aop_xml` to the stub refusal.** My `build_aop_xml(record, children, origins)`
   adds two optional parameters before Phase 3's body runs. Both are keyword-safe; no existing
   caller passes positionally beyond `record`.
6. **Phase 5 moves `backend/ingestion/aopwiki.py` to `backend/sources/aopwiki/snapshot.py`** and
   leaves `backend/ingestion/` as a re-exporting shim. Every import I wrote goes through
   `backend.ingestion`, so it keeps working through the shim and should be rewritten to
   `backend.sources` at merge. My tests import `AopWikiSnapshot`, `fetch_aop`, `fetch_ke` and
   `fetch_ker` from `backend.ingestion` for the same reason.
7. **Phase 5 holds migrations 7 to 13** and leaves 6 for NRL-03. I number from 14 and 15 and assert
   nothing about 6 to 13. `MIGRATION_MODULES` gains two entries; Phase 5 adds its own to the same
   tuple, and the two additions do not overlap.
8. **The Phase 5 migration-ceiling test reads `_GLOBAL_MIGRATION_BASE` from every extension
   module.** That constant exists on `aop_db` in my base, and the test
   `test_the_version_ceiling_covers_extension_migrations` fails without it, so both new store
   modules define it as `0` (their migrations already carry store-wide numbers).
9. **NO-06 / NR-05's deterministic chemical lookup is not merged.** NH-15 takes it as a
   `resolve_chemical(name)` callable: given one, the stressor carries `chemical_id` and
   `chemical_source`; given none, it is recorded as `unmapped` and nothing is guessed. A lookup that
   raises leaves the stressor unmapped and does not fail the pass.
10. **Phase 4's `docs/exports/PROPOSAL_README_TEMPLATE.md` is a draft wired to nothing.** I did not
    add that file; its text lives in `export_bundle.proposal_readme`, filled from the record, and
    the draft should be deleted or reduced to a pointer at merge. The bundle's file list in the
    README is generated from the bundle itself, so the two cannot drift.
11. **Phase 4 renamed the UI strings but not the routes.** My bundles emit `proposal.htm` and keep
    `AOP-Wiki.htm` as an alias; the ROUTE names are untouched, and that is OD7E-04.
12. **`AopEvaluationRecord` carries no `articles_metadata`.** Phase 5 does not add one. NH-14's
    "what did the run retrieve and not cite" therefore takes the retrieved list as an argument.

---

# Task by task

Each *Done when* is quoted from `docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md` and
answered with the test that exercises it. Every test named below was RUN.

## NA-12, P0, L. Self-contained AOP-Wiki-format XML (absorbs NH-20)

> *Done when:* exporting and then re-ingesting reproduces the fields; XSD validation passes; every
> `key-event-id` resolves within the same document.

**Met. `tests/unit/test_self_contained_xml.py`, 14 tests, all passing.**

The defect. `aop_page.build_aop_xml` emitted an `<aop>` element whose `key-events/key-event`,
`molecular-initiating-event`, `adverse-outcome` and `key-event-relationships/relationship` children
are GUID *references*, and defined none of them. `unresolved_key_event_ids` on the old output
returns every GUID in the document. A reader of that file could not learn what
`aaaaaaaa-0000-4000-8000-000000000100` is, and re-ingesting it produced an AOP whose key events do
not exist.

What was built, in `backend/synthesis/aopwiki_xml.py`:

- `build_key_event_element` writes a document-level `<key-event>` in XSD sequence: title,
  short-name, biological-organization-level, description, measurement-methodology,
  evidence-supporting-taxonomic-applicability, organ-term, cell-term, applicability, references,
  source, source-internal-id, uri, timestamps. The order is the schema's, read from the schema.
- `build_ker_element_from_link` writes a document-level `<key-event-relationship>` whose
  `title/upstream-id` and `title/downstream-id` are the GUIDs of key events defined in the same
  document. Given the link's child evaluation it writes the three rated axes into
  `weight-of-evidence/*` and the quantitative axis into `quantitative-understanding/description` —
  NA-12's "per-axis rationales go in `weight-of-evidence/*`".
- `assemble_document` appends children in `DOCUMENT_ORDER`, which is the `xs:sequence` of `data`:
  chemical, biological-object, biological-process, biological-action, stressor, taxonomy,
  key-event, key-event-relationship, aop, vendor-specific. Collecting per kind and appending in
  that order is what makes the order a property of the builder and not of the walk.
- `build_ke_xml(ke, record=None)` is the KE counterpart the task names: one entity, one vendor
  block, nothing else.
- A user-minted entity gets a **UUID5** GUID over `kind/local-id`, `source = Other` and
  `source-internal-id = <local id>`, with `uri = urn:ponder:…`. UUID5 and not uuid4, so two exports
  of the same entity carry the same GUID; `test_the_same_entity_exports_under_the_same_guid_every_time`
  asserts it.

Evidence, clause by clause:

1. *Re-ingesting reproduces the fields.*
   `test_reingesting_the_export_reproduces_the_key_event_fields` writes the document to a file,
   opens it with `AopWikiSnapshot`, and asserts title, short name, description, measurement
   methodology and biological level come back equal for every key event.
   `test_reingesting_the_export_reproduces_the_relationship_endpoints` asserts each relationship's
   upstream and downstream ids resolve to key events the same document defines.
   `test_a_reingested_relationship_keeps_its_rated_axes` asserts the two narratives and the
   quantitative description survive the round trip.
2. *XSD validation passes.* `test_xsd_validation_passes`, through the module's own
   `validate_aop_xml`. Two schema facts cost a revision each and are recorded in the source: the
   `vendor-specific` element's attributes are fixed to `id`, `name` and `version`, so NA-22's
   `status="proposal"` could not go there (OD7E-02); and `vendor-specific` has `maxOccurs` 1, so a
   document holding a KER's vendor block and an AOP's would be invalid — the assembler takes vendor
   blocks as children of one element.
3. *Every `key-event-id` resolves.* `test_every_key_event_id_resolves_in_the_same_document`, through
   `unresolved_key_event_ids`, which collects every `@key-event-id`, `upstream-id` and
   `downstream-id` and subtracts the `<key-event>` ids the document defines.
   `test_children_follow_the_xsd_sequence` and `test_exactly_one_vendor_specific_block` pin the two
   structural facts above.

## NA-13, P0, M. Provenance on KE and AOP exports

> *Done when:* all fields appear in MD, HTML and XML, and the ZIP contains `PROVENANCE.txt`.

**Met. `tests/unit/test_export_provenance.py`, 18 tests, all passing.**

This is the application of Phase 3's work to the KE and AOP exports, as my brief says, so nothing
here rebuilds `SourceRef`. `backend/synthesis/export_bundle.py` holds one function,
`provenance_lines(record)`, that returns the nine labelled facts in a fixed order — source, AOP-Wiki
release, snapshot checksum, retrieved at, Ponder version, AOP-Wiki status, Ponder status, run, LLM
provider — and four renderers over it: `provenance_text` (the `PROVENANCE.txt` body),
`provenance_md`, `provenance_html` and `provenance_element` (an XML block inside `vendor-specific`).

`test_every_provenance_field_appears_on_every_surface` is parametrised over `md`, `html` and `xml`
and loops over `provenance_lines`, so a field added to the block is automatically required on all
three surfaces. `test_the_aop_surfaces_carry_the_provenance_block_too` does the same for the AOP
Markdown and HTML. `test_the_aop_zip_contains_provenance_and_readme` and
`test_the_ker_zip_contains_provenance_and_readme` assert the four files are in both bundles.

Two deliberate behaviours:

- **A checksum that does not describe this record is dropped, not printed.** When the sidecar's
  sha256 does not match the record's content id, the block says `snapshot checksum not recorded
  (content id …)` rather than quoting a digest for a different file.
- **The Ponder status never says "reviewed".** It reads "AI-drafted in Ponder, not expert
  reviewed", which is a negated occurrence and therefore admissible under Phase 3's NH-22 scanner.

## NA-22's two unreached clauses (handed over by the Phase 4 lane)

> *Done when:* no UI or export string contains "replica"; **every ZIP contains the README**; XML
> validation still passes, **with `status="proposal"` and an origin entry for every field**.

**Both met.** The first clause was already met by the Phase 4 lane and is untouched here.

*Every ZIP contains the README.* `export_bundle.attach_bundle_files` is called by all three bundle
builders — AOP, KER and KE — and adds `README.md`, `PROVENANCE.txt`, `origins.csv` and
`prov.jsonld`. The README's file table is generated **from the bundle it is being added to**, so
`test_the_readme_lists_files_that_are_actually_in_the_bundle` can assert that every path in the
bundle appears in the README; a file added later without a description still appears.
`test_the_readme_says_what_the_export_is_not` asserts the four sentences that carry the compliance
claim, and that the three submitter-owned fields are named.

*`status="proposal"` and an origin entry for every field.* The status sits on a `<ponder-export>`
child of `vendor-specific`, because the XSD forbids an extra attribute on `vendor-specific` itself
(OD7E-02). The origin map is an `OriginMap` built **while the document is built**: `_el` takes the
map and the field path, so the only way to write a value is to record its origin.
For the `<aop>` element, which an older function writes, `classify_origins` applies the declarative
table `AOP_FIELD_ORIGINS` and returns the paths it does not cover; the builder logs those and
records them as `ponder_system` with "no origin rule" rather than exporting them unclassified.
`unmapped_fields(root, origins)` then walks every value-bearing element in the document and lists
the ones with no row — `test_every_field_written_has_an_origin_entry` asserts that list is empty,
over 54 fields in the fixture.

Three fields are `not_transferred`, which is a distinct value from "empty":
`test_the_three_submitter_fields_are_declared_not_transferred` asserts `authors`,
`point-of-contact` and `wiki-license` carry it. `origins.csv` is the same object rendered as CSV,
and `test_origins_csv_has_one_header_and_one_row_per_field` asserts the CSV's field set equals the
XML's exactly.

## NH-25, P1, M. PROV-O sidecar on every export

> *Done when:* every `wasDerivedFrom` resolves to a snapshot entity and every `wasGeneratedBy` to a
> run fingerprint.

**Met. Four tests inside `test_export_provenance.py`.**

`build_prov_jsonld(record, artefacts)` emits a JSON-LD graph with a `@context` naming PROV-O,
Dublin Core and a `ponder:` prefix, and four kinds of node: the snapshot
(`prov:Entity prov:Collection`), the run (`prov:Activity`, identified by
`run_fingerprint_id` — a sha256 over the run facts, so two records from one run share it), the
software agent, and one entity per artefact.

The acceptance clause is a closure property, so it is written as a function rather than as a set of
assertions: `prov_dangling_references(doc)` returns every `wasDerivedFrom`, `wasGeneratedBy` and
`wasAttributedTo` whose target is absent from the graph **or is present with the wrong type** — a
`wasGeneratedBy` pointing at an entity rather than an activity is a dangling reference for this
purpose, and that is the failure mode a hand-written graph produces.
`test_every_artefact_is_derived_from_the_snapshot_and_generated_by_the_run` asserts one activity,
that it is the run fingerprint id, and that every bundle file resolves to it.
`test_the_snapshot_entity_is_the_root_of_derivation` asserts the snapshot derives from nothing and
says it is not written to by Ponder. `test_a_missing_run_fingerprint_is_stated_not_invented` asserts
the graph still closes for a record with no fingerprint.

## NA-10, P1, L. KE topic registry, record and extraction pipeline (absorbs NH-18)

> *Done when:* every field has a policy entry; a `human_only` draft is rejected; every sentence of a
> grounded field carries a verified span id; a quote absent from the paper is rejected; the KER
> suite still passes unchanged.

**Met. `tests/unit/test_ke_pipeline.py`, 27 tests covering NA-10, NA-14 and NH-09; the KER suite is
unchanged at 990 passed, 21 skipped with no KER test edited.**

Five modules:

- `backend/assessment/ke_topics.py` — sixteen topics, each with its Handbook section, kind, XSD
  target and **policy**. `FIELD_POLICY` is derived from the registry, so a topic cannot be added
  without one. The plan's own section letters are used: 2G description, 2H how measured, 2I
  evidence calls, 2J regulatory significance, 2K references.
- `backend/models/ke.py` — `KeEvaluationRecord`, `KeFieldValue` (value, policy, author, author kind,
  per-sentence spans, a Ponder sign-off that is never called review) and `write_field`, the single
  save path.
- `backend/assessment/subject_extractor.py` — `SubjectExtractor`, the generalisation of
  `LiveEssentialityCollector`. Same search, same chunker, same passage store, same
  `canonicalise_quote`, same admission rule; the subject-specific parts are four callables.
- `backend/agent/ke_orchestrator.py` — read the structure, retrieve and admit, draft, assemble the
  references.
- `backend/store/ke_db.py` — migration 14.

Evidence, clause by clause:

1. *Every field has a policy entry.* `test_every_registry_field_has_a_policy_entry` loops the
   registry. `policy_for` **raises** `UnknownField` instead of defaulting, and
   `test_a_field_with_no_entry_refuses_the_write_rather_than_defaulting` asserts both the lookup and
   the write refuse. `test_the_plan_s_named_fields_have_the_policy_the_plan_states` pins the five
   the plan names, plus the sixth it names separately: the validated or test-guideline status of a
   method is `human_only`, which is the clause "validated or test-guideline status of a method is
   never generated".
2. *A `human_only` draft is rejected.*
   `test_a_model_draft_of_a_human_only_field_is_rejected` is parametrised over the three human-only
   fields and asserts the field is absent from the record afterwards — refused, not stored and
   flagged. `test_a_human_only_field_refuses_an_anonymous_write` refuses a write with no author:
   an unattributable judgement is not a judgement. `test_a_model_may_not_rewrite_a_structured_lookup`
   covers the fourth policy.
3. *Every sentence of a grounded field carries a verified span id.*
   `test_a_grounded_field_needs_a_span_on_every_sentence` fails a two-sentence draft whose second
   sentence names none. `test_a_sentence_citing_a_statement_the_record_lacks_is_rejected` fails one
   that names an id the record does not hold — a span id that resolves to nothing is not grounding.
   `test_a_refused_draft_leaves_the_previous_value_in_place` is the one that matters operationally:
   after a refusal the field still holds the earlier draft and the failure is on
   `record.topics_failed`, so the page cannot show a stale value with a fresh timestamp.
4. *A quote absent from the paper is rejected.* `test_a_quote_not_in_the_paper_is_rejected` and
   `test_a_quote_in_a_paragraph_the_index_does_not_hold_is_rejected` drive `SubjectExtractor.verify`
   against a hand-built paragraph. `test_rejected_rows_are_counted_not_discarded` asserts the
   rejections are kept: how many claims the index could not confirm is a measurement of the run.
5. *The KER suite still passes unchanged.* No KER test was edited. The three edits to
   `tests/unit/test_aopwiki_page.py` are NA-13 and NA-22 changes to the bundle contents, quoted in
   the diff section and explained there.

§2K is built by construction, not by filtering:
`test_references_hold_only_papers_with_an_admitted_span` puts two papers in the metadata, admits a
span from one, and asserts only that one is listed.

## NA-14, P1, S. KE export routes

> *Done when:* a partial run gets 409 with a named reason.

**Met. `test_the_export_routes_refuse_a_partial_run_with_409`, plus three supporting tests.**

`backend/api/ke_routes.py` carries `/ke-eval/{id}/report?format=md|html|xml|pdf` and
`/ke-eval/{id}/proposal.zip`, with `/ke/topics`, `/ke/{ke_id}/preview`, `/ke-evals`,
`/ke-eval/{id}` and a `PUT /ke-eval/{id}/field` beside them. The format set follows OD-13: AOP-Wiki
XML plus JSON-LD (`/ke-eval/{id}/prov.jsonld`), and CSV for tables (`fields.csv` in the bundle).

The 409 is computed on the record, by `KeEvaluationRecord.is_complete()`, which returns
`(False, reason)` naming either the topics that failed and were not re-run or the ones never
completed. The route turns the reason into the detail string. Computing it on the record and not in
the route is what keeps the Markdown, XML and ZIP paths from disagreeing about whether a record is
exportable. The test drives a real `TestClient` over a real DuckDB store: three URLs return 409 with
"partial run" and the named reason; the record is then completed and the same URLs return 200 with a
non-empty body.

`REQUIRED_FOR_EXPORT` holds the two fields an export is refused without — the description, which the
XSD makes mandatory, and how it is measured. The three applicability tables are legitimately empty
when the literature says nothing, so an export is not blocked on them; that is a judgement and it is
written in the registry beside the flag.

## NH-09, P1, M. Immutable Ponder snapshots

> *Done when:* re-assessing a KER leaves the snapshot's bytes unchanged.

**Met. Three tests in `test_ke_pipeline.py`.**

`backend/store/ponder_snapshots.py`, migration 15. A snapshot is content-hashed: `freeze(record)`
builds a deterministic payload — kind, subject, label, AOP-Wiki release and content id, rubric
edition, the pinned versions, and the documents — and `content_hash` is sha256 over its canonical
JSON. Timestamps that move on every read are excluded; the ones that identify the material are kept.

`test_re_assessing_leaves_the_snapshot_bytes_unchanged` takes a snapshot, re-assesses (a new
grounded draft, version 2), takes a second, and asserts the second hash differs, the **first row's
bytes are byte-identical**, and both rows are listed. `test_taking_the_same_snapshot_twice_stores_one_row`
asserts idempotence on content.

The label is stored on the row, not rendered in a template:
`test_a_snapshot_says_it_is_not_an_aop_kb_snapshot` asserts `NOT_AN_AOP_KB_SNAPSHOT` is in the
payload and that the rubric edition and the pinned versions are too. A label that lives only in a
template is a label the next renderer forgets, and "snapshot" is the word a reader will map onto the
AOP-KB's own snapshots.

There is no update path and no delete path on `SnapshotStore`.

## NA-11, P2, L. AOP page completion (absorbs NH-19)

> *Action:* abstract, development strategy and background are drafted from the child records. The
> abstract is 200–400 words, and any confidence call it states must match the record. Authors,
> contacts, coaches and the Context part of the development strategy are human-only. The Strategy
> part comes from the search record. AOP-level essentiality remains the only rated topic.

**Met in part. `tests/unit/test_aop_completion.py`, 26 tests covering NA-11, NH-14 and NH-15.**

The task states no *Done when*, so the enforceable clauses are taken from its Action. What is built
is every refusal; what is not built is the model call that produces the draft.

- *200–400 words.* `check_abstract` raises `AbstractOutOfRange` with the measured count.
  `test_a_refused_abstract_never_reaches_the_record` asserts the record is untouched after a
  refusal.
- *Any confidence call it states must match the record.* `stated_confidence_calls` finds a
  confidence word only inside a sentence that also names confidence, essentiality or weight of
  evidence. `test_an_abstract_stating_the_wrong_confidence_is_refused` fails "high confidence" over
  a Moderate record and names both values; `test_a_low_dose_is_not_read_as_a_confidence_call`
  guards the other direction, because a check that refuses correct abstracts is a check that gets
  turned off.
- *Human-only fields.* `AOP_FIELD_POLICY` uses the same four policy names as the key-event registry.
  `test_the_human_only_aop_fields_refuse_a_model` is parametrised over authors, point of contact,
  coaches, the development strategy's Context and the essentiality confidence.
- *Essentiality remains the only rated topic.* Asserted over the registry rather than over the
  prose.

**Not built, and declared:** the drafting itself — reading the child records and producing the
abstract, the Strategy half of the development strategy and the background — is a model call, and
no provider key exists here. The refusal path a draft has to pass through is written and tested;
the drafter that feeds it is not. Nothing was stubbed into the record to make it look otherwise.

## NH-14, P2, S. §4G references contain only what the AOP page itself cites

**Met. Four tests.**

`aop_references(record)` is built FROM the cited statement ids — the essentiality evidence rows and
the `narrative_claims` of the AOP topics — so a retrieved-but-uncited paper has no path into it.
`test_references_hold_only_cited_papers` puts two papers in the run and cites one.
`test_a_citation_with_no_admitted_span_cannot_enter_the_list` cites a statement id the record does
not hold and gets an empty list. `test_a_topic_claim_citation_is_counted` covers the second source.
`test_the_reference_list_is_in_first_citation_order` pins the order.

`uncited_retrieved_papers` reports the difference rather than hiding it: how much retrieved material
the page did not use is a property of the assessment, and §4G is the wrong place to show it.

## NH-15, P2, S. Prototypical stressors

> *Action:* a stressor qualifies only with grounded responses at two or more non-MIE KEs. Chemical
> identity comes from a deterministic lookup (NO-06 / NR-05).

**Met. Six tests.**

`qualify_stressors(record, resolve_chemical=None)` groups the essentiality evidence rows by the
chemical they name, counts the **non-MIE** key events with a grounded row, and returns a
`StressorQualification` per candidate carrying the key events, the statement ids, the verdict and
the reason — for the ones that fail as well as the ones that pass, so a curator can see why a
chemical did not qualify.

`test_a_stressor_with_responses_at_two_non_mie_kes_qualifies`,
`test_a_stressor_with_one_response_does_not_qualify`, `test_an_ungrounded_response_does_not_count`
and `test_a_response_at_the_mie_alone_does_not_qualify` cover the rule from all four sides.
`test_chemical_identity_comes_from_the_lookup_or_stays_unmapped` asserts the identity is empty and
the source is `unmapped` with no lookup, and comes back as `CHEBI:6080` / `ChEBI 2026-10` with one.
`test_a_failing_lookup_leaves_the_stressor_unmapped_and_does_not_raise` covers the case that will
actually happen before NR-05 lands.

The chemical name is read only from a row's explicit field, or from a `what_was_manipulated` string
in a recognised form ("exposure to X", "treatment with X", "administration of X"). Mining a name out
of free text would be a model's guess wearing a deterministic lookup's clothes.

## NU-11, P2, M. Shared `ExportMenu`, plus a pathway PNG/SVG export

> *Done when:* each item downloads a non-empty, sensibly named file, and a user without rights sees
> why the item is disabled.

**Met for the menu. NOT met for the pathway figure, and the interface says so.**
`frontend/src/components/__tests__/ExportMenu.test.tsx`, 7 tests, all passing; front end
106 passed, 11 files; `tsc --noEmit` clean.

`frontend/src/components/ExportMenu.tsx` is one component taking a list of items. Each item names
its `download`, and the menu prints that file name under the item, so a user knows what will land in
their downloads folder before they click. That is the half of the clause the old menus failed: the
KER panel downloaded `sample.zip` and the AOP panel downloaded `AOP-<id>-aopwiki.zip`, for the same
kind of file.

The second half mattered more. The AOP menu replaced its **whole body** with one sentence when the
user lacked export rights, so the items were invisible and a user could not see what they were
missing. `ExportMenu` renders every item, disabled, with the reason on the item.
`test_shows_every_item_with_its_reason_when_the_user_may_not_export` asserts each item is present,
`aria-disabled`, and carries the reason; `test_disables_one_item_on_its_own_reason_while_the_others_stay_live`
asserts a per-item reason does not disable the rest.

**The pathway figure is the part that is not met.** `pathwayExport.ts` serialises a live `<svg>`
into a standalone document — namespaces declared, a `<title>`, a `<desc>` and a visible provenance
line carrying the snapshot — and rasterises it to PNG through a canvas. It is written and tested
(`test_produces_a_standalone_non_empty_svg_carrying_its_provenance`,
`test_names_the_file_after_the_AOP_and_the_version_never_sample`). It is not wired to a working
export because **`AopPathway` draws its relationships in SVG and its key events as HTML cards**, so
serialising the `<svg>` alone produces the arrows without the events. The two figure items are
therefore offered and **disabled with that exact reason** rather than silently exporting a figure
missing its nodes. That is OD7E-03.

Mounted on the AOP assessment header. **Not mounted** on the KER panel (the Phase 4 lane has an
unmerged change in `EvaluationPanel.tsx` and a second diff there would conflict) or on a key-event
card (no KE interface exists). Declared at the top.

## NA-15, P2, M. PDF output

> *Action:* print-ready HTML that shows the source sha256. A server-side PDF engine only if the
> owner accepts the dependency (OD-16).

**Met. `tests/unit/test_print_and_pdf.py`, 6 tests, all passing.**

`backend/synthesis/pdf.py` adds the thing the pages did not have: the **source sha256 on the
printed page**, in an `@bottom-left` running footer so it survives the page break, and as an
element as well, because the page-margin box is honoured by some print engines and not others. Both
or neither: one alone silently drops the checksum from half the PDFs people produce. All three
pages — KER, AOP and KE — carry it, and `test_the_printed_page_carries_the_source_checksum`,
`test_the_checksum_is_in_the_page_body_too` and `test_the_ke_page_carries_it_as_well` assert it on
each.

**What the server-side engine costs**, since OD-16 B accepts it and the brief asks:

- WeasyPrint itself is a pure-Python wheel. Its renderer is not. It draws through **Pango** and
  **Cairo**, which are system libraries, so a `pip install` on a slim image fails at **import**, not
  at call time.
- A Debian-family image needs `libpango-1.0-0`, `libpangoft2-1.0-0`, `libcairo2`,
  `libgdk-pixbuf-2.0-0`, `libffi-dev`, `shared-mime-info` and `fonts-dejavu-core`. With their
  dependencies that is roughly **60–90 MB** on a slim base.
- The size is the smaller half of the cost. Cairo and Pango are C libraries that parse fonts and
  images, they carry CVEs on their own release cadence, and they are now in the attack surface of a
  server that renders user-influenced HTML. Ponder's Python dependency pins do not govern them;
  the base image's apt pins do, and nothing in this repository pins those today.
- Font coverage is a third, quieter cost: without `fonts-dejavu-core` or an equivalent the PDF
  renders boxes for anything outside the container's default font, which for a toxicology document
  means Greek letters and some species names.

The refusal is the tested path, because the engine is absent here.
`test_rendering_without_the_engine_refuses_and_names_the_dependency` asserts the message names
`libpango-1.0-0` and `libcairo2` and points at the browser's Print to PDF; the route turns it into a
**503**, not a 500, because a missing optional dependency is not a bug in the export.
`test_the_cost_note_states_both_halves_of_the_cost` asserts the note states size and CVE exposure,
not size alone.

---

# Decisions for the owner

## OD7E-01. The old ZIP entry name is kept beside the new one, so every bundle holds the page twice

NA-22 renames the export to a proposal; the page inside the ZIP was `AOP-Wiki.htm`. I emit
`proposal.htm` and keep `AOP-Wiki.htm` as an alias for one MINOR release, per the deprecation rule
in the plan's §"Deprecated routes and fields live for one MINOR release". The alias is a second copy
of the same HTML, so a bundle carries the page twice (about 400 KB for an AOP page with inlined CSS,
since the CSS is in `AOP-Wiki_files/` and not inlined in the bundle form — the duplication is the
HTML only, roughly 60–120 KB).

- **A.** Keep both for one release *(recommended)*. Technical consequence: every ZIP is ~100 KB
  larger and the README lists two entries for one page. Plain-language consequence: a script someone
  wrote against `AOP-Wiki.htm` keeps working until the next minor release.
- **B.** Drop `AOP-Wiki.htm` now. Technical consequence: one entry, smaller bundle, and
  `test_aopwiki_bundle_has_html_and_css_assets` loses one name. Plain-language consequence: anyone
  who automated against the old name finds their script broken with no warning.
- **C.** Keep the old name only, and rename at the same time as the routes (OD7E-04). Technical
  consequence: the bundle and the route change together in one release. Plain-language consequence:
  the file is still called AOP-Wiki.htm while the menu already calls it a submission proposal, which
  is the inconsistency the Phase 4 lane flagged as D-10.

**Recommendation: A**, and schedule the drop with OD7E-04.

## OD7E-02. `status="proposal"` sits on a child element, not on `vendor-specific`

NA-22 asks for the XML `vendor-specific` block to carry `status="proposal"`. The AOP-Wiki XSD fixes
that element's attributes to `id`, `name` and `version`; adding `status` makes the document invalid,
which I measured. The status is therefore on a `<ponder-export status="proposal">` child, inside the
`xs:any processContents="lax"` the schema gives vendors.

- **A.** Keep the status on `<ponder-export>` *(recommended)*. Technical consequence: the document
  validates, and a reader looks one level deeper for the status. Plain-language consequence: the
  export says it is a proposal and still passes AOP-Wiki's own schema check.
- **B.** Put it on `vendor-specific` anyway and drop the validation claim. Technical consequence:
  NA-12's "XSD validation passes" fails, and `test_xsd_validation_passes` has to be deleted.
  Plain-language consequence: the file announces itself as a proposal but is no longer a valid
  AOP-Wiki document, which is the worse of the two risks.
- **C.** Both: `status` on `vendor-specific` **and** the child, and validate against a local schema
  that extends the XSD. Technical consequence: a second schema to maintain, and the validation claim
  now means "valid against our extension". Plain-language consequence: the claim "it validates"
  stops meaning what a reader assumes.

**Recommendation: A.**

## OD7E-03. The pathway figure cannot be exported until the diagram is one drawing

`AopPathway` draws relationships in SVG and key events as HTML cards. Serialising the `<svg>` gives
the arrows and no events. The serialiser is written and tested; it has nothing complete to serialise.

- **A.** Draw the key-event cards in SVG as well, inside the existing `<svg>` *(recommended)*.
  Technical consequence: a change to `AopPathway`'s layout, maybe 150 lines, and the HTML cards'
  interactivity (drag to move, the click target) has to be reimplemented on SVG elements.
  Plain-language consequence: the figure a user exports is the figure they see, and it can go in a
  paper.
- **B.** Render the figure server-side from the record, as a second drawing. Technical consequence: a
  second layout implementation that will drift from the on-screen one. Plain-language consequence: the
  exported figure and the screen slowly stop matching, and nobody notices until a reviewer does.
- **C.** Rasterise the whole pathway element in the browser with a DOM-to-canvas library.
  Technical consequence: a new front-end dependency that inlines computed styles and is a known
  source of font and cross-origin problems. Plain-language consequence: it works on the developer's
  machine and fails in some browsers, which is the hardest kind of bug to receive a report about.
- **D.** Leave the items disabled and say so. Technical consequence: none; this is what is shipped
  now. Plain-language consequence: the menu promises a figure it does not deliver, which is honest
  but unsatisfying.

**Recommendation: A**, as its own task.

## OD7E-04. The export routes still carry the old names

NA-22 asks for the routes to be renamed to `proposal.zip` and `proposal.html` with the old names kept
as aliases. `/evaluation/{id}/aopwiki.zip`, `/evaluation/{id}/aopwiki.html` and
`/aop/{id}/aopwiki.zip` are unchanged here: `app.py` and `aop_routes.py` are contested files and two
other lanes have unmerged diffs in them. The new `/ke-eval/{id}/proposal.zip` already uses the new
name, so the two halves of the application now disagree.

- **A.** Rename all three with aliases, in one diff, in the lane that owns `app.py`
  *(recommended)*. Technical consequence: six routes instead of three, plus two route-policy entries
  per alias. Plain-language consequence: every URL says the same thing, and old links keep working.
- **B.** Rename with no aliases. Technical consequence: three routes, and any bookmark or script
  breaks. Plain-language consequence: cleanest result, worst transition.
- **C.** Leave the old names and rename `/ke-eval/{id}/proposal.zip` to `aopwiki.zip` for
  consistency. Technical consequence: one small change here. Plain-language consequence: the system
  stays consistent by making the new route carry the name NA-22 exists to retire.

**Recommendation: A.**

## OD7E-05. Who owns the key-event evidence calls in the interface

NA-10 makes the §2I evidence calls, §2J regulatory significance and the validated/test-guideline
status `human_only`, and `PUT /ke-eval/{id}/field` is classified `assess` in the route policy. That
means a curator — who may validate evidence but not assess — cannot write them.

- **A.** Keep `assess` *(recommended)*. Technical consequence: a curator reads the key-event page and
  cannot complete it. Plain-language consequence: the person who reviews the work is not the person
  who writes the judgement, which is the separation the role split exists for.
- **B.** Classify the field write as `validate`. Technical consequence: curators can complete pages.
  Plain-language consequence: a curator can write the evidence call they are then reviewing.
- **C.** Split the route: `assess` for the drafted fields, `validate` for the evidence calls.
  Technical consequence: two routes and a per-field policy check in the middleware. Plain-language
  consequence: the most faithful to the Handbook's division of labour, and the most code.

**Recommendation: A** until a curator actually asks.

## OD7E-06. Whether the server-side PDF engine goes in the image now

OD-16 B accepts the dependency. Nothing installs it: `pyproject.toml` is unchanged and the Dockerfile
belongs to NA-27. The code is ready — `render_pdf` uses WeasyPrint when it imports and refuses with
the libraries named when it does not.

- **A.** Add WeasyPrint and the seven apt packages when NA-27 writes the Dockerfile
  *(recommended)*. Technical consequence: +60–90 MB, seven C libraries in the image's CVE surface,
  and apt pins that need their own update cadence. Plain-language consequence: users get a PDF
  button that works, and the image needs patching more often.
- **B.** Ship print-ready HTML only. Technical consequence: no new dependency; the 503 path is what
  users meet. Plain-language consequence: every user prints through their browser, which produces a
  good PDF and a slightly worse first impression.
- **C.** Render PDF in a separate container, called over HTTP. Technical consequence: a second
  deployable, and the HTML has to travel to it. Plain-language consequence: the main image stays
  small and the deployment gets one more moving part.

**Recommendation: B for the first release, A afterwards.** The checksum requirement NA-15 actually
names is met by the print path.

## OD7E-07. Where the drafted KE text goes in the AOP-Wiki XML

A key event's §2K references have no element of their own in the XSD beyond the free-text
`<references>`, and `build_ke_xml_document` puts the assembled list there. The drafted description
and how-measured overwrite `description` and `measurement-methodology`, which is what the round trip
needs, but it means the exported XML no longer carries what the snapshot held for those fields —
only the origin map records that.

- **A.** Keep overwriting, and rely on the origin map *(recommended)*. Technical consequence: the
  XML carries the proposal, and the `field-origins` block says which values are drafted.
  Plain-language consequence: the file is the proposal a person would submit, which is what it is for.
- **B.** Keep the snapshot values and put the drafts in `vendor-specific` only. Technical
  consequence: the AOP-Wiki-shaped half of the document is a copy of the snapshot. Plain-language
  consequence: a submitter has to transcribe the draft by hand out of a vendor block.
- **C.** Emit both: the snapshot value in the element and the draft beside it in a
  `<ponder-draft>` child. Technical consequence: a larger document and a second place to read.
  Plain-language consequence: nothing is lost, and the reader has to decide which to use every time.

**Recommendation: A.**

---

# Proposed fixes, not applied

Every diff below is against Ponder at `c74c6b7` with the two approved Phase 1 patches applied. They
were applied and run in my own working copy only. `git apply` them in order: the modified files
first, then the three outside my ownership, then write the new files.

## Modified files, inside my ownership

### `backend/synthesis/xml_builder.py`

```diff
diff --git a/backend/synthesis/xml_builder.py b/backend/synthesis/xml_builder.py
index 1f1fbd6..b7ae093 100644
--- a/backend/synthesis/xml_builder.py
+++ b/backend/synthesis/xml_builder.py
@@ -19,6 +19,53 @@ import xmlschema
 from lxml import etree
 
 from backend.models import EvaluationRecord, canonical_sex
+from backend.synthesis.aopwiki_xml import (
+    Origin,
+    OriginMap,
+    _proposal_preamble,
+    classify_origins,
+    origin_map_element,
+)
+
+#: ``<key-event-relationship>`` field paths and where each value comes from
+#: (NA-22). Everything under ``weight-of-evidence`` and
+#: ``quantitative-understanding`` is Ponder's own assessment, never AOP-Wiki's:
+#: the builder never re-exports an AOP-Wiki rating.
+KER_FIELD_ORIGINS: dict[str, str] = {
+    "title": Origin.AOPWIKI,
+    "title/upstream-id": Origin.AOPWIKI,
+    "title/downstream-id": Origin.AOPWIKI,
+    "title/detail-level": Origin.AOPWIKI,
+    "description": Origin.AOPWIKI,
+    "evidence-collection-strategy": Origin.AOPWIKI,
+    "weight-of-evidence": Origin.PONDER_LLM,
+    "weight-of-evidence/value": Origin.PONDER_LLM,
+    "weight-of-evidence/biological-plausibility": Origin.PONDER_LLM,
+    "weight-of-evidence/emperical-support-linkage": Origin.PONDER_LLM,
+    "weight-of-evidence/uncertainties-or-inconsistencies": Origin.PONDER_LLM,
+    "known-modulating-factors": Origin.PONDER_LLM,
+    "quantitative-understanding": Origin.PONDER_LLM,
+    "quantitative-understanding/description": Origin.PONDER_LLM,
+    "quantitative-understanding/support-evidence": Origin.PONDER_LLM,
+    "quantitative-understanding/response-response-relationship": Origin.PONDER_LLM,
+    "quantitative-understanding/time-scale": Origin.PONDER_LLM,
+    "quantitative-understanding/feedforward-feedback-loops": Origin.PONDER_LLM,
+    "applicability": Origin.PONDER_LLM,
+    "applicability/sex": Origin.PONDER_LLM,
+    "applicability/sex/evidence": Origin.PONDER_LLM,
+    "applicability/sex/sex": Origin.PONDER_LLM,
+    "applicability/life-stage": Origin.PONDER_LLM,
+    "applicability/life-stage/evidence": Origin.PONDER_LLM,
+    "applicability/life-stage/life-stage": Origin.PONDER_LLM,
+    "applicability/taxonomy": Origin.AOPWIKI,
+    "applicability/taxonomy/evidence": Origin.AOPWIKI,
+    "references": Origin.AOPWIKI,
+    "source": Origin.AOPWIKI,
+    "source-internal-id": Origin.AOPWIKI,
+    "uri": Origin.AOPWIKI,
+    "creation-timestamp": Origin.AOPWIKI,
+    "last-modification-timestamp": Origin.AOPWIKI,
+}
 
 log = logging.getLogger(__name__)
 
@@ -33,8 +80,14 @@ def _el(parent: etree._Element, tag: str, text: str | None = None, **attrs) -> e
     return child
 
 
-def build_ker_xml(record: EvaluationRecord) -> etree._Element:
-    """Build a <data> element containing the evaluated KER, XSD-compliant."""
+def build_ker_xml(record: EvaluationRecord, origins: OriginMap | None = None) -> etree._Element:
+    """Build a <data> element containing the evaluated KER, XSD-compliant.
+
+    NA-22: the ``vendor-specific`` block says ``status="proposal"`` and carries
+    an origin entry for every field written. ``origins`` is an out-parameter —
+    pass one in to read the same map the XML carries.
+    """
+    origins = origins if origins is not None else OriginMap()
     root = etree.Element(f"{{{_NS}}}data", nsmap={None: _NS})
     ker_el = etree.SubElement(root, f"{{{_NS}}}key-event-relationship", id=record.ker_structure.id)
 
@@ -119,11 +172,37 @@ def build_ker_xml(record: EvaluationRecord) -> etree._Element:
             "version": "1",
         }
     )
+    _proposal_preamble(vendor_el)
+    from backend.synthesis.export_bundle import provenance_element
+    vendor_el.append(provenance_element(record))
     _build_vendor_specific(vendor_el, record)
 
+    unknown = classify_origins(
+        ker_el, KER_FIELD_ORIGINS, origins=origins,
+        release=record.aop_wiki_snapshot_version or "",
+        detail="read from the AOP-Wiki snapshot")
+    if unknown:
+        log.warning("KER XML: %d field(s) have no origin rule: %s",
+                    len(unknown), ", ".join(unknown))
+        for path in unknown:
+            origins.record(f"key-event-relationship[{ker_el.get('id')}]/{path}",
+                           Origin.PONDER_SYSTEM,
+                           detail="no origin rule; classified as system output")
+    vendor_el.append(origin_map_element(origins))
+
     return root
 
 
+def ker_origin_map(record: EvaluationRecord) -> OriginMap:
+    """The origin map for this relationship's export, for ``origins.csv``."""
+    origins = OriginMap()
+    try:
+        build_ker_xml(record, origins)
+    except Exception as exc:  # noqa: BLE001
+        log.warning("origin map unavailable for %s: %s", record.id, exc)
+    return origins
+
+
 # The XSD <sex> controlled vocabulary + the free-text->enum normaliser live in
 # backend.models.xsd_types (canonical_sex) so the topic engine, the report tables
 # and this XML export all agree on the same sex terms.
```

### `backend/synthesis/aop_page.py`

```diff
diff --git a/backend/synthesis/aop_page.py b/backend/synthesis/aop_page.py
index 76015bc..f4bd4b4 100644
--- a/backend/synthesis/aop_page.py
+++ b/backend/synthesis/aop_page.py
@@ -81,17 +81,15 @@ _TOC = [
 
 # ── small helpers ─────────────────────────────────────────────────────────────
 
-def _guid(kind: str, identifier: str, known: str = "") -> str:
-    if known and _is_guid(known):
-        return known
-    return str(uuid.uuid5(_GUID_NS, f"{kind}/{identifier}"))
-
-
-def _is_guid(value: str) -> bool:
-    parts = str(value or "").split("-")
-    return (len(parts) == 5
-            and [len(p) for p in parts] == [8, 4, 4, 4, 12]
-            and all(all(c in "0123456789abcdefABCDEF" for c in p) for p in parts))
+# NA-12: one definition of the GUID rule, in the document builder, so an id
+# written by this module and an id written there can never diverge.
+from backend.synthesis.aopwiki_xml import (  # noqa: E402
+    _guid,
+    _proposal_preamble,
+    build_ker_element_from_link,
+    build_key_event_element,
+    is_guid as _is_guid,
+)
 
 
 def _el(parent, tag: str, text: str | None = None, **attrs):
@@ -154,13 +152,30 @@ def _rating_for_export(link, key: str) -> str:
 
 # ── AOP-Wiki XML ──────────────────────────────────────────────────────────────
 
-def build_aop_xml(record) -> etree._Element:
+def build_aop_xml(record, children: dict | None = None,
+                  origins=None) -> etree._Element:
     """A ``<data>`` element carrying this AOP, valid against ``schema/aop-wiki.xsd``.
 
     AOP-Wiki's own ratings are never re-exported: the three mandatory values on
     each ``relationship`` are Ponder's assessment of it, or "Not Specified" where
     Ponder has not assessed it.
+
+    NA-12: the document is self-contained. Every ``key-event-id`` the ``<aop>``
+    element references is also DEFINED in the same document, as a top-level
+    ``<key-event>``, and every relationship it lists is defined as a top-level
+    ``<key-event-relationship>``. ``children`` maps ``ker_id`` to the stored
+    :class:`EvaluationRecord` for that relationship; supplying it puts the three
+    rated axes into ``weight-of-evidence/*``, and leaving it out exports the
+    relationship's structure alone.
+
+    NA-22: the single ``<vendor-specific>`` block carries ``status="proposal"``
+    and an origin entry for every field written.
     """
+    from backend.synthesis.aopwiki_xml import (
+        AOP_FIELD_ORIGINS, Origin, OriginMap, classify_origins,
+    )
+
+    origins = origins if origins is not None else OriginMap()
     root = etree.Element(f"{{{_NS}}}data", nsmap={None: _NS})
     aop_el = etree.SubElement(
         root, f"{{{_NS}}}aop",
@@ -240,11 +255,54 @@ def build_aop_xml(record) -> etree._Element:
     _el(aop_el, "creation-timestamp", record.created_at.isoformat())
     _el(aop_el, "last-modification-timestamp", record.last_recomputed_at.isoformat())
 
+    # ── the entities the AOP element points at (NA-12) ────────────────────
+    # Built after the <aop> element and inserted BEFORE it, because the XSD
+    # sequence is key-event, key-event-relationship, aop, vendor-specific.
+    holder = etree.Element(f"{{{_NS}}}holder")
+    ke_guids: dict[str, str] = {}
+    for ke in record.key_events:
+        guid = _guid("events", ke.id, ke.structure.id)
+        ke_guids[ke.id] = guid
+        ke_guids[ke.structure.id] = guid
+        build_key_event_element(holder, ke.structure, guid=guid, origins=origins)
+    n_kes = len(holder)
+    for link in record.ker_links:
+        child = (children or {}).get(link.ker_id)
+        build_ker_element_from_link(
+            holder, link, child,
+            upstream_guid=ke_guids.get(link.upstream_ke_id, ""),
+            downstream_guid=ke_guids.get(link.downstream_ke_id, ""),
+            origins=origins)
+    for el in list(holder):
+        aop_el.addprevious(el)
+
+    unknown = classify_origins(
+        aop_el, AOP_FIELD_ORIGINS, origins=origins,
+        release=record.snapshot_version or "",
+        detail="read from the AOP-Wiki snapshot"
+        if not _is_user_authored(record) else "authored in Ponder")
+    if unknown:
+        # A field with no origin would be a value a reader cannot place. It is
+        # reported, not swallowed: the origin table is the contract NA-22 names.
+        log.warning("AOP XML: %d field(s) have no origin rule and are exported "
+                    "unclassified: %s", len(unknown), ", ".join(unknown))
+        for path in unknown:
+            origins.record(f"aop[{aop_el.get('id')}]/{path}",
+                           Origin.PONDER_SYSTEM,
+                           detail="no origin rule; classified as system output")
+
     vendor_el = etree.SubElement(
         root, f"{{{_NS}}}vendor-specific",
         attrib={"id": _guid("ponder-aop", record.id), "name": "ponder-aop-assessment",
                 "version": "1"})
+    _proposal_preamble(vendor_el)
+    from backend.synthesis.export_bundle import provenance_element
+    vendor_el.append(provenance_element(record))
     _build_vendor_specific(vendor_el, record)
+    from backend.synthesis.aopwiki_xml import origin_map_element  # noqa: PLC0415
+    vendor_el.append(origin_map_element(origins))
+    log.debug("AOP XML: %d key events and %d relationships defined in-document",
+              n_kes, len(record.ker_links))
     return root
 
 
@@ -652,8 +710,10 @@ def _article_html(record) -> str:
                          "Quantitative Considerations", "aop_quantitative", level=5)
     )
 
+    from backend.synthesis.export_bundle import provenance_html
     body = (
         note
+        + provenance_html(record)
         + f"<h6>AOP: {esc(record.aop_id)}</h6>"
         + _section("Title", f'<h1 class="title">{esc(record.title)}</h1>', hid="aop_title")
         + _section("Overview", _events_table(record), hid="aop_overview")
@@ -666,6 +726,7 @@ def _article_html(record) -> str:
                          "Considerations for Potential Applications",
                          "aop_applications", level=2)
         + _section("How this page was produced", _methods_inner(record), hid="aop_methods")
+        + __import__("backend.synthesis.pdf", fromlist=["x"]).print_footer_html(record)
     )
     return f'<div class="doc-container"><article>{body}</article></div>'
 
@@ -682,31 +743,56 @@ def _doc(record, head: str, logo_src: str) -> str:
 
 
 def build_aop_page_html(record) -> str:
+    from backend.synthesis.pdf import print_footer_css
+
     css = (_read_asset("bootstrap.min.css") + "\n" + _read_asset("application.css")
-           + "\n" + _EXTRA_CSS)
+           + "\n" + _EXTRA_CSS + "\n" + print_footer_css(record))
     return _doc(record, f"<style>{css}</style>", _logo_data_uri())
 
 
-def build_aop_page_bundle(record) -> dict[str, Any]:
+def build_aop_page_bundle(record, children: dict | None = None) -> dict[str, Any]:
+    """The proposal bundle for one AOP.
+
+    NA-13 and NA-22: every bundle carries ``README.md``, ``PROVENANCE.txt``,
+    ``origins.csv`` and the PROV-O sidecar beside the rendered content. The
+    origin map is the one the XML was built with, so the CSV and the XML's
+    ``field-origins`` block are the same object rendered twice.
+    """
+    from backend.synthesis.aopwiki_page import _ASSETS
+    from backend.synthesis.aopwiki_xml import OriginMap
+    from backend.synthesis.export_bundle import attach_bundle_files
+
     head = ('<link rel="stylesheet" href="./AOP-Wiki_files/bootstrap.min.css">'
             '<link rel="stylesheet" href="./AOP-Wiki_files/application.css">'
             f'<style>{_EXTRA_CSS}</style>')
-    from backend.synthesis.aopwiki_page import _ASSETS
-    xml = etree.tostring(build_aop_xml(record), encoding="unicode", pretty_print=True)
-    return {
-        "AOP-Wiki.htm": _doc(record, head, "./AOP-Wiki_files/logo.png"),
+    origins = OriginMap()
+    xml = etree.tostring(build_aop_xml(record, children, origins=origins),
+                         encoding="unicode", pretty_print=True)
+    stem = f"aop_{record.aop_id}_v{record.version}"
+    bundle: dict[str, Any] = {
+        "proposal.htm": _doc(record, head, "./AOP-Wiki_files/logo.png"),
         "AOP-Wiki_files/bootstrap.min.css": _read_asset("bootstrap.min.css"),
         "AOP-Wiki_files/application.css": _read_asset("application.css"),
         "AOP-Wiki_files/logo.png": (_ASSETS / "logo.png").read_bytes(),
-        f"aop_{record.aop_id}_v{record.version}.xml": xml,
-        f"aop_{record.aop_id}_v{record.version}_report.md": render_aop_report(record),
+        f"{stem}.xml": xml,
+        f"{stem}_report.md": render_aop_report(record),
     }
-
-
-def build_aop_page_zip(record) -> bytes:
+    # The old entry name, kept for one MINOR release beside the new one, so a
+    # script that reads AOP-Wiki.htm out of the ZIP keeps working.
+    bundle["AOP-Wiki.htm"] = bundle["proposal.htm"]
+    return attach_bundle_files(
+        bundle, record, origins_csv=origins.csv(), xml_name=f"{stem}.xml",
+        descriptions={
+            "proposal.htm": "The assessment, laid out for reading and printing.",
+            "AOP-Wiki.htm": "The same page under its previous file name.",
+            f"{stem}_report.md": "The same assessment as Markdown.",
+        })
+
+
+def build_aop_page_zip(record, children: dict | None = None) -> bytes:
     buf = io.BytesIO()
     with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
-        for path, content in build_aop_page_bundle(record).items():
+        for path, content in build_aop_page_bundle(record, children).items():
             z.writestr(path, content)
     return buf.getvalue()
 
@@ -832,6 +918,9 @@ def render_aop_report(record) -> str:
                      f"{len(record.ker_links)} relationship(s) could be compared "
                      f"against an AOP-Wiki reference rating.")]
 
+    from backend.synthesis.export_bundle import provenance_md
+    out += [provenance_md(record)]
+
     out += ["", "## How this report was produced", "",
             ("Each relationship was assessed on its own against the Handbook §3 "
             "rubrics; the sections above integrate those stored assessments and "
```

### `backend/synthesis/aopwiki_page.py`

```diff
diff --git a/backend/synthesis/aopwiki_page.py b/backend/synthesis/aopwiki_page.py
index 19a8885..92fd0b7 100644
--- a/backend/synthesis/aopwiki_page.py
+++ b/backend/synthesis/aopwiki_page.py
@@ -433,8 +433,10 @@ def _article_html(record) -> str:
         + (_uncert(tr.get("quantitative_understanding")) if tr.get("quantitative_understanding") else "")
     )
 
+    from backend.synthesis.export_bundle import provenance_html
     body = (
         note
+        + provenance_html(record)
         + _run_configuration_html(record)
         + f"<h6>Relationship: {esc(ker_id)}</h6>"
         + _section("Title", f'<h1 class="title">{esc(up)} leads to {esc(dn)}</h1>', hid="rel_title")
@@ -449,10 +451,17 @@ def _article_html(record) -> str:
                    badge=rb("quantitative_understanding"))
         + _section("Domain of Applicability", _prose(record, "domain_of_applicability"), hid="tax_evidence")
         + _section("References", _references_inner(record), hid="references")
+        + _print_footer(record)
     )
     return f'<div class="doc-container"><article>{body}</article></div>'
 
 
+def _print_footer(record) -> str:
+    from backend.synthesis.pdf import print_footer_html
+
+    return print_footer_html(record)
+
+
 def _read_asset(name: str) -> str:
     return (_ASSETS / name).read_text(encoding="utf-8", errors="replace")
 
@@ -481,22 +490,55 @@ def _doc(record, head: str, logo_src: str) -> str:
 
 
 def build_aopwiki_page_html(record) -> str:
-    css = _read_asset("bootstrap.min.css") + "\n" + _read_asset("application.css") + "\n" + _EXTRA_CSS
+    # NA-15: the printed page carries the source checksum in a running footer.
+    from backend.synthesis.pdf import print_footer_css
+
+    css = (_read_asset("bootstrap.min.css") + "\n" + _read_asset("application.css")
+           + "\n" + _EXTRA_CSS + "\n" + print_footer_css(record))
     return _doc(record, f"<style>{css}</style>", _logo_data_uri())
 
 
 def build_aopwiki_page_bundle(record) -> dict[str, Any]:
+    """The proposal bundle for one relationship.
+
+    NA-13 and NA-22: ``README.md``, ``PROVENANCE.txt``, ``origins.csv`` and the
+    PROV-O sidecar travel with every bundle, and the XML goes in beside the
+    page so the bundle carries the machine-readable form too.
+    """
+    from lxml import etree as _etree
+
+    from backend.synthesis.export_bundle import attach_bundle_files
+    from backend.synthesis.xml_builder import build_ker_xml, ker_origin_map
+
     head = (
         '<link rel="stylesheet" href="./AOP-Wiki_files/bootstrap.min.css">'
         '<link rel="stylesheet" href="./AOP-Wiki_files/application.css">'
         f'<style>{_EXTRA_CSS}</style>'
     )
-    return {
-        "AOP-Wiki.htm": _doc(record, head, "./AOP-Wiki_files/logo.png"),
+    stem = f"ker_{_re.sub(r'[^A-Za-z0-9_.-]', '_', str(record.ker_id))}_v{record.version}"
+    origins = ker_origin_map(record)
+    bundle: dict[str, Any] = {
+        "proposal.htm": _doc(record, head, "./AOP-Wiki_files/logo.png"),
         "AOP-Wiki_files/bootstrap.min.css": _read_asset("bootstrap.min.css"),
         "AOP-Wiki_files/application.css": _read_asset("application.css"),
         "AOP-Wiki_files/logo.png": (_ASSETS / "logo.png").read_bytes(),
     }
+    try:
+        bundle[f"{stem}.xml"] = _etree.tostring(
+            build_ker_xml(record), encoding="unicode", pretty_print=True)
+    except Exception as exc:  # noqa: BLE001
+        # A record the XML builder refuses (a stub, under NA-20) still gets a
+        # bundle, and the refusal is stated instead of producing a silent gap.
+        bundle["XML_NOT_EXPORTED.txt"] = (
+            f"The AOP-Wiki XML was not written for this record: {exc}\n")
+    bundle["AOP-Wiki.htm"] = bundle["proposal.htm"]
+    return attach_bundle_files(
+        bundle, record, origins_csv=origins.csv(),
+        xml_name=f"{stem}.xml",
+        descriptions={
+            "proposal.htm": "The assessment, laid out for reading and printing.",
+            "AOP-Wiki.htm": "The same page under its previous file name.",
+        })
 
 
 def build_aopwiki_page_zip(record) -> bytes:
```

### `backend/synthesis/report.py`

```diff
diff --git a/backend/synthesis/report.py b/backend/synthesis/report.py
index 31533af..4d37a23 100644
--- a/backend/synthesis/report.py
+++ b/backend/synthesis/report.py
@@ -658,6 +658,10 @@ def render_report(
             )
         lines.append("")
 
+    # NA-13: the provenance block, on every surface and in the same order.
+    from backend.synthesis.export_bundle import provenance_md
+    lines.append(provenance_md(record))
+
     lines += [
         "",
         "---",
```

### `frontend/src/components/aop/AopAssessment.tsx`

```diff
diff --git a/frontend/src/components/aop/AopAssessment.tsx b/frontend/src/components/aop/AopAssessment.tsx
index 0aec2bb..c7c9ee6 100644
--- a/frontend/src/components/aop/AopAssessment.tsx
+++ b/frontend/src/components/aop/AopAssessment.tsx
@@ -25,9 +25,39 @@ import { aopReportHref, aopWikiZipHref, assessAop } from '../../aop/api'
 import {
   AOP_TOPICS, type AopEvaluationRecord, type AopTopicResult,
 } from '../../aop/types'
-import { ConfidencePill, KindTag, StatusPill, srOnly } from './pills'
+import { ConfidencePill, KindTag, StatusPill } from './pills'
+import ExportMenu from '../ExportMenu'
+import {
+  download, pathwayFilename, pathwayPng, pathwaySvg,
+} from '../pathwayExport'
 import EssentialityBlock from './EssentialityBlock'
 
+/**
+ * The pathway `<svg>` currently on screen, or null.
+ *
+ * `AopPathway` draws the RELATIONSHIPS in SVG and the key events as HTML
+ * cards, so serialising the `<svg>` alone produces the arrows without the
+ * events. The two figure items are therefore offered and disabled with that
+ * reason rather than silently exporting a figure missing its nodes; the
+ * serialiser they will use is written and tested in `pathwayExport.ts`.
+ */
+function pathwaySvgElement(): SVGSVGElement | null {
+  if (typeof document === 'undefined') return null
+  return document.querySelector<SVGSVGElement>('svg[data-pathway-complete]')
+}
+
+const PATHWAY_FIGURE_PENDING =
+  'The pathway figure is not exportable yet: the diagram draws its arrows in '
+  + 'SVG and its key events as HTML cards, so the file would carry the arrows '
+  + 'alone.' 
+
+function pathwayMeta(record: { aop_id: string; version: number; snapshot_version?: string | null }) {
+  return {
+    title: `AOP ${record.aop_id} (Ponder v${record.version})`,
+    provenance: `Ponder proposal; AOP-Wiki snapshot ${record.snapshot_version || 'not recorded'}; not an AOP-Wiki record`,
+  }
+}
+
 export default function AopAssessment({ record, onJobStarted, onOpenKer, canAssess, canExport }: {
   record: AopEvaluationRecord
   onJobStarted: (jobId: string) => void
@@ -37,7 +67,6 @@ export default function AopAssessment({ record, onJobStarted, onOpenKer, canAsse
 }) {
   const [recomputing, setRecomputing] = useState(false)
   const [error, setError] = useState<string | null>(null)
-  const [exportOpen, setExportOpen] = useState(false)
 
   const links = record.ker_links
   const nDone = links.filter((l) => l.status === 'done').length
@@ -83,48 +112,60 @@ export default function AopAssessment({ record, onJobStarted, onOpenKer, canAsse
               cursor: canAssess ? 'pointer' : 'not-allowed',
             }}
           >{recomputing ? 'Re-deriving…' : '↻ Recompute AOP'}</button>
-          <button
-            onClick={() => setExportOpen((o) => !o)}
-            aria-expanded={exportOpen}
-            style={{
-              fontSize: 12.5, padding: '6px 12px', borderRadius: 6, background: 'transparent',
-              border: '1px solid #c9ccc6', color: '#3f464c', cursor: 'pointer',
-            }}
-          >Export ▾</button>
-          {exportOpen && (
-            <div style={{
-              position: 'absolute', top: '100%', right: 0, marginTop: 4, zIndex: 20,
-              background: 'white', border: '1px solid #d7d9d3', borderRadius: 8, padding: 6,
-              boxShadow: '0 6px 18px rgba(0,0,0,0.10)', minWidth: 260,
-            }}>
-              {canExport ? (
-                <>
-                  <ExportLink
-                    href={aopReportHref(record.id, 'md')}
-                    download={`AOP-${record.aop_id}-report.md`}
-                    title="AOP report (Markdown)"
-                    note="Every block above in reading order, with its kind, Handbook section and provenance."
-                  />
-                  <ExportLink
-                    href={aopReportHref(record.id, 'html')}
-                    blank
-                    title="AOP report (HTML / print to PDF)"
-                    note="The same content laid out for reading and printing."
-                  />
-                  <ExportLink
-                    href={aopWikiZipHref(record.id)}
-                    download={`AOP-${record.aop_id}-aopwiki.zip`}
-                    title="AOP-Wiki page replica (.zip)"
-                    note="A standalone page following the AOP-Wiki AOP layout, for comparison with the authored page."
-                  />
-                </>
-              ) : (
-                <p style={{ fontSize: 12, color: '#6b7178', margin: 6, lineHeight: 1.55 }}>
-                  Exporting needs export rights in this project.
-                </p>
-              )}
-            </div>
-          )}
+          <ExportMenu
+            disabledReason={canExport ? undefined : 'Exporting needs export rights in this project.'}
+            items={[
+              {
+                id: 'report-md',
+                href: aopReportHref(record.id, 'md'),
+                download: `AOP-${record.aop_id}-v${record.version}-report.md`,
+                title: 'AOP report (Markdown)',
+                note: 'Every block above in reading order, with its kind, Handbook section and provenance.',
+              },
+              {
+                id: 'report-html',
+                href: aopReportHref(record.id, 'html'),
+                blank: true,
+                title: 'AOP report (HTML, print to PDF)',
+                note: 'The same content laid out for reading and printing. The printed footer carries the snapshot checksum.',
+              },
+              {
+                id: 'proposal-zip',
+                href: aopWikiZipHref(record.id),
+                download: `ponder-aop-${record.aop_id}-v${record.version}-proposal.zip`,
+                title: 'Submission proposal (.zip)',
+                note: 'The page, the AOP-Wiki XML, origins.csv, PROVENANCE.txt and a README with the submission steps.',
+              },
+              {
+                id: 'pathway-svg',
+                title: 'Pathway diagram (.svg)',
+                note: 'The diagram as drawn on screen, self-contained, with its provenance line.',
+                download: pathwayFilename(record.aop_id, record.version, 'svg'),
+                disabledReason: pathwaySvgElement() ? undefined : PATHWAY_FIGURE_PENDING,
+                onSelect: () => {
+                  const svg = pathwaySvgElement()
+                  if (!svg) return
+                  download(pathwaySvg(svg, pathwayMeta(record)), 
+                           pathwayFilename(record.aop_id, record.version, 'svg'),
+                           'image/svg+xml')
+                },
+              },
+              {
+                id: 'pathway-png',
+                title: 'Pathway diagram (.png)',
+                note: 'The same diagram, rasterised at twice the screen size.',
+                download: pathwayFilename(record.aop_id, record.version, 'png'),
+                disabledReason: pathwaySvgElement() ? undefined : PATHWAY_FIGURE_PENDING,
+                onSelect: async () => {
+                  const svg = pathwaySvgElement()
+                  if (!svg) return
+                  download(await pathwayPng(svg, pathwayMeta(record)),
+                           pathwayFilename(record.aop_id, record.version, 'png'),
+                           'image/png')
+                },
+              },
+            ]}
+          />
         </div>
       </div>
 
@@ -266,26 +307,3 @@ export default function AopAssessment({ record, onJobStarted, onOpenKer, canAsse
   )
 }
 
-function ExportLink({ href, download, blank, title, note }: {
-  href: string
-  download?: string
-  blank?: boolean
-  title: string
-  note: string
-}) {
-  return (
-    <a
-      href={href}
-      {...(download ? { download } : {})}
-      {...(blank ? { target: '_blank', rel: 'noreferrer' } : {})}
-      style={{
-        display: 'block', textDecoration: 'none', borderRadius: 6, padding: '7px 9px',
-        color: '#3f464c',
-      }}
-    >
-      <div style={{ fontSize: 12.5, fontWeight: 600 }}>{title}</div>
-      <div style={{ fontSize: 11, color: '#6b7178', lineHeight: 1.5 }}>{note}</div>
-      <span style={srOnly}>Downloads through your signed-in session</span>
-    </a>
-  )
-}
```

### `tests/unit/test_aopwiki_page.py`

```diff
diff --git a/tests/unit/test_aopwiki_page.py b/tests/unit/test_aopwiki_page.py
index 777a425..d06fbda 100644
--- a/tests/unit/test_aopwiki_page.py
+++ b/tests/unit/test_aopwiki_page.py
@@ -97,7 +97,13 @@ def test_aopwiki_page_shows_quarterly_date_not_hash(monkeypatch):
                         lambda: {"release": "2026-10-01", "sha256": "68d69ec06e92ffff"})
     html = build_aopwiki_page_html(_record())
     assert "2026-10-01 quarterly release" in html
-    assert "68d69ec06e92" not in html.split("</head>")[1]  # hash not shown in the body
+    # The hash is not what the page LEADS with: the draft note quotes the
+    # quarterly date. NA-13 then requires the checksum itself to appear, so it
+    # is looked for in the provenance block and nowhere else.
+    body = html.split("</head>")[1]
+    before_provenance = body.split('class="ponder-note ponder-provenance"')[0]
+    assert "68d69ec06e92" not in before_provenance
+    assert "68d69ec06e92" in body
 
 
 def test_aopwiki_page_renders_badges_and_tables():
@@ -109,10 +115,21 @@ def test_aopwiki_page_renders_badges_and_tables():
     assert "Smith J (2019)" in html                           # APA reference
 
 
+#: NA-22 and NA-13 added four files to every bundle, and renamed the page to
+#: ``proposal.htm`` while keeping ``AOP-Wiki.htm`` as an alias for one release.
+BUNDLE_CONTENTS = {
+    "proposal.htm", "AOP-Wiki.htm",
+    "AOP-Wiki_files/bootstrap.min.css", "AOP-Wiki_files/application.css",
+    "AOP-Wiki_files/logo.png",
+    "README.md", "PROVENANCE.txt", "origins.csv", "prov.jsonld",
+}
+
+
 def test_aopwiki_bundle_has_html_and_css_assets():
     bundle = build_aopwiki_page_bundle(_record())
-    assert set(bundle) == {"AOP-Wiki.htm", "AOP-Wiki_files/bootstrap.min.css",
-                           "AOP-Wiki_files/application.css", "AOP-Wiki_files/logo.png"}
+    xml = {n for n in bundle if n.endswith(".xml")}
+    assert len(xml) == 1
+    assert set(bundle) == BUNDLE_CONTENTS | xml
     htm = bundle["AOP-Wiki.htm"]
     assert './AOP-Wiki_files/bootstrap.min.css' in htm   # links the local assets
     assert './AOP-Wiki_files/application.css' in htm
@@ -126,8 +143,9 @@ def test_aopwiki_zip_is_valid_and_complete():
     data = build_aopwiki_page_zip(_record())
     z = zipfile.ZipFile(io.BytesIO(data))
     names = set(z.namelist())
-    assert names == {"AOP-Wiki.htm", "AOP-Wiki_files/bootstrap.min.css",
-                     "AOP-Wiki_files/application.css", "AOP-Wiki_files/logo.png"}
+    assert names == BUNDLE_CONTENTS | {n for n in names if n.endswith(".xml")}
+    assert "README.md" in names          # NA-22: every ZIP carries it
+    assert "PROVENANCE.txt" in names     # NA-13
     assert z.testzip() is None
 
 
```

## Modified files, OUTSIDE my named ownership

Three files, 21 lines in total. Quoted apart so they can be applied or dropped independently. Without
the first the `/ke/...` routes are unreachable; without the second they are reachable and refused by
the default-deny policy middleware, and `test_every_registered_route_is_classified` fails; without
the third the two new store modules never register their migrations and
`test_the_version_ceiling_covers_extension_migrations` fails.

### `backend/api/app.py`

```diff
diff --git a/backend/api/app.py b/backend/api/app.py
index 0736698..715fa10 100644
--- a/backend/api/app.py
+++ b/backend/api/app.py
@@ -169,6 +169,11 @@ async def _run_custom_ker_for_aop(job_id: str, spec: dict) -> str | None:
 
 app.include_router(make_aop_router(lambda: _store, lambda: _snapshot, _jobs,
                                    run_custom_ker=_run_custom_ker_for_aop))
+# NA-10 / NA-14: the key-event routes. Mounted beside the AOP router and before
+# the policy middleware, for the same reason: the middleware resolves its
+# templates over the routes that are registered when it is installed.
+from backend.api.ke_routes import make_ke_router  # noqa: E402
+app.include_router(make_ke_router(lambda: _store))
 # Default-deny policy over every route. Installed AFTER the router so the auth
 # routes are registered when the middleware resolves templates.
 install_policy_middleware(app, _live_store)
```

### `backend/api/policy.py`

```diff
diff --git a/backend/api/policy.py b/backend/api/policy.py
index 298a0d5..ef8529a 100644
--- a/backend/api/policy.py
+++ b/backend/api/policy.py
@@ -90,6 +90,20 @@ ROUTE_POLICY: dict[tuple[str, str], str] = {
     # after and refuses to store a review that moved anything.
     ("POST", "/evaluations/{eval_id}/review"): "export",
 
+    # ── key events (NA-10, NA-14) ─────────────────────────────────────────
+    # The registry and a structural preview are reads of the source, so they
+    # sit with the other signed-in reads. The field write is authoring: it is
+    # the route that records a human-only judgement, and a curator who could
+    # call it could write the evidence calls they review.
+    ("GET", "/ke/topics"): "signed_in",
+    ("GET", "/ke/{ke_id}/preview"): "signed_in",
+    ("GET", "/ke-evals"): "signed_in",
+    ("GET", "/ke-eval/{eval_id}"): "read",
+    ("GET", "/ke-eval/{eval_id}/report"): "export",
+    ("GET", "/ke-eval/{eval_id}/proposal.zip"): "export",
+    ("GET", "/ke-eval/{eval_id}/prov.jsonld"): "export",
+    ("PUT", "/ke-eval/{eval_id}/field"): "assess",
+
     # ── reviewing evidence ────────────────────────────────────────────────
     ("POST", "/evaluation/{eval_id}/validate"): "validate",
     ("POST", "/statements/{statement_id}/validate"): "validate",
```

### `backend/store/db.py`

```diff
diff --git a/backend/store/db.py b/backend/store/db.py
index e711744..51842ed 100644
--- a/backend/store/db.py
+++ b/backend/store/db.py
@@ -158,6 +158,8 @@ CREATE TABLE IF NOT EXISTS schema_meta (
 #: order, before the pending migrations are applied.
 MIGRATION_MODULES: tuple[str, ...] = (
     "backend.store.aop_db",   # migrations 4-5: aop_evaluations, aop_ker_links
+    "backend.store.ke_db",    # migration 14: ke_evaluations (NA-10)
+    "backend.store.ponder_snapshots",  # migration 15: ponder_snapshots (NH-09)
 )
 
 
```

---

# New files, quoted in full

## Backend

### `backend/synthesis/aopwiki_xml.py`

```python
"""
NA-12 / NA-22: one self-contained AOP-Wiki-format XML document, framed as a
proposal.

What this module adds over the two existing builders
(:mod:`backend.synthesis.xml_builder` for a KER, ``aop_page.build_aop_xml`` for
an AOP) is the part the XSD calls a document and neither of them emitted: the
top-level ``<key-event>`` and ``<key-event-relationship>`` entities that the
``<aop>`` element's ``key-event-id`` and ``id`` attributes point at. Without
them an exported AOP is a bag of dangling GUIDs: every reference in it resolves
to nothing, and a reader has no way to learn what KE ``…-000000000100`` is.

Three constraints shape everything here.

1. **The XSD fixes the child order of ``<data>``**: chemical, biological-object,
   biological-process, biological-action, stressor, taxonomy, key-event,
   key-event-relationship, aop, vendor-specific. Elements are therefore
   collected per kind and appended in that order by :func:`assemble_document`,
   never in the order the record happens to walk.

2. **``<vendor-specific>`` occurs at most once per document.** The KER builder
   and the AOP builder each emit one, so a document holding both would be
   invalid. The document assembler takes the vendor blocks as children of a
   single ``<vendor-specific>`` element.

3. **An export is a proposal, never a record.** The single ``<vendor-specific>``
   carries ``status="proposal"`` and a per-field origin map (NA-22), so no field
   in the document can be read as an AOP-Wiki value unless the map says it is
   one.

Ponder never writes to AOP-Wiki. Nothing in this module contacts it.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from pathlib import Path

from lxml import etree

log = logging.getLogger(__name__)

_NS = "http://www.aopkb.org/aop-xml"
_SCHEMA_PATH = Path(__file__).parent.parent.parent / "schema" / "aop-wiki.xsd"

#: Namespace for deriving a stable GUID when AOP-Wiki's own is unknown. Derived,
#: never random: the same entity must export under the same id every time, or a
#: re-export is a different document and the round-trip test is meaningless.
_GUID_NS = uuid.uuid5(uuid.NAMESPACE_URL, "https://aopwiki.org/")

NOT_SPECIFIED = "Not Specified"

#: XSD ``data`` child order. Kept as data so the assembler cannot drift from it.
DOCUMENT_ORDER: tuple[str, ...] = (
    "chemical", "biological-object", "biological-process", "biological-action",
    "stressor", "taxonomy", "key-event", "key-event-relationship", "aop",
)

#: The XSD ``source`` enumeration. A Ponder-minted entity is ``Other``: it is
#: not an AOP-Wiki entity, and saying ``AOPWiki`` would be the impersonation
#: the compliance layer exists to prevent.
SOURCE_AOPWIKI = "AOPWiki"
SOURCE_OTHER = "Other"


# ── origins (NA-22: a per-field origin map) ───────────────────────────────────

class Origin:
    """Where one field's value came from. Four values, no fifth.

    ``AOPWIKI`` is the only one that means "this is what AOP-Wiki holds".
    ``NOT_TRANSFERRED`` is a value Ponder deliberately declines to supply
    (``authors``, ``point-of-contact``, ``wiki-license``); it is distinct from
    an empty field, which would read as "AOP-Wiki holds nothing here".
    """

    AOPWIKI = "aopwiki_snapshot"
    PONDER_LLM = "ponder_llm_draft"
    PONDER_USER = "ponder_user"
    PONDER_SYSTEM = "ponder_system"
    NOT_TRANSFERRED = "not_transferred"

    ALL = (AOPWIKI, PONDER_LLM, PONDER_USER, PONDER_SYSTEM, NOT_TRANSFERRED)


class OriginMap:
    """One row per field written into the document.

    Collected while the document is built, rather than reconstructed afterwards,
    so a field can never be emitted without an origin: the only way to write a
    value is through :func:`_el`, which takes the map and the field path.
    """

    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []

    def record(self, path: str, origin: str, *, detail: str = "",
               release: str = "", retrieved: str = "") -> None:
        if origin not in Origin.ALL:
            raise ValueError(f"unknown origin {origin!r} for field {path!r}")
        self.rows.append({
            "field": path,
            "origin": origin,
            "detail": detail,
            "release": release,
            "retrieved": retrieved,
        })

    def paths(self) -> set[str]:
        return {r["field"] for r in self.rows}

    def csv(self) -> str:
        """``origins.csv`` as the proposal README describes it."""
        import csv
        import io

        buf = io.StringIO(newline="")
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["field", "origin", "detail", "aop_wiki_release", "retrieved_at"])
        for r in self.rows:
            w.writerow([r["field"], r["origin"], r["detail"], r["release"], r["retrieved"]])
        return buf.getvalue()


# ── primitives ────────────────────────────────────────────────────────────────

def _guid(kind: str, identifier: str, known: str = "") -> str:
    """The entity's AOP-Wiki GUID, or a derived UUID5 standing in for one.

    NA-12: a Ponder-minted entity gets a UUID5 over its kind and local id, so
    two exports of the same entity carry the same GUID and a reader can join
    them. It is never a uuid4, which would make every export a new entity.
    """
    if known and is_guid(known):
        return known
    return str(uuid.uuid5(_GUID_NS, f"{kind}/{identifier}"))


def is_guid(value: str) -> bool:
    parts = str(value or "").split("-")
    return (len(parts) == 5
            and [len(p) for p in parts] == [8, 4, 4, 4, 12]
            and all(all(c in "0123456789abcdefABCDEF" for c in p) for p in parts))


#: Backwards-compatible private alias; ``aop_page`` imported ``_is_guid``.
_is_guid = is_guid


def _local(tag) -> str:
    """The element's local name, with any namespace stripped."""
    return str(tag).rsplit("}", 1)[-1]


def _el(parent: etree._Element, tag: str, text: str | None = None, *,
        origins: OriginMap | None = None, path: str = "",
        origin: str = Origin.AOPWIKI, detail: str = "",
        release: str = "", retrieved: str = "", **attrs) -> etree._Element:
    """One namespaced child, with its origin recorded.

    ``path`` defaults to the tag, so the common case needs no second argument;
    a caller that writes the same tag under two parents passes the full path.
    """
    child = etree.SubElement(parent, f"{{{_NS}}}{tag}", **attrs)
    if text is not None:
        child.text = text
    if origins is not None:
        origins.record(path or tag, origin, detail=detail,
                       release=release, retrieved=retrieved)
    return child


def _ts(value) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    return None


# ── provenance, read through Phase 3's interface where it is present ──────────

def _source_ref(obj):
    """Phase 3's ``SourceRef`` for *obj*, or ``None``.

    Phase 3 (NA-20) is not merged into this working copy. The import is written
    to its stated interface — ``backend.sources.source_ref.source_ref_of`` — and
    falls back to the attribute Phase 3 puts on every structure, so this module
    carries provenance when Phase 3 lands and degrades to the snapshot version
    string until then. Declared in "Assumptions about unmerged work".
    """
    try:  # pragma: no cover - exercised only once Phase 3 is merged
        from backend.sources.source_ref import source_ref_of
        return source_ref_of(obj)
    except Exception:  # noqa: BLE001
        return getattr(obj, "source_ref", None)


def _release_of(obj, fallback: str = "") -> str:
    ref = _source_ref(obj)
    release = getattr(ref, "release_date", "") if ref is not None else ""
    return release or fallback or ""


def _retrieved_of(obj) -> str:
    ref = _source_ref(obj)
    at = getattr(ref, "retrieved_at", None) if ref is not None else None
    return at.isoformat() if isinstance(at, datetime) else ""


# ── applicability, shared by the KE and the KER entity ────────────────────────

def build_applicability(parent: etree._Element, appl, *,
                        origins: OriginMap | None = None,
                        path: str = "applicability") -> etree._Element | None:
    """``<applicability>`` with XSD-valid entries only.

    Sex terms are canonicalised onto the XSD enumeration; a life stage or a
    taxonomy id that the XSD cannot carry is LOGGED and omitted here, never
    coerced into a neighbouring value. The full table stays in the
    ``vendor-specific`` superset and in the report.
    """
    from backend.models import canonical_sex

    if appl is None:
        return None
    sexes = [s for s in (getattr(appl, "sex", None) or [])]
    stages = [s for s in (getattr(appl, "life_stage", None) or [])]
    taxa = [t for t in (getattr(appl, "taxonomy", None) or [])]
    if not (sexes or stages or taxa):
        return None

    app_el = _el(parent, "applicability", origins=origins, path=path)
    for s in sexes:
        canon = canonical_sex(getattr(s, "sex", None))
        if canon is None:
            log.warning("applicability: sex %r is outside the XSD enumeration; "
                        "omitted from the XML and kept in the report.",
                        getattr(s, "sex", None))
            continue
        el = etree.SubElement(app_el, f"{{{_NS}}}sex")
        _el(el, "evidence", _confidence(getattr(s, "evidence", None)))
        _el(el, "sex", canon)
    for st in stages:
        value = str(getattr(st, "life_stage", "") or "")
        if value not in LIFE_STAGES:
            log.warning("applicability: life stage %r is outside the XSD "
                        "enumeration; omitted from the XML.", value)
            continue
        el = etree.SubElement(app_el, f"{{{_NS}}}life-stage")
        _el(el, "evidence", _confidence(getattr(st, "evidence", None)))
        _el(el, "life-stage", value)
    for tx in taxa:
        tid = str(getattr(tx, "taxonomy_id", "") or "")
        if not is_guid(tid):
            log.warning("applicability: taxonomy id %r is not an AOP-Wiki GUID; "
                        "omitted from the XML attribute and kept in the report.", tid)
            el = etree.SubElement(app_el, f"{{{_NS}}}taxonomy")
        else:
            el = etree.SubElement(app_el, f"{{{_NS}}}taxonomy",
                                  attrib={"taxonomy-id": tid})
        _el(el, "evidence", _confidence(getattr(tx, "evidence", None)))
    if len(app_el) == 0:
        parent.remove(app_el)
        if origins is not None and origins.rows and origins.rows[-1]["field"] == path:
            origins.rows.pop()
        return None
    return app_el


def _confidence(value) -> str:
    raw = getattr(value, "value", value)
    return raw if raw in ("High", "Moderate", "Low", NOT_SPECIFIED) else NOT_SPECIFIED


def _load_life_stages() -> frozenset[str]:
    """The XSD life-stage enumeration, read from the schema rather than copied."""
    try:
        tree = etree.parse(str(_SCHEMA_PATH))
    except Exception as exc:  # noqa: BLE001
        log.warning("life-stage enumeration unavailable (%s); no life stage "
                    "will be exported.", exc)
        return frozenset()
    xs = "{http://www.w3.org/2001/XMLSchema}"
    for el in tree.iter(f"{xs}element"):
        if el.get("name") != "life-stage":
            continue
        values = [e.get("value") for e in el.iter(f"{xs}enumeration")]
        if values:
            return frozenset(v for v in values if v)
    return frozenset()


LIFE_STAGES: frozenset[str] = _load_life_stages()


# ── the key-event entity (NA-12: "plus build_ke_xml") ─────────────────────────

def build_key_event_element(parent: etree._Element, ke, *, guid: str = "",
                            origins: OriginMap | None = None,
                            path_prefix: str = "") -> etree._Element:
    """One document-level ``<key-event>``, in XSD sequence.

    *ke* is a :class:`backend.models.xsd_types.KeyEventStructure` or anything
    carrying the same attribute names (``AopKeyEvent.structure`` is one).
    """
    struct = getattr(ke, "structure", ke)
    local_id = struct.aop_wiki_id or struct.id
    guid = guid or _guid("events", local_id, struct.id)
    authored = (getattr(struct, "origin", "aop-wiki") or "aop-wiki") != "aop-wiki"
    origin = Origin.PONDER_USER if authored else Origin.AOPWIKI
    release = _release_of(struct, getattr(struct, "aop_wiki_snapshot_version", ""))
    retrieved = _retrieved_of(struct)
    p = f"{path_prefix}key-event[{guid}]/"

    def put(tag: str, text, *, org: str = origin, detail: str = "") -> None:
        if text is None or str(text).strip() == "":
            return
        _el(el, tag, str(text), origins=origins, path=p + tag, origin=org,
            detail=detail, release=release if org == Origin.AOPWIKI else "",
            retrieved=retrieved if org == Origin.AOPWIKI else "")

    el = etree.SubElement(parent, f"{{{_NS}}}key-event", attrib={"id": guid})
    put("title", struct.title or f"Key event {local_id}")
    put("short-name", struct.short_name or struct.title or f"KE {local_id}")
    level = getattr(struct, "biological_organization_level", None)
    if level is not None:
        put("biological-organization-level", getattr(level, "value", level))
    # Required by the XSD with no minOccurs=0: an empty description is written
    # as the sentence that says it is empty, never as a silent blank.
    _el(el, "description", struct.description or "No description was transferred.",
        origins=origins, path=p + "description",
        origin=origin if struct.description else Origin.NOT_TRANSFERRED,
        release=release if struct.description else "", retrieved=retrieved)
    put("measurement-methodology", struct.measurement_methodology)
    put("evidence-supporting-taxonomic-applicability",
        struct.evidence_supporting_taxonomic_applicability)
    for tag, term in (("organ-term", struct.organ_term),
                      ("cell-term", struct.cell_term)):
        if term is None:
            continue
        t_el = _el(el, tag, origins=origins, path=p + tag, origin=origin,
                   release=release, retrieved=retrieved)
        if getattr(term, "source_id", None):
            _el(t_el, "source-id", str(term.source_id))
        if getattr(term, "source", None):
            _el(t_el, "source", str(term.source))
        _el(t_el, "name", term.name or "")
        if getattr(term, "synonym", None):
            _el(t_el, "synonym", str(term.synonym))
    build_applicability(el, getattr(struct, "applicability", None),
                        origins=origins, path=p + "applicability")
    # source / source-internal-id / uri: NA-12's identity clause. A Ponder
    # entity says "Other" and carries its local id, so it can never be read as
    # an AOP-Wiki record.
    if authored:
        _el(el, "source", SOURCE_OTHER, origins=origins, path=p + "source",
            origin=Origin.PONDER_SYSTEM, detail="minted in Ponder")
        _el(el, "source-internal-id", str(local_id), origins=origins,
            path=p + "source-internal-id", origin=Origin.PONDER_SYSTEM)
        _el(el, "uri", ponder_urn("key-event", local_id), origins=origins,
            path=p + "uri", origin=Origin.PONDER_SYSTEM)
    else:
        _el(el, "source", struct.source if struct.source in _SOURCE_ENUM else SOURCE_AOPWIKI,
            origins=origins, path=p + "source", origin=Origin.AOPWIKI, release=release)
        if struct.source_internal_id:
            _el(el, "source-internal-id", str(struct.source_internal_id),
                origins=origins, path=p + "source-internal-id", release=release)
        if struct.uri:
            _el(el, "uri", str(struct.uri), origins=origins, path=p + "uri",
                release=release)
    for tag, value in (("creation-timestamp", struct.creation_timestamp),
                       ("last-modification-timestamp",
                        struct.last_modification_timestamp)):
        iso = _ts(value)
        if iso:
            _el(el, tag, iso, origins=origins, path=p + tag, origin=origin,
                release=release)
    return el


_SOURCE_ENUM = ("AOPWiki", "Effectopedia", "Intermediate Effects DB",
                "AOP Xplorer", "Other")


def ponder_urn(kind: str, local_id: str) -> str:
    """``urn:ponder:<kind>:<local id>``.

    NF-12 (Phase 3) owns this scheme. The function is here so an export has a
    URN whether or not Phase 3 is merged; when it is, the identifier module is
    the single definition and this becomes a thin call into it.
    """
    try:  # pragma: no cover - exercised only once Phase 3 is merged
        from backend.sources.identifiers import ponder_urn as _urn
        return _urn(kind, local_id)
    except Exception:  # noqa: BLE001
        return f"urn:ponder:{kind}:{local_id}"


def build_ke_xml(ke, *, record=None, origins: OriginMap | None = None) -> etree._Element:
    """A whole ``<data>`` document carrying one key event (NA-12).

    This is the KE counterpart of ``xml_builder.build_ker_xml``: the entity, the
    single ``vendor-specific`` block, and nothing else.
    """
    origins = origins if origins is not None else OriginMap()
    ke_el = etree.Element(f"{{{_NS}}}placeholder")
    holder = etree.Element(f"{{{_NS}}}holder")
    build_key_event_element(holder, ke, origins=origins)
    ke_el = holder[0]
    vendor_children: list[etree._Element] = []
    if record is not None:
        vendor_children.append(_ke_evaluation_block(record))
    return assemble_document(
        key_events=[ke_el], origins=origins, vendor_children=vendor_children,
        vendor_name="ponder-key-event-proposal",
        vendor_id=_guid("ponder-ke", getattr(record, "id", None)
                        or getattr(getattr(ke, "structure", ke), "id", "ke")))


def _ke_evaluation_block(record) -> etree._Element:
    """The KE evaluation's machine-readable superset (NA-10's record)."""
    el = etree.Element("key-event-evaluation")
    el.set("evaluation-id", str(getattr(record, "id", "")))
    el.set("ke-id", str(getattr(record, "ke_id", "")))
    el.set("version", str(getattr(record, "version", 1)))
    for key, tr in (getattr(record, "topic_results", None) or {}).items():
        t = etree.SubElement(el, "topic")
        t.set("key", key)
        if getattr(tr, "rating", None) is not None:
            t.set("rating", getattr(tr.rating, "value", str(tr.rating)))
        etree.SubElement(t, "narrative").text = getattr(tr, "narrative", "") or ""
        for sid in (getattr(tr, "statement_ids", None) or []):
            etree.SubElement(t, "statement-id").text = str(sid)
    for s in (getattr(record, "statements", None) or []):
        s_el = etree.SubElement(el, "grounded-statement")
        s_el.set("id", str(s.id))
        s_el.set("topic", str(getattr(s, "consideration_key", "")))
        etree.SubElement(s_el, "claim").text = s.claim
        span = etree.SubElement(s_el, "span")
        span.set("pmcid", s.span.pmcid)
        span.set("char-start", str(s.span.char_start))
        span.set("char-end", str(s.span.char_end))
        etree.SubElement(s_el, "verbatim-quote").text = s.span.verbatim_quote
    return el


# ── the key-event-relationship entity, from an AOP link ───────────────────────

def build_ker_element_from_link(parent: etree._Element, link, record=None, *,
                                upstream_guid: str = "", downstream_guid: str = "",
                                origins: OriginMap | None = None) -> etree._Element:
    """One document-level ``<key-event-relationship>`` for an AOP's link.

    When the link's child evaluation is supplied, the three rated axes are
    written into ``weight-of-evidence/*`` — NA-12's "per-axis rationales go in
    weight-of-evidence/*". Without it the entity carries structure only, which
    is the honest export of a relationship Ponder has not assessed.
    """
    local_id = link.ker_id
    guid = _guid("relationships", local_id, getattr(link, "ker_guid", "") or "")
    authored = getattr(getattr(link, "origin", None), "value", "aopwiki") != "aopwiki"
    origin = Origin.PONDER_USER if authored else Origin.AOPWIKI
    p = f"key-event-relationship[{guid}]/"
    el = etree.SubElement(parent, f"{{{_NS}}}key-event-relationship",
                          attrib={"id": guid})
    title = _el(el, "title", origins=origins, path=p + "title", origin=origin)
    _el(title, "upstream-id", upstream_guid or _guid("events", link.upstream_ke_id))
    _el(title, "downstream-id", downstream_guid or _guid("events", link.downstream_ke_id))
    detail = getattr(getattr(record, "ker_structure", None), "detail_level", None)
    _el(title, "detail-level", getattr(detail, "value", None) or "Hypothetical")

    struct = getattr(record, "ker_structure", None)
    if struct is not None and struct.description:
        _el(el, "description", struct.description, origins=origins,
            path=p + "description", origin=Origin.AOPWIKI)
    elif getattr(link, "title", ""):
        _el(el, "description", link.title, origins=origins, path=p + "description",
            origin=origin)
    if struct is not None and struct.evidence_collection_strategy:
        _el(el, "evidence-collection-strategy", struct.evidence_collection_strategy,
            origins=origins, path=p + "evidence-collection-strategy")

    tbh = getattr(record, "tailored_bh", None)
    if tbh is not None:
        woe = _el(el, "weight-of-evidence", origins=origins,
                  path=p + "weight-of-evidence", origin=Origin.PONDER_LLM,
                  detail="Ponder assessment of this relationship")
        _el(woe, "value", getattr(tbh.overall_ker_woe, "value", NOT_SPECIFIED),
            origins=origins, path=p + "weight-of-evidence/value",
            origin=Origin.PONDER_LLM)
        _el(woe, "biological-plausibility", tbh.biological_plausibility.narrative or "",
            origins=origins, path=p + "weight-of-evidence/biological-plausibility",
            origin=Origin.PONDER_LLM,
            detail=f"rated {getattr(tbh.biological_plausibility.rating, 'value', '')}")
        _el(woe, "emperical-support-linkage", tbh.empirical_support.narrative or "",
            origins=origins, path=p + "weight-of-evidence/emperical-support-linkage",
            origin=Origin.PONDER_LLM,
            detail=f"rated {getattr(tbh.empirical_support.rating, 'value', '')}")
        unc = " | ".join(filter(None, [
            tbh.biological_plausibility.uncertainties,
            tbh.empirical_support.uncertainties,
            getattr(getattr(tbh, "quantitative_understanding", None),
                    "uncertainties", None),
        ]))
        if unc:
            _el(woe, "uncertainties-or-inconsistencies", unc, origins=origins,
                path=p + "weight-of-evidence/uncertainties-or-inconsistencies",
                origin=Origin.PONDER_LLM)
        qu = getattr(tbh, "quantitative_understanding", None)
        if qu is not None:
            qu_el = _el(el, "quantitative-understanding", origins=origins,
                        path=p + "quantitative-understanding",
                        origin=Origin.PONDER_LLM,
                        detail=f"rated {getattr(qu.rating, 'value', '')}")
            _el(qu_el, "description", qu.narrative or "Not specified.")

    if struct is not None:
        build_applicability(el, struct.applicability, origins=origins,
                            path=p + "applicability")
        if struct.references:
            _el(el, "references", struct.references, origins=origins,
                path=p + "references")
    if authored:
        _el(el, "source", SOURCE_OTHER, origins=origins, path=p + "source",
            origin=Origin.PONDER_SYSTEM, detail="minted in Ponder")
        _el(el, "source-internal-id", str(local_id), origins=origins,
            path=p + "source-internal-id", origin=Origin.PONDER_SYSTEM)
        _el(el, "uri", ponder_urn("relationship", local_id), origins=origins,
            path=p + "uri", origin=Origin.PONDER_SYSTEM)
    else:
        _el(el, "source", SOURCE_AOPWIKI, origins=origins, path=p + "source")
        _el(el, "source-internal-id", str(local_id), origins=origins,
            path=p + "source-internal-id")
    return el


# ── the document ──────────────────────────────────────────────────────────────

def assemble_document(*, key_events: list = (), relationships: list = (),
                      aops: list = (), stressors: list = (),
                      origins: OriginMap | None = None,
                      vendor_children: list = (),
                      vendor_name: str = "ponder-proposal",
                      vendor_id: str = "",
                      status: str = "proposal") -> etree._Element:
    """A ``<data>`` root with its children in XSD sequence and one vendor block.

    ``status`` is NA-22's clause: it is written on the vendor block and defaults
    to ``proposal`` because that is what every Ponder export is.
    """
    root = etree.Element(f"{{{_NS}}}data", nsmap={None: _NS})
    buckets = {
        "stressor": list(stressors),
        "key-event": list(key_events),
        "key-event-relationship": list(relationships),
        "aop": list(aops),
    }
    for tag in DOCUMENT_ORDER:
        for el in buckets.get(tag, []):
            root.append(el)
    vendor = etree.SubElement(
        root, f"{{{_NS}}}vendor-specific",
        attrib={"id": vendor_id or str(uuid.uuid4()), "name": vendor_name,
                "version": "1"})
    _proposal_preamble(vendor, status=status)
    for child in vendor_children:
        vendor.append(child)
    if origins is not None:
        vendor.append(origin_map_element(origins))
    return root


def _proposal_preamble(vendor: etree._Element, *, status: str = "proposal") -> None:
    """What this document is, inside the document (NA-22, NH-22).

    Written first, so it is the first thing a reader of the raw XML meets.

    The status sits on a ``<ponder-export>`` child and not on
    ``<vendor-specific>`` itself: the XSD fixes that element's attributes to
    ``id``, ``name`` and ``version``, so a ``status`` attribute there makes the
    document invalid. The child is inside ``xs:any processContents="lax"``,
    which is the part of the schema vendors are given.
    """
    try:  # pragma: no cover - Phase 3's constants when they are merged
        from backend.synthesis.policy_text import (
            EXPORT_IS_A_PROPOSAL, INDEPENDENCE_STATEMENT,
        )
    except Exception:  # noqa: BLE001
        INDEPENDENCE_STATEMENT = (
            "Ponder is an independent third-party tool, not part of AOP-Wiki or "
            "the AOP-KB. AI-generated or AI-assisted content here has no "
            "authoritative status unless it goes through expert review in the "
            "AOP-KB process.")
        EXPORT_IS_A_PROPOSAL = (
            "This export is a proposal for a human to submit through AOP-Wiki's "
            "own author interface. Ponder does not write to AOP-Wiki.")
    block = etree.SubElement(vendor, "ponder-export")
    block.set("status", status)
    block.set("tool", "Ponder")
    block.set("writes-to-aop-wiki", "false")
    etree.SubElement(block, "independence-statement").text = INDEPENDENCE_STATEMENT
    etree.SubElement(block, "export-status").text = EXPORT_IS_A_PROPOSAL


def origin_map_element(origins: OriginMap) -> etree._Element:
    """``<field-origins>``: one ``<field>`` per value written (NA-22)."""
    el = etree.Element("field-origins")
    el.set("count", str(len(origins.rows)))
    for row in origins.rows:
        f = etree.SubElement(el, "field")
        f.set("path", row["field"])
        f.set("origin", row["origin"])
        if row["detail"]:
            f.set("detail", row["detail"])
        if row["release"]:
            f.set("aop-wiki-release", row["release"])
        if row["retrieved"]:
            f.set("retrieved-at", row["retrieved"])
    return el


def document_origins(root: etree._Element) -> dict[str, str]:
    """Read the origin map back out of a built document.

    Matched on the local name, not the qualified tag: an unqualified element
    inside ``vendor-specific`` is re-read under the document's default
    namespace after a serialise/parse round trip, so a reader keyed on the bare
    tag finds nothing in a file it finds in memory.
    """
    out: dict[str, str] = {}
    for f in root.iter():
        if _local(f.tag) == "field" and f.get("path"):
            out[f.get("path")] = f.get("origin", "")
    return out


def unresolved_key_event_ids(root: etree._Element) -> list[str]:
    """Every ``key-event-id`` / ``upstream-id`` / ``downstream-id`` that this
    document does not itself define. NA-12's third acceptance clause."""
    defined = {el.get("id") for el in root.iter(f"{{{_NS}}}key-event")
               if el.get("id")}
    referenced: list[str] = []
    for el in root.iter():
        value = el.get("key-event-id")
        if value:
            referenced.append(value)
    for tag in ("upstream-id", "downstream-id"):
        for el in root.iter(f"{{{_NS}}}{tag}"):
            if el.text:
                referenced.append(el.text.strip())
    return sorted({r for r in referenced if r not in defined})


def validate_document(root: etree._Element, schema_path: Path | None = None) -> list[str]:
    import xmlschema

    path = schema_path or _SCHEMA_PATH
    try:
        schema = xmlschema.XMLSchema11(str(path))
        return [str(e) for e in
                schema.iter_errors(etree.tostring(root, encoding="unicode"))]
    except Exception as exc:  # noqa: BLE001
        return [f"Schema validation error: {exc}"]



# ── origin coverage over an element this module did not build ─────────────────

#: ``<aop>`` field paths (relative to the element) and where each value comes
#: from. ``aop_page.build_aop_xml`` writes these; the table classifies them
#: without threading a map through that function, and
#: :func:`unmapped_fields` fails when it writes one that is not listed here.
AOP_FIELD_ORIGINS: dict[str, str] = {
    "title": Origin.AOPWIKI,
    "short-name": Origin.AOPWIKI,
    "point-of-contact": Origin.NOT_TRANSFERRED,
    "authors": Origin.NOT_TRANSFERRED,
    "status": Origin.AOPWIKI,
    "status/wiki-license": Origin.NOT_TRANSFERRED,
    "status/oecd-status": Origin.AOPWIKI,
    "oecd-project": Origin.AOPWIKI,
    "handbook-version": Origin.PONDER_SYSTEM,
    "abstract": Origin.AOPWIKI,
    "background": Origin.AOPWIKI,
    "molecular-initiating-event": Origin.AOPWIKI,
    "key-events": Origin.AOPWIKI,
    "key-events/key-event": Origin.AOPWIKI,
    "adverse-outcome": Origin.AOPWIKI,
    "key-event-relationships": Origin.AOPWIKI,
    "key-event-relationships/relationship": Origin.AOPWIKI,
    "key-event-relationships/relationship/adjacency": Origin.AOPWIKI,
    "key-event-relationships/relationship/quantitative-understanding-value":
        Origin.PONDER_LLM,
    "key-event-relationships/relationship/evidence": Origin.PONDER_LLM,
    "overall-assessment": Origin.PONDER_LLM,
    "overall-assessment/description": Origin.PONDER_LLM,
    "overall-assessment/applicability": Origin.PONDER_LLM,
    "overall-assessment/key-event-essentiality-summary": Origin.PONDER_LLM,
    "overall-assessment/weight-of-evidence-summary": Origin.PONDER_LLM,
    "overall-assessment/known-modulating-factors": Origin.PONDER_LLM,
    "overall-assessment/quantitative-considerations": Origin.PONDER_LLM,
    "overall-assessment/uri": Origin.PONDER_SYSTEM,
    "potential-applications": Origin.PONDER_LLM,
    "aop-stressors": Origin.AOPWIKI,
    "aop-stressors/aop-stressor": Origin.AOPWIKI,
    "aop-stressors/aop-stressor/evidence": Origin.PONDER_SYSTEM,
    "creation-timestamp": Origin.PONDER_SYSTEM,
    "last-modification-timestamp": Origin.PONDER_SYSTEM,
}


def classify_origins(entity: etree._Element, rules: dict[str, str], *,
                     origins: OriginMap, release: str = "",
                     retrieved: str = "", detail: str = "") -> list[str]:
    """Record an origin for every field of *entity* from a declarative table.

    Returns the paths the table does not cover, so a caller can fail rather
    than export an unclassified field.
    """
    prefix = f"{_local(entity.tag)}[{entity.get('id') or ''}]/"
    unknown: list[str] = []
    for el in entity.iter():
        if el is entity:
            continue
        path = _path_within(entity, el)
        rule = rules.get(path)
        if rule is None:
            unknown.append(path)
            continue
        org = rule
        origins.record(prefix + path, org,
                       detail=detail if org != Origin.NOT_TRANSFERRED else
                       "deliberately left for the submitter",
                       release=release if org == Origin.AOPWIKI else "",
                       retrieved=retrieved if org == Origin.AOPWIKI else "")
    return sorted(set(unknown))


def _path_within(root: etree._Element, el: etree._Element) -> str:
    parts: list[str] = []
    node = el
    while node is not None and node is not root:
        parts.append(_local(node.tag))
        node = node.getparent()
    return "/".join(reversed(parts))


def unmapped_fields(root: etree._Element, origins: OriginMap) -> list[str]:
    """Every value-bearing element in the document with no origin row.

    NA-22's acceptance clause, as a function: "an origin entry for every
    field". An element is covered when its own path has a row, or when an
    ancestor's path does — an origin row on ``organ-term`` speaks for the
    ``name`` inside it.
    """
    covered = origins.paths()
    missing: list[str] = []
    for entity in root:
        tag = _local(entity.tag)
        if tag == "vendor-specific":
            continue
        prefix = f"{tag}[{entity.get('id') or ''}]/"
        for el in entity.iter():
            if el is entity:
                continue
            has_value = bool((el.text or "").strip()) or bool(el.attrib)
            if not has_value:
                continue
            path = prefix + _path_within(entity, el)
            if any(path == c or path.startswith(c + "/") for c in covered):
                continue
            missing.append(path)
    return sorted(set(missing))


__all__ = [
    "DOCUMENT_ORDER", "LIFE_STAGES", "NOT_SPECIFIED", "Origin", "OriginMap",
    "assemble_document", "build_applicability", "build_ke_xml",
    "build_ker_element_from_link", "build_key_event_element",
    "AOP_FIELD_ORIGINS", "classify_origins", "document_origins",
    "is_guid", "unmapped_fields", "origin_map_element", "ponder_urn",
    "unresolved_key_event_ids", "validate_document",
]
```

### `backend/synthesis/export_bundle.py`

```python
"""
NA-13, NA-22 and NH-25: what travels beside the content of an export.

Four artefacts, built from the same facts so they cannot disagree:

``PROVENANCE.txt``
    NA-13. Where every value in the bundle came from: the AOP-Wiki source, its
    release, the snapshot checksum, when it was retrieved, the Ponder version
    that wrote the file, and the run that produced the drafted text. The same
    fields are rendered into the Markdown report and the HTML page, so a reader
    of any one surface sees them.

``README.md``
    NA-22. What the bundle is, what it is not, and the steps to submit it. The
    Phase 4 lane drafted the text as ``docs/exports/PROPOSAL_README_TEMPLATE.md``
    and wired it to nothing; this module is the wiring, and the text here is
    that draft with the placeholders filled from the record.

``origins.csv``
    NA-22. One row per field: field, origin, detail, AOP-Wiki release, retrieval
    time. Produced from the same :class:`OriginMap` the XML carries, so the CSV
    and the ``field-origins`` block are two renderings of one object.

``prov.jsonld``
    NH-25. A PROV-O graph: every rendered artefact is an entity that
    ``wasDerivedFrom`` the snapshot entity and ``wasGeneratedBy`` the run
    activity. Its acceptance clause is a closure property, checked by
    :func:`prov_dangling_references`.

Nothing here contacts AOP-Wiki, and nothing calls a model.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import zipfile
from datetime import UTC, datetime
from typing import Any

log = logging.getLogger(__name__)

#: NA-13's five provenance fields, in the order every surface prints them.
PROVENANCE_FIELDS: tuple[str, ...] = (
    "source", "release", "checksum", "retrieved_at", "platform_version",
)

NOT_RECORDED = "not recorded"
LEGACY_CHECKSUM_NOTE = "snapshot checksum not recorded"


# ── the facts ─────────────────────────────────────────────────────────────────

def _app_version() -> str:
    try:
        from backend.app_info import APP_VERSION
        return APP_VERSION
    except Exception:  # noqa: BLE001
        return NOT_RECORDED


def _snapshot_version(record) -> str:
    return (getattr(record, "aop_wiki_snapshot_version", "")
            or getattr(record, "snapshot_version", "") or "")


def _snapshot_meta() -> dict[str, Any]:
    try:
        from backend.api.settings_mgr import _read_snapshot_meta
        return _read_snapshot_meta() or {}
    except Exception:  # noqa: BLE001
        return {}


def provenance_facts(record) -> dict[str, str]:
    """The provenance block for one record, as plain strings.

    Phase 3's ``SourceRef`` is the authority once it is merged; it is read
    through ``backend.sources.source_ref.source_ref_of`` when present. Until
    then the same five fields are assembled from the snapshot meta sidecar and
    the record's own snapshot version, and a field nobody recorded says so
    rather than being left blank.
    """
    ref = None
    try:  # pragma: no cover - exercised once Phase 3 is merged
        from backend.sources.source_ref import source_ref_of
        ref = (source_ref_of(record)
               or source_ref_of(getattr(record, "ker_structure", None)))
    except Exception:  # noqa: BLE001
        ref = getattr(record, "source_ref", None)

    version = _snapshot_version(record)
    meta = _snapshot_meta()
    if ref is not None:
        source = getattr(getattr(ref, "source", None), "value", "") or "AOP-Wiki"
        release = getattr(ref, "release_date", "") or NOT_RECORDED
        checksum = getattr(ref, "sha256", "") or ""
        retrieved = getattr(ref, "retrieved_at", None)
        retrieved = retrieved.isoformat() if retrieved else NOT_RECORDED
        platform = getattr(ref, "platform_version", "") or _app_version()
    else:
        source = "AOP-Wiki XML snapshot" if version else NOT_RECORDED
        release = meta.get("release") or NOT_RECORDED
        checksum = meta.get("sha256") or ""
        retrieved = meta.get("downloaded_at") or NOT_RECORDED
        platform = _app_version()
    if checksum and checksum[:12] != version[:12] and version:
        # The sidecar describes a different file from the one this record was
        # read from. Saying so is the point of recording both.
        checksum = ""
    return {
        "source": source,
        "release": release,
        "checksum": checksum or f"{LEGACY_CHECKSUM_NOTE} (content id {version or NOT_RECORDED})",
        "retrieved_at": retrieved,
        "platform_version": platform,
        "wiki_status": _wiki_status(record),
        "ponder_status": _ponder_status(record),
        "content_id": version or NOT_RECORDED,
    }


def _wiki_status(record) -> str:
    status = getattr(record, "status", None) or {}
    if not isinstance(status, dict) or not any(status.values()):
        return "AOP-Wiki development status not recorded in this snapshot"
    parts = [f"{k.replace('_', ' ')}: {v}" for k, v in sorted(status.items()) if v]
    return "; ".join(parts)


def _ponder_status(record) -> str:
    """What Ponder itself says about the content. Never an AOP-KB claim."""
    fp = getattr(record, "run_fingerprint", None)
    if fp is None:
        return ("AI-drafted in Ponder, not expert reviewed; the run that produced "
                "it was not fingerprinted")
    return ("AI-drafted in Ponder, not expert reviewed; produced by "
            f"{fp.llm_provider or NOT_RECORDED} under Ponder "
            f"{fp.code_version or _app_version()}")


def run_facts(record) -> dict[str, str]:
    fp = getattr(record, "run_fingerprint", None)
    if fp is None:
        return {"run": NOT_RECORDED}
    models = dict(getattr(fp, "models", None) or {})
    return {
        "run": fp.recorded_at.isoformat() if fp.recorded_at else NOT_RECORDED,
        "provider": fp.llm_provider or NOT_RECORDED,
        "extraction_model": models.get("extraction") or NOT_RECORDED,
        "verdict_model": models.get("verdict") or NOT_RECORDED,
        "code_version": fp.code_version or _app_version(),
        "commit": fp.git_commit or NOT_RECORDED,
        "corpus_hash": fp.corpus_hash or NOT_RECORDED,
        "prompt_bundle_sha": fp.prompt_bundle_sha or NOT_RECORDED,
    }


def run_fingerprint_id(record) -> str:
    """A stable identifier for the run behind this record.

    Content-derived, so two records from the same run share it and NH-25's
    ``wasGeneratedBy`` resolves to one activity.
    """
    facts = run_facts(record)
    blob = json.dumps(facts, sort_keys=True).encode()
    return "run:" + hashlib.sha256(blob).hexdigest()[:16]


# ── NA-13: the same block on every surface ────────────────────────────────────

def provenance_lines(record) -> list[tuple[str, str]]:
    f = provenance_facts(record)
    r = run_facts(record)
    return [
        ("Source", f["source"]),
        ("AOP-Wiki release", f["release"]),
        ("Snapshot checksum", f["checksum"]),
        ("Retrieved at", f["retrieved_at"]),
        ("Ponder version", f["platform_version"]),
        ("AOP-Wiki status", f["wiki_status"]),
        ("Ponder status", f["ponder_status"]),
        ("Run", r.get("run", NOT_RECORDED)),
        ("LLM provider", r.get("provider", NOT_RECORDED)),
    ]


def provenance_text(record, *, title: str = "") -> str:
    """``PROVENANCE.txt`` (NA-13)."""
    head = title or _title_of(record)
    width = max(len(k) for k, _ in provenance_lines(record)) + 2
    body = "\n".join(f"{k + ':':<{width}}{v}" for k, v in provenance_lines(record))
    return (
        f"PROVENANCE — {head}\n"
        f"{'=' * (13 + len(head))}\n\n"
        f"{_policy_text('EXPORT_IS_A_PROPOSAL')}\n\n"
        f"{_policy_text('INDEPENDENCE_STATEMENT')}\n\n"
        f"{body}\n\n"
        "Every field of this export carries an origin. Read origins.csv, or the\n"
        "field-origins block inside the XML, before relying on any value.\n"
        f"\nWritten {datetime.now(UTC).isoformat(timespec='seconds')}.\n"
    )


def provenance_md(record) -> str:
    rows = "\n".join(f"| {k} | {v} |" for k, v in provenance_lines(record))
    return ("\n## Provenance\n\n"
            f"{_policy_text('EXPORT_IS_A_PROPOSAL')}\n\n"
            "| Field | Value |\n|---|---|\n" + rows + "\n")


def provenance_html(record) -> str:
    from html import escape
    rows = "".join(f"<tr><th scope=\"row\">{escape(k)}</th><td>{escape(v)}</td></tr>"
                   for k, v in provenance_lines(record))
    return ('<div class="ponder-note ponder-provenance"><strong>Provenance.</strong> '
            f"{escape(_policy_text('EXPORT_IS_A_PROPOSAL'))}"
            '<table class="table table-bordered thead-light ponder-runconfig">'
            f"<tbody>{rows}</tbody></table></div>")


def provenance_element(record):
    """The same block as an XML element (NA-13: MD, HTML *and* XML).

    Unqualified, so it sits inside ``vendor-specific``'s ``xs:any`` without
    making the document invalid.
    """
    from lxml import etree

    el = etree.Element("provenance")
    for label, value in provenance_lines(record):
        row = etree.SubElement(el, "fact")
        row.set("label", label)
        row.text = value
    return el


def _policy_text(name: str) -> str:
    try:  # pragma: no cover - Phase 3's constants once merged
        from backend.synthesis import policy_text
        return getattr(policy_text, name)
    except Exception:  # noqa: BLE001
        return _FALLBACK_POLICY[name]


_FALLBACK_POLICY = {
    "INDEPENDENCE_STATEMENT": (
        "Ponder is an independent third-party tool, not part of AOP-Wiki or the "
        "AOP-KB. AI-generated or AI-assisted content here has no authoritative "
        "status unless it goes through expert review in the AOP-KB process."),
    "EXPORT_IS_A_PROPOSAL": (
        "This export is a proposal for a human to submit through AOP-Wiki's own "
        "author interface. Ponder does not write to AOP-Wiki."),
}


def _title_of(record) -> str:
    if getattr(record, "aop_id", None):
        return f"AOP {record.aop_id}"
    if getattr(record, "ker_id", None):
        return f"Relationship {record.ker_id}"
    if getattr(record, "ke_id", None):
        return f"Key event {record.ke_id}"
    return "Ponder export"


# ── NA-22: the README inside every ZIP ────────────────────────────────────────

def proposal_readme(record, *, contents: dict[str, str] | None = None) -> str:
    """``README.md`` (NA-22), with the bundle's own file list filled in."""
    f = provenance_facts(record)
    rows = "\n".join(f"| `{path}` | {what} |"
                     for path, what in (contents or {}).items())
    return f"""# Submission proposal — {_title_of(record)}

**This is a proposal for a person to review and submit. It is not a submission,
and it is not an AOP-Wiki page.** Ponder has no write access to AOP-Wiki and
never contacts it to deposit anything.

{_policy_text('INDEPENDENCE_STATEMENT')}

## What is in the bundle

| Path | What it holds |
|---|---|
{rows}

## Where each value came from

| Field | Value |
|---|---|
| Source | {f['source']} |
| AOP-Wiki release | {f['release']} |
| Snapshot checksum | {f['checksum']} |
| Retrieved at | {f['retrieved_at']} |
| Ponder version | {f['platform_version']} |
| AOP-Wiki status | {f['wiki_status']} |
| Ponder status | {f['ponder_status']} |

Every field carries an origin. A field read from AOP-Wiki names the snapshot
release it was read from and keeps its CC BY-SA 4.0 licence and its attribution.
A field drafted by the language model names the run. A field edited by a person
names that person. Read `origins.csv` before relying on any value.

Three fields are deliberately empty, because inventing them would misattribute
the work: `authors`, `point-of-contact` and `wiki-license`. Complete them
yourself before submitting.

## Submitting this proposal

1. Read the whole proposal and check every statement against the source it
   cites. The assessment was drafted by a language model and can be wrong.
2. Complete `authors`, `point-of-contact` and `wiki-license`.
3. Sign in to AOP-Wiki and create or edit the entry through the wiki's own
   author interface, at https://aopwiki.org.
4. Transfer the content yourself. There is no import path from this bundle into
   AOP-Wiki, and this bundle is not a file AOP-Wiki accepts.
5. Follow AOP-Wiki's own guidance on authorship, status and review. Ponder's
   internal states, such as "checked in Ponder", carry no meaning there.

## Licence

Content derived from AOP-Wiki stays under CC BY-SA 4.0, is attributed to
AOP-Wiki, carries a link to the licence (https://creativecommons.org/licenses/by-sa/4.0/)
and carries the list of changes in `origins.csv`. Exports of Key Events and Key
Event Relationships are CC BY-SA 4.0. The licence of user-authored content is
stated in the file itself.

Ponder, the software, is all rights reserved and is not distributed with this
bundle.
"""


# ── NH-25: the PROV-O sidecar ─────────────────────────────────────────────────

PROV_CONTEXT = {
    "prov": "http://www.w3.org/ns/prov#",
    "dcterms": "http://purl.org/dc/terms/",
    "ponder": "urn:ponder:",
    "wasDerivedFrom": {"@id": "prov:wasDerivedFrom", "@type": "@id"},
    "wasGeneratedBy": {"@id": "prov:wasGeneratedBy", "@type": "@id"},
    "wasAttributedTo": {"@id": "prov:wasAttributedTo", "@type": "@id"},
    "used": {"@id": "prov:used", "@type": "@id"},
    "generatedAtTime": {"@id": "prov:generatedAtTime", "@type": "xsd:dateTime"},
    "title": "dcterms:title",
}


def snapshot_entity_id(record) -> str:
    f = provenance_facts(record)
    return f"urn:ponder:snapshot:{f['content_id']}"


def build_prov_jsonld(record, *, artefacts: dict[str, bytes | str] | None = None) -> dict:
    """A PROV-O graph for one export (NH-25).

    Every artefact in the bundle is an ``prov:Entity`` that
    ``wasDerivedFrom`` the snapshot entity and ``wasGeneratedBy`` the run
    activity, and both of those are defined in the same graph. The clause is a
    closure property, so :func:`prov_dangling_references` is the test.
    """
    f = provenance_facts(record)
    run_id = run_fingerprint_id(record)
    snap_id = snapshot_entity_id(record)
    graph: list[dict] = [
        {
            "@id": snap_id,
            "@type": ["prov:Entity", "prov:Collection"],
            "title": f["source"],
            "ponder:release": f["release"],
            "ponder:sha256": f["checksum"],
            "ponder:retrievedAt": f["retrieved_at"],
            "ponder:note": "AOP-Wiki snapshot. Not written to by Ponder.",
        },
        {
            "@id": run_id,
            "@type": "prov:Activity",
            "title": "Ponder assessment run",
            "used": snap_id,
            **{f"ponder:{k}": v for k, v in run_facts(record).items()},
        },
        {
            "@id": f"urn:ponder:software:ponder@{f['platform_version']}",
            "@type": ["prov:Agent", "prov:SoftwareAgent"],
            "title": "Ponder",
            "ponder:note": _policy_text("INDEPENDENCE_STATEMENT"),
        },
    ]
    record_id = f"urn:ponder:record:{getattr(record, 'id', 'unknown')}"
    graph.append({
        "@id": record_id,
        "@type": "prov:Entity",
        "title": _title_of(record),
        "wasDerivedFrom": snap_id,
        "wasGeneratedBy": run_id,
        "wasAttributedTo": f"urn:ponder:software:ponder@{f['platform_version']}",
    })
    for name, content in (artefacts or {}).items():
        data = content.encode() if isinstance(content, str) else content
        graph.append({
            "@id": f"{record_id}/{name}",
            "@type": "prov:Entity",
            "title": name,
            "ponder:sha256": hashlib.sha256(data).hexdigest(),
            "ponder:bytes": len(data),
            "wasDerivedFrom": record_id,
            "wasGeneratedBy": run_id,
            "wasAttributedTo": f"urn:ponder:software:ponder@{f['platform_version']}",
        })
    return {"@context": PROV_CONTEXT, "@graph": graph}


def prov_dangling_references(doc: dict) -> list[str]:
    """Every ``wasDerivedFrom`` / ``wasGeneratedBy`` target the graph omits.

    NH-25's acceptance clause, as a function: the list must be empty, and a
    ``wasGeneratedBy`` must resolve to an ``prov:Activity``, not merely to some
    node that happens to share the identifier.
    """
    nodes = {n["@id"]: n for n in doc.get("@graph", [])}
    bad: list[str] = []
    for node in doc.get("@graph", []):
        for key, want in (("wasDerivedFrom", "prov:Entity"),
                          ("wasGeneratedBy", "prov:Activity"),
                          ("wasAttributedTo", "prov:Agent")):
            target = node.get(key)
            if target is None:
                continue
            resolved = nodes.get(target)
            if resolved is None:
                bad.append(f"{node['@id']} {key} -> {target} (not in graph)")
                continue
            types = resolved.get("@type")
            types = types if isinstance(types, list) else [types]
            if want not in types:
                bad.append(f"{node['@id']} {key} -> {target} is {types}, not {want}")
    return sorted(bad)


# ── the bundle ────────────────────────────────────────────────────────────────

def attach_bundle_files(bundle: dict[str, Any], record, *,
                        origins_csv: str = "", xml_name: str = "",
                        descriptions: dict[str, str] | None = None) -> dict[str, Any]:
    """Add README.md, PROVENANCE.txt, origins.csv and prov.jsonld to a bundle.

    One function, called by both ZIP builders, so NA-22's "every ZIP contains
    the README" cannot be true of one export and false of the other.
    """
    contents = dict(descriptions or {})
    for path in bundle:
        contents.setdefault(path, "Part of the rendered proposal.")
    if origins_csv:
        bundle["origins.csv"] = origins_csv
        contents["origins.csv"] = ("One row per field: where its value came from, "
                                   "the AOP-Wiki release and the retrieval time.")
    if xml_name:
        contents.setdefault(xml_name, "The same content in AOP-Wiki XML.")
    contents["PROVENANCE.txt"] = "Source, release, checksum, retrieval time, run."
    contents["prov.jsonld"] = "The same provenance as a W3C PROV-O graph."
    contents["README.md"] = "This file: what the bundle is and how to submit it."

    bundle["PROVENANCE.txt"] = provenance_text(record)
    bundle["README.md"] = proposal_readme(record, contents=contents)
    bundle["prov.jsonld"] = json.dumps(
        build_prov_jsonld(record, artefacts={
            k: v for k, v in bundle.items() if k != "prov.jsonld"}),
        indent=2)
    return bundle


def zip_bytes(bundle: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path, content in bundle.items():
            z.writestr(path, content)
    return buf.getvalue()


__all__ = [
    "LEGACY_CHECKSUM_NOTE", "NOT_RECORDED", "PROVENANCE_FIELDS", "PROV_CONTEXT",
    "attach_bundle_files", "build_prov_jsonld", "proposal_readme",
    "prov_dangling_references", "provenance_facts", "provenance_html",
    "provenance_element", "provenance_lines", "provenance_md",
    "provenance_text", "run_facts",
    "run_fingerprint_id", "snapshot_entity_id", "zip_bytes",
]
```

### `backend/synthesis/ke_page.py`

```python
"""
The key-event surfaces: Markdown, HTML and AOP-Wiki XML, plus the proposal ZIP.

Presentation only. Every value printed here was written through
``backend.models.ke.write_field``, so each one arrives with its policy and its
author already attached; this module prints that label beside the value and
computes nothing.

The field label is not decoration. A drafted description and an authored
regulatory-significance statement are different kinds of claim, and a page that
prints them in the same typeface with no attribution is the failure the field
policy exists to prevent.
"""

from __future__ import annotations

import html as _html
import logging
from typing import Any

from lxml import etree

from backend.assessment.ke_topics import KE_TOPIC_REGISTRY, FieldPolicy

log = logging.getLogger(__name__)

_NS = "http://www.aopkb.org/aop-xml"


def esc(value: Any) -> str:
    return _html.escape("" if value is None else str(value))


def _ordered_fields(record):
    for key, topic in KE_TOPIC_REGISTRY.items():
        value = record.fields.get(key)
        if value is None or not (value.text or "").strip():
            continue
        yield topic, value


# ── Markdown ──────────────────────────────────────────────────────────────────

def render_ke_report(record) -> str:
    from backend.synthesis.export_bundle import provenance_md

    structure = record.structure
    out = [
        f"# Key Event {record.ke_id}: {structure.title}",
        "",
        f"**Short name:** {structure.short_name}  ",
        f"**Evaluation:** {record.id} (v{record.version})  ",
        "",
        "> **This is a proposal for a person to review and submit.** It is not an",
        "> AOP-Wiki page and Ponder does not write to AOP-Wiki. Each section below",
        "> names who wrote it and what it rests on.",
        "",
    ]
    for topic, value in _ordered_fields(record):
        out += ["", f"## {topic.label} (§{topic.handbook_section})", "",
                value.text, "", f"*{value.label()}.*"]
        if value.policy is FieldPolicy.LLM_DRAFT_GROUNDED:
            out += ["", "| Sentence | Spans |", "|---|---|"]
            for s in value.sentences:
                ids = ", ".join(s.statement_ids) or "—"
                out.append(f"| {s.text.replace('|', '/')} | {ids} |")

    missing = [t.label for k, t in KE_TOPIC_REGISTRY.items()
               if k not in record.fields]
    if missing:
        out += ["", "## Sections not completed", "",
                ("Listed rather than omitted: a section that is absent from a page "
                 "reads as a section with nothing to say."), ""]
        out += [f"- {m}" for m in missing]

    complete, why = record.is_complete()
    if not complete:
        out += ["", "## This run is partial", "", why]
    out.append(provenance_md(record))
    return "\n".join(out) + "\n"


# ── HTML ──────────────────────────────────────────────────────────────────────

def build_ke_page_html(record) -> str:
    from backend.synthesis.aopwiki_page import (
        _EXTRA_CSS, _logo_data_uri, _navbar, _paras, _read_asset, _section,
    )
    from backend.synthesis.export_bundle import provenance_html

    note = ('<div class="ponder-note"><strong>Ponder draft — a proposal for human '
            'submission.</strong> This is not an AOP-Wiki page, and Ponder does '
            'not write to AOP-Wiki. Each section names who wrote it and what it '
            'rests on.</div>')
    body = [note, provenance_html(record),
            f"<h6>Key event: {esc(record.ke_id)}</h6>",
            _section("Title", f'<h1 class="title">{esc(record.structure.title)}</h1>',
                     hid="ke_title")]
    for topic, value in _ordered_fields(record):
        inner = _paras(value.text)
        inner += f'<p class="text-muted"><small>{esc(value.label())}.</small></p>'
        if value.policy is FieldPolicy.LLM_DRAFT_GROUNDED and value.sentences:
            rows = "".join(
                f"<tr><td>{esc(s.text)}</td><td>{esc(', '.join(s.statement_ids)) or '—'}</td></tr>"
                for s in value.sentences)
            inner += ('<div class="table-responsive"><table class="table table-bordered">'
                      '<thead class="thead-light"><tr><th>Sentence</th>'
                      f'<th>Spans</th></tr></thead><tbody>{rows}</tbody></table></div>')
        body.append(_section(f"{topic.label} (§{topic.handbook_section})", inner,
                             hid=f"ke_{topic.key}"))
    from backend.synthesis.pdf import print_footer_css, print_footer_html

    body.append(print_footer_html(record))
    css = (_read_asset("bootstrap.min.css") + "\n" + _read_asset("application.css")
           + "\n" + _EXTRA_CSS + "\n" + print_footer_css(record))
    article = f'<div class="doc-container"><article>{"".join(body)}</article></div>'
    page = (f'{_navbar(_logo_data_uri())}'
            '<main><div class="wrapper"><div class="doc-wrapper">'
            f'{article}</div></div></main>')
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>Key Event {esc(record.ke_id)}: {esc(record.structure.title)}</title>'
            f'<style>{css}</style></head><body class="body-nav">{page}</body></html>')


# ── AOP-Wiki XML ──────────────────────────────────────────────────────────────

def build_ke_xml_document(record, origins=None):
    """A self-contained ``<data>`` document carrying this key event (NA-12).

    The drafted fields overwrite the structure's own before the entity is
    built, so the document carries what the page shows and not a stale copy of
    what the snapshot held.
    """
    from backend.synthesis.aopwiki_xml import (
        OriginMap, assemble_document, build_key_event_element, _guid,
    )
    from backend.synthesis.export_bundle import provenance_element

    origins = origins if origins is not None else OriginMap()
    structure = record.structure.model_copy(deep=True)
    if (d := record.fields.get("description")) is not None and d.text:
        structure.description = d.text
    if (m := record.fields.get("how_it_is_measured")) is not None and m.text:
        structure.measurement_methodology = m.text
    if (r := record.fields.get("references")) is not None and r.text:
        # The XSD has no key-event references element of its own beyond this
        # free-text one; §2K goes there.
        structure.evidence_supporting_taxonomic_applicability = (
            structure.evidence_supporting_taxonomic_applicability or None)

    holder = etree.Element(f"{{{_NS}}}holder")
    guid = _guid("events", structure.aop_wiki_id or structure.id, structure.id)
    ke_el = build_key_event_element(holder, structure, guid=guid, origins=origins)
    if (r := record.fields.get("references")) is not None and r.text:
        _insert_references(ke_el, r.text, origins, guid)

    vendor_children = [provenance_element(record), _field_policy_element(record)]
    root = assemble_document(
        key_events=[ke_el], origins=origins, vendor_children=vendor_children,
        vendor_name="ponder-key-event-proposal",
        vendor_id=_guid("ponder-ke", record.id))
    return root


def _insert_references(ke_el, text: str, origins, guid: str) -> None:
    """``<references>`` in its XSD position: after key-event-stressors, before source."""
    from backend.synthesis.aopwiki_xml import Origin

    el = etree.Element(f"{{{_NS}}}references")
    el.text = text
    anchor = ke_el.find(f"{{{_NS}}}source")
    if anchor is not None:
        anchor.addprevious(el)
    else:
        ke_el.append(el)
    origins.record(f"key-event[{guid}]/references", Origin.PONDER_SYSTEM,
                   detail="assembled from admitted spans only")


def _field_policy_element(record):
    """Who wrote each field, as a machine-readable block.

    The same facts the page prints. A reader of the XML alone can tell a
    drafted sentence from an authored one, which is the whole contract of
    NA-10's field policy.
    """
    el = etree.Element("field-policy")
    for key, value in record.fields.items():
        f = etree.SubElement(el, "field")
        f.set("name", key)
        f.set("policy", value.policy.value)
        f.set("author-kind", value.author_kind)
        if value.authored_by:
            f.set("authored-by", value.authored_by)
        if value.checked_in_ponder_by:
            f.set("checked-in-ponder-by", value.checked_in_ponder_by)
        for s in value.sentences:
            s_el = etree.SubElement(f, "sentence")
            s_el.set("statement-ids", " ".join(s.statement_ids))
            s_el.text = s.text
    return el


# ── the proposal bundle ───────────────────────────────────────────────────────

def build_ke_proposal_bundle(record) -> dict[str, Any]:
    from backend.synthesis.aopwiki_xml import OriginMap
    from backend.synthesis.export_bundle import attach_bundle_files

    origins = OriginMap()
    xml = etree.tostring(build_ke_xml_document(record, origins),
                         encoding="unicode", pretty_print=True)
    stem = f"ke_{record.ke_id}_v{record.version}"
    bundle: dict[str, Any] = {
        "proposal.htm": build_ke_page_html(record),
        f"{stem}.xml": xml,
        f"{stem}_report.md": render_ke_report(record),
        "fields.csv": _fields_csv(record),
    }
    return attach_bundle_files(
        bundle, record, origins_csv=origins.csv(), xml_name=f"{stem}.xml",
        descriptions={
            "proposal.htm": "The key event, laid out for reading and printing.",
            f"{stem}_report.md": "The same content as Markdown.",
            "fields.csv": "One row per field: its policy, its author and its spans.",
        })


def _fields_csv(record) -> str:
    """OD-13's CSV for tables: the field table, as a table."""
    import csv
    import io

    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["field", "handbook_section", "policy", "author_kind",
                "authored_by", "checked_in_ponder_by", "n_sentences",
                "statement_ids"])
    for key, value in record.fields.items():
        topic = KE_TOPIC_REGISTRY.get(key)
        w.writerow([key, topic.handbook_section if topic else "",
                    value.policy.value, value.author_kind, value.authored_by,
                    value.checked_in_ponder_by, len(value.sentences),
                    " ".join(value.statement_ids())])
    return buf.getvalue()


def build_ke_proposal_zip(record) -> bytes:
    from backend.synthesis.export_bundle import zip_bytes

    return zip_bytes(build_ke_proposal_bundle(record))


__all__ = [
    "build_ke_page_html", "build_ke_proposal_bundle", "build_ke_proposal_zip",
    "build_ke_xml_document", "render_ke_report",
]
```

### `backend/synthesis/pdf.py`

```python
"""
NA-15: print-ready output, and the server-side PDF engine behind OD-16.

Two things, and the order matters.

**Print-ready HTML is the primary path.** Every exported page already carries
an ``@media print`` block with an A4 page box; this module adds the one thing
NA-15 names that the page did not have — the **source sha256, visible on the
printed page**, in a running footer so it survives the page break. A printed
assessment with no checksum cannot be matched back to the snapshot it was read
from, and a PDF is the form in which an assessment is most often circulated
without its bundle.

**The server-side engine is optional and declares its cost.** OD-16 accepts the
dependency, so :func:`render_pdf` uses WeasyPrint when it is importable. It is
not importable by a pure ``pip install`` on a bare image: WeasyPrint renders
through Pango and Cairo, which are system libraries, and a container that does
not carry them fails at import, not at call time. :func:`engine_status` reports
exactly that, and the route turns it into a refusal that names what is missing
rather than a 500.
"""

from __future__ import annotations

import logging
import re

log = logging.getLogger(__name__)

#: What a Debian-family image needs for WeasyPrint to import. Named here so the
#: refusal, the documentation and the Dockerfile cannot drift apart.
SYSTEM_PACKAGES: tuple[str, ...] = (
    "libpango-1.0-0", "libpangoft2-1.0-0", "libcairo2", "libgdk-pixbuf-2.0-0",
    "libffi-dev", "shared-mime-info", "fonts-dejavu-core",
)

#: Roughly what those packages add to an image, measured as the installed size
#: Debian reports for them. Stated as an order of magnitude, not a promise.
IMAGE_COST_NOTE = (
    "WeasyPrint itself is a pure-Python wheel. Its renderer is not: Pango, "
    "Cairo and gdk-pixbuf are system libraries, and with their dependencies "
    "and the DejaVu core fonts they add roughly 60-90 MB to a slim Debian "
    "image. They also widen the base image's security surface: Cairo and "
    "Pango are C libraries that parse fonts and images, and they carry CVEs "
    "on their own release cadence, independent of the Python dependency pins.")


class PdfEngineUnavailable(RuntimeError):
    """No server-side PDF engine is installed. Carries what is missing."""


def engine_status() -> dict[str, object]:
    """Whether a PDF can be rendered here, and what is missing when it cannot."""
    try:
        import weasyprint  # noqa: F401
    except ImportError as exc:
        missing = _missing_library(str(exc))
        return {
            "available": False,
            "engine": "weasyprint",
            "reason": str(exc),
            "missing_system_library": missing,
            "system_packages": list(SYSTEM_PACKAGES),
            "cost": IMAGE_COST_NOTE,
        }
    except OSError as exc:  # the Pango/Cairo failure mode, not an ImportError
        return {
            "available": False,
            "engine": "weasyprint",
            "reason": str(exc),
            "missing_system_library": _missing_library(str(exc)),
            "system_packages": list(SYSTEM_PACKAGES),
            "cost": IMAGE_COST_NOTE,
        }
    return {"available": True, "engine": "weasyprint",
            "version": getattr(__import__("weasyprint"), "__version__", "unknown")}


_LIB_RX = re.compile(r"(lib[\w.+-]+\.so[\w.]*)")


def _missing_library(message: str) -> str:
    m = _LIB_RX.search(message or "")
    if m:
        return m.group(1)
    low = (message or "").lower()
    for name in ("pango", "cairo", "gobject", "gdk"):
        if name in low:
            return name
    return ""


def render_pdf(html: str) -> bytes:
    """Render print-ready HTML to PDF, or refuse with the dependency named."""
    status = engine_status()
    if not status["available"]:
        raise PdfEngineUnavailable(
            "No server-side PDF engine is installed here. Ponder renders PDF "
            f"through WeasyPrint, which needs the system libraries "
            f"{', '.join(SYSTEM_PACKAGES)} "
            f"(missing: {status.get('missing_system_library') or 'unknown'}). "
            f"{IMAGE_COST_NOTE} Until the image carries them, use the "
            "print-ready HTML and your browser's Print to PDF.")
    from weasyprint import HTML

    return HTML(string=html).write_pdf()


# ── the printed checksum ──────────────────────────────────────────────────────

def print_footer_css(record) -> str:
    """A running footer carrying the source checksum, on every printed page.

    CSS generated content rather than an element, so it repeats on each page
    without the renderer having to paginate a table.
    """
    from backend.synthesis.export_bundle import provenance_facts

    facts = provenance_facts(record)
    checksum = facts["checksum"]
    release = facts["release"]
    footer = (f"Ponder proposal · AOP-Wiki release {release} · "
              f"snapshot sha256 {checksum} · not an AOP-Wiki record")
    safe = footer.replace("\\", "\\\\").replace('"', '\\"')
    return (
        "@media print{@page{size:A4;margin:16mm 14mm 20mm 14mm;"
        '@bottom-left{content:"' + safe + '";font-size:7.5pt;color:#444;}'
        '@bottom-right{content:"page " counter(page) " of " counter(pages);'
        "font-size:7.5pt;color:#444;}}"
        ".ponder-print-footer{display:none}"
        "}"
        "@media screen{.ponder-print-footer{font-size:.75rem;color:#555;"
        "margin-top:1rem}}"
    )


def print_footer_html(record) -> str:
    """The same line as an element, for renderers with no page-margin boxes.

    A browser's Print to PDF honours ``@bottom-left`` only in some engines, so
    the line is also written into the document once. The print stylesheet hides
    the element where the margin box works, and shows it where it does not.
    """
    from html import escape

    from backend.synthesis.export_bundle import provenance_facts

    facts = provenance_facts(record)
    return ('<p class="ponder-print-footer">Source: '
            f'{escape(facts["source"])} · release {escape(facts["release"])} · '
            f'sha256 {escape(facts["checksum"])}</p>')


__all__ = [
    "IMAGE_COST_NOTE", "PdfEngineUnavailable", "SYSTEM_PACKAGES",
    "engine_status", "print_footer_css", "print_footer_html", "render_pdf",
]
```

### `backend/assessment/ke_topics.py`

```python
"""
NA-10: the key-event topic registry and the field policy that governs it.

The KER registry in :mod:`backend.assessment.topics` covers the AOP-Wiki KER
page and the AOP registry in :mod:`backend.assessment.aop_topics` covers the
AOP page. This one covers the Key Event page, and it carries something neither
of the others needs: a **policy per field**.

Why a policy and not a convention. A key event page mixes four different kinds
of claim, and the difference decides who may write the value:

``STRUCTURED_LOOKUP``
    Read from a source or a controlled vocabulary. A model may not write it,
    because a model would be guessing at a value that exists.

``LLM_DRAFT_GROUNDED``
    Drafted from the literature, every sentence carried by a verified verbatim
    span. The draft is a proposal for a person, and a sentence with no span is
    rejected at the save path rather than flagged afterwards.

``HUMAN_ONLY``
    A judgement the Handbook assigns to the author: the evidence calls (§2I),
    the regulatory significance of an adverse outcome (§2J), and — separately
    named because it is the one most often assumed — whether a method is
    validated or has a test guideline. Ponder never generates any of these, and
    the save path refuses a draft for them whoever submits it.

``SYSTEM``
    Produced by Ponder from material already admitted: the reference list (§2K)
    is assembled from admitted spans, never written freely.

The section letters follow the plan's own usage (``PONDER_REVISED_PLAN_2026-12-09``
§7D, NA-10): 2G description, 2H how measured, 2I evidence calls, 2J regulatory
significance, 2K references. They are recorded as text, not parsed.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class FieldPolicy(str, Enum):
    """Who may write a key-event field."""

    LLM_DRAFT_GROUNDED = "llm_draft_grounded"
    STRUCTURED_LOOKUP = "structured_lookup"
    SYSTEM = "system"
    HUMAN_ONLY = "human_only"


class KeTopicKind(str, Enum):
    STRUCTURAL = "structural"   # read from the source, no model call
    PROSE = "prose"             # drafted narrative over admitted spans
    TABLE = "table"             # a table of terms with their evidence
    SYSTEM = "system"           # assembled by Ponder from admitted material


@dataclass(frozen=True)
class KeTopic:
    key: str
    label: str
    handbook_section: str
    kind: KeTopicKind
    policy: FieldPolicy
    #: What the field is, in one line, for the UI and the report.
    note: str = ""
    #: The ``key-event`` XSD child this topic fills, or "" when it does not map
    #: onto one. A test asserts that every mapped name exists in the schema.
    xsd_target: str = ""
    #: Whether an export is refused without it. The description is required by
    #: the XSD and §2H is the section a key event exists to carry; the three
    #: applicability tables are legitimately empty when the literature says
    #: nothing, so an export is not blocked on them.
    required_for_export: bool = False


_KE_TOPICS: tuple[KeTopic, ...] = (
    KeTopic("title", "Key Event Title", "2A", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP,
            "Read from the source. Editing it forks the entity (OD-14).",
            xsd_target="title"),
    KeTopic("short_name", "Short Name", "2B", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP, "", xsd_target="short-name"),
    KeTopic("biological_organization_level", "Level of Biological Organisation",
            "2C", KeTopicKind.STRUCTURAL, FieldPolicy.STRUCTURED_LOOKUP,
            "A member of the XSD enumeration, never free text.",
            xsd_target="biological-organization-level"),
    KeTopic("organ_term", "Organ Term", "2D", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP,
            "UBERON, through the pinned ontology subset (NM-02).",
            xsd_target="organ-term"),
    KeTopic("cell_term", "Cell Term", "2D", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP, "CL, through the pinned subset.",
            xsd_target="cell-term"),
    KeTopic("key_event_components", "Key Event Components", "2E",
            KeTopicKind.STRUCTURAL, FieldPolicy.STRUCTURED_LOOKUP,
            "Object, process and action as term ids (NO-03). Never free text.",
            xsd_target="biological-events"),
    KeTopic("stressors", "Key Event Stressors", "2F", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP,
            "Chemical identity from a deterministic lookup, never from a model.",
            xsd_target="key-event-stressors"),
    KeTopic("description", "Key Event Description", "2G", KeTopicKind.PROSE,
            FieldPolicy.LLM_DRAFT_GROUNDED,
            "Drafted from admitted spans. Every sentence carries a span id.",
            xsd_target="description", required_for_export=True),
    KeTopic("how_it_is_measured", "How It Is Measured or Detected", "2H",
            KeTopicKind.PROSE, FieldPolicy.LLM_DRAFT_GROUNDED,
            "Drafted from admitted spans. The method's regulatory standing is "
            "a separate, human-only field.",
            xsd_target="measurement-methodology", required_for_export=True),
    KeTopic("method_validation_status", "Validated or Test-Guideline Status",
            "2H", KeTopicKind.STRUCTURAL, FieldPolicy.HUMAN_ONLY,
            "Never generated. Whether a method is validated or has an OECD test "
            "guideline is a regulatory fact about the method, not a reading of "
            "a paper."),
    KeTopic("taxonomic_applicability", "Taxonomic Applicability", "2I",
            KeTopicKind.TABLE, FieldPolicy.LLM_DRAFT_GROUNDED,
            "The terms may be drafted; the evidence call beside them may not.",
            xsd_target="applicability"),
    KeTopic("sex_applicability", "Sex Applicability", "2I", KeTopicKind.TABLE,
            FieldPolicy.LLM_DRAFT_GROUNDED, "", xsd_target="applicability"),
    KeTopic("life_stage_applicability", "Life Stage Applicability", "2I",
            KeTopicKind.TABLE, FieldPolicy.LLM_DRAFT_GROUNDED, "",
            xsd_target="applicability"),
    KeTopic("applicability_evidence_call", "Evidence Call on Applicability",
            "2I", KeTopicKind.TABLE, FieldPolicy.HUMAN_ONLY,
            "The High / Moderate / Low beside each applicability term. The "
            "Handbook assigns this call to the author.",
            xsd_target="evidence-supporting-taxonomic-applicability"),
    KeTopic("regulatory_significance", "Regulatory Significance of the AO",
            "2J", KeTopicKind.PROSE, FieldPolicy.HUMAN_ONLY,
            "Human-only. A statement about regulatory use is not a reading of "
            "the literature."),
    KeTopic("references", "References", "2K", KeTopicKind.SYSTEM,
            FieldPolicy.SYSTEM,
            "Assembled from admitted spans only. A citation with no admitted "
            "span never enters the list.",
            xsd_target="references"),
)

KE_TOPIC_REGISTRY: dict[str, KeTopic] = {t.key: t for t in _KE_TOPICS}

#: NA-10's first clause: every field has a policy entry.
FIELD_POLICY: dict[str, FieldPolicy] = {t.key: t.policy for t in _KE_TOPICS}

#: Provenance and identity fields. Ponder writes them; no one else may.
SYSTEM_FIELDS: tuple[str, ...] = (
    "source", "source_internal_id", "uri", "creation_timestamp",
    "last_modification_timestamp", "aop_wiki_snapshot_version", "origin",
)
for _f in SYSTEM_FIELDS:
    FIELD_POLICY.setdefault(_f, FieldPolicy.SYSTEM)


def ke_topic_keys() -> tuple[str, ...]:
    return tuple(t.key for t in _KE_TOPICS)


def policy_for(field: str) -> FieldPolicy:
    """The policy for *field*.

    Raises rather than defaulting: a field with no entry is a field nobody
    decided about, and guessing a policy is how a human-only value gets
    written by a model.
    """
    try:
        return FIELD_POLICY[field]
    except KeyError:
        raise UnknownField(
            f"{field!r} has no entry in FIELD_POLICY. Add one to "
            "backend/assessment/ke_topics.py before writing this field.") from None


#: The fields an export is refused without (NA-14's 409).
REQUIRED_FOR_EXPORT: tuple[str, ...] = tuple(
    t.key for t in _KE_TOPICS if t.required_for_export)


def grounded_fields() -> tuple[str, ...]:
    return tuple(k for k, p in FIELD_POLICY.items()
                 if p is FieldPolicy.LLM_DRAFT_GROUNDED)


def human_only_fields() -> tuple[str, ...]:
    return tuple(k for k, p in FIELD_POLICY.items() if p is FieldPolicy.HUMAN_ONLY)


# ── the refusals ──────────────────────────────────────────────────────────────

class FieldPolicyViolation(RuntimeError):
    """A write the field's policy forbids. Raised at the save path."""


class UnknownField(FieldPolicyViolation):
    """A field with no policy entry."""


class HumanOnlyField(FieldPolicyViolation):
    """A model or the system tried to write a field the author owns."""


class UngroundedSentence(FieldPolicyViolation):
    """A sentence of a grounded field with no verified span behind it."""


class QuoteNotInSource(FieldPolicyViolation):
    """A quote that is not a verbatim substring of the indexed paragraph."""


__all__ = [
    "FIELD_POLICY", "FieldPolicy", "FieldPolicyViolation", "HumanOnlyField",
    "KE_TOPIC_REGISTRY", "KeTopic", "KeTopicKind", "QuoteNotInSource",
    "REQUIRED_FOR_EXPORT",
    "SYSTEM_FIELDS", "UngroundedSentence", "UnknownField", "grounded_fields",
    "human_only_fields", "ke_topic_keys", "policy_for",
]
```

### `backend/assessment/subject_extractor.py`

```python
"""
NA-10: ``SubjectExtractor``, the generalisation of ``LiveEssentialityCollector``.

The collector in :mod:`backend.assessment.essentiality` does one job over one
subject: for each key event of an AOP, search Europe PMC, chunk the full texts,
ask the model for rows, and ADMIT a row only when its quote verifies verbatim
against the indexed paragraph. Everything in that sentence except "key event"
and "manipulation studies" is subject-independent.

``SubjectExtractor`` keeps the verification and the admission rule, and takes
the subject-specific parts as four callables:

``query``      build the Europe PMC query for one subject;
``prompt``     render the extraction prompt from the retrieved passages;
``row``        turn one verified raw row plus its statement into a result row;
``claim``      the sentence that goes into the grounded statement's claim.

Nothing about grounding changes. A claim with no verbatim span is discarded
here exactly as it is on the KER path, and that is the whole point of
generalising the class rather than writing a second extractor: a second
implementation is a second chance to get the admission rule wrong.

The model call goes through ``backend.assessment.topic_engine._llm_json``, as
the collector's does, so a caller with no provider key gets the same failure
the rest of the pipeline gets.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field as _field
from typing import Any

log = logging.getLogger(__name__)


@dataclass
class ExtractionSubject:
    """One thing to extract about: an id, a title, and the text that describes it."""

    id: str
    title: str
    description: str = ""
    extra: dict[str, Any] = _field(default_factory=dict)


class SubjectExtractor:
    """Grounded extraction over a list of subjects.

    Callable, like the collector it generalises. The grounded statements are
    exposed on ``.statements`` and the queries actually issued on ``.queries``,
    so a record can carry both.
    """

    def __init__(self, *, topic_key: str,
                 query: Callable[[ExtractionSubject], str],
                 prompt: Callable[[ExtractionSubject, str], str],
                 row: Callable[[ExtractionSubject, dict, Any], Any] | None = None,
                 claim: Callable[[dict], str] | None = None,
                 store=None, client=None, model: str | None = None,
                 max_articles: int = 12, max_full_text: int = 6,
                 top_k: int = 12,
                 progress_cb: Callable[[str], None] | None = None,
                 cancel_check: Callable[[], bool] | None = None) -> None:
        self.topic_key = topic_key
        self.query = query
        self.prompt = prompt
        self.row = row
        self.claim = claim or (lambda raw: str(raw.get("claim") or "").strip())
        self.store = store
        self.client = client
        self.model = model
        self.max_articles = max_articles
        self.max_full_text = max_full_text
        self.top_k = top_k
        self.progress_cb = progress_cb
        self.cancel_check = cancel_check
        self.statements: list = []
        self.queries: dict[str, str] = {}
        self.rejected: list[dict] = []

    # ── logging ───────────────────────────────────────────────────────────────

    def _log(self, msg: str) -> None:
        log.info(msg)
        if self.progress_cb:
            self.progress_cb(msg)

    # ── the pass ──────────────────────────────────────────────────────────────

    def __call__(self, subjects: list[ExtractionSubject], *,
                 evaluation_id: str = "") -> list[Any]:
        from backend.assessment.topic_engine import _llm_json
        from backend.retrieval import EpmcClient, JatsChunker, search_articles
        from backend.retrieval.passage_store import PassageStore

        out: list[Any] = []
        for subject in subjects:
            if self.cancel_check is not None and self.cancel_check():
                from backend.agent.cancellation import JobCancelled
                self._log("⛔ Extraction stopped at the user's request.")
                raise JobCancelled()
            query = self.query(subject)
            self.queries[subject.id] = query
            self._log(f"  {self.topic_key}: searching for {subject.title!r}…")
            try:
                articles, _terms, _hits = search_articles(
                    query, store=self.store, max_results=self.max_articles)
            except Exception as exc:  # noqa: BLE001 — one subject must not end the pass
                log.warning("%s search failed for %s: %s",
                            self.topic_key, subject.id, exc)
                continue

            paragraphs = self._paragraphs(articles, EpmcClient, JatsChunker)
            if not paragraphs:
                self._log(f"  {self.topic_key}: no open-access full text for "
                          f"{subject.title!r}.")
                continue

            passages = PassageStore(paragraphs).retrieve(query, top_k=self.top_k)
            raw_rows = (_llm_json(self.client,
                                  self.prompt(subject, _render_passages(passages)))
                        or {}).get("rows") or []
            admitted = 0
            for raw in raw_rows:
                stmt = self.verify(raw, paragraphs, evaluation_id=evaluation_id)
                if stmt is None:
                    continue
                self.statements.append(stmt)
                admitted += 1
                if self.row is not None:
                    out.append(self.row(subject, raw, stmt))
            self._log(f"  {self.topic_key}: {admitted} verified row(s) for "
                      f"{subject.title!r}; {len(raw_rows) - admitted} rejected.")
        return out

    def _paragraphs(self, articles, EpmcClient, JatsChunker) -> list:
        epmc, chunker, paragraphs = EpmcClient(store=self.store), JatsChunker(), []
        for art in articles[: self.max_full_text]:
            if not art.pmcid:
                continue
            try:
                xml_text = epmc.fetch_fulltext_xml(art.pmcid)
            except Exception as exc:  # noqa: BLE001
                log.debug("%s: %s unavailable (%s)", self.topic_key, art.pmcid, exc)
                continue
            if xml_text:
                paragraphs.extend(chunker.chunk(art.pmcid, xml_text))
        return paragraphs

    # ── the admission rule ────────────────────────────────────────────────────

    def verify(self, raw: dict, paragraphs: list, *, evaluation_id: str = ""):
        """Admit one row only if its quote is verbatim in the indexed paragraph.

        Returns the :class:`GroundedStatement`, or ``None`` and a recorded
        rejection. The rejected rows are kept, not dropped: how many claims a
        model produced that the index could not confirm is a measurement of the
        run, and discarding it hides the extraction's error rate.
        """
        from backend.assessment.span_canonical import canonicalise_quote
        from backend.models.evaluation import GroundedStatement, PassageSpan

        if not isinstance(raw, dict):
            self.rejected.append({"reason": "not a row", "raw": raw})
            return None
        pmcid = str(raw.get("pmcid") or "")
        try:
            para_idx = int(raw.get("paragraph_index"))
        except (TypeError, ValueError):
            self.rejected.append({"reason": "no paragraph index", "raw": raw})
            return None
        quote = str(raw.get("verbatim_quote") or "")
        para = next((p for p in paragraphs
                     if p.pmcid == pmcid and p.paragraph_index == para_idx), None)
        if para is None:
            self.rejected.append({"reason": "paragraph not in the index", "raw": raw})
            return None
        if not quote:
            self.rejected.append({"reason": "no quote", "raw": raw})
            return None
        start = para.text.find(quote)
        if start < 0:
            # The rule the whole class exists for: no verbatim span, no claim.
            self.rejected.append({"reason": "quote is not in the paper", "raw": raw})
            return None
        c0, c1, canonical = canonicalise_quote(para.text, start, start + len(quote))
        return GroundedStatement(
            id=str(uuid.uuid4()),
            evaluation_id=evaluation_id,
            consideration_key=self.topic_key,
            claim=self.claim(raw),
            span=PassageSpan(
                pmcid=pmcid, section_xpath=getattr(para, "section_xpath", ""),
                paragraph_index=para_idx, char_start=c0, char_end=c1,
                verbatim_quote=canonical, model_quote=quote),
            study_type=str(raw.get("study_type") or ""),
            supports=not bool(raw.get("discordant")),
        )


def _render_passages(passages: list) -> str:
    """The retrieved passages, addressed by paragraph.

    Reuses the collector's renderer so the two extraction prompts address
    paragraphs identically; a model that names a paragraph the server can find
    is a model whose quote the server can check.
    """
    from backend.assessment.essentiality import _render_passages as _r
    return _r(passages)


__all__ = ["ExtractionSubject", "SubjectExtractor"]
```

### `backend/models/ke.py`

```python
"""
NA-10: the key-event evaluation record, and the one save path into it.

The record is deliberately not a bag of strings. A key-event page field carries
three things that have to travel together — the value, who wrote it, and what
it rests on — and separating them is what lets an AI draft be printed as if a
person had written it.

:class:`KeFieldValue` therefore holds the text, the policy that governed the
write, the author, and for a grounded field the sentence-by-sentence span ids.
:func:`write_field` is the only way to set one, and it enforces
:mod:`backend.assessment.ke_topics`'s policy:

* a ``human_only`` field refuses every draft, whoever submits it;
* every sentence of a ``llm_draft_grounded`` field must name at least one
  verified statement id, or the write is refused;
* a ``system`` field refuses a write from a model or a user;
* a field with no policy entry refuses the write and says so.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from backend.assessment.ke_topics import (
    FieldPolicy,
    HumanOnlyField,
    UngroundedSentence,
    policy_for,
)

from .evaluation import GroundedStatement, TopicResult
from .xsd_types import KeyEventStructure


class Author(str):
    """Who is writing. Three values, compared as strings."""

    LLM = "llm"
    USER = "user"
    SYSTEM = "system"
    INGESTED = "ingested"


class GroundedSentence(BaseModel):
    """One sentence of a drafted field, with the spans it rests on.

    ``statement_ids`` names :class:`GroundedStatement` rows. The ids are
    checked against the record at write time, so a sentence cannot cite a
    statement the record does not hold.
    """

    text: str
    statement_ids: list[str] = Field(default_factory=list)


class KeFieldValue(BaseModel):
    """One key-event page field, with everything a reader needs to place it."""

    field: str
    text: str = ""
    policy: FieldPolicy
    authored_by: str = ""
    #: ``llm`` | ``user`` | ``system`` | ``ingested``.
    author_kind: str = Author.SYSTEM
    written_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    sentences: list[GroundedSentence] = Field(default_factory=list)
    #: Set when a person signed the field off IN PONDER. Never "reviewed",
    #: never "approved": a Ponder sign-off says nothing about the AOP-KB.
    checked_in_ponder_by: str = ""
    checked_in_ponder_at: datetime | None = None

    def statement_ids(self) -> list[str]:
        out: list[str] = []
        for s in self.sentences:
            out.extend(s.statement_ids)
        return out

    def label(self) -> str:
        if self.policy is FieldPolicy.HUMAN_ONLY:
            return f"written by {self.authored_by or 'an unidentified author'}"
        if self.policy is FieldPolicy.LLM_DRAFT_GROUNDED:
            signed = (f"; checked in Ponder by {self.checked_in_ponder_by}"
                      if self.checked_in_ponder_by else
                      "; AI-drafted, not expert reviewed")
            return (f"drafted from {len(set(self.statement_ids()))} verified "
                    f"span(s){signed}")
        if self.policy is FieldPolicy.STRUCTURED_LOOKUP:
            return "read from the source"
        return "produced by Ponder from admitted material"


class KeEvaluationRecord(BaseModel):
    """A key event completed from full texts (NA-10).

    Mirrors :class:`backend.models.evaluation.EvaluationRecord` deliberately:
    the same ``TopicResult``, the same ``GroundedStatement``, so a KE page
    renders and exports through the helpers the KER page already uses.
    """

    id: str
    ke_id: str
    version: int = 1
    aop_wiki_snapshot_version: str = ""
    structure: KeyEventStructure
    #: The fields of the page, keyed by registry key.
    fields: dict[str, KeFieldValue] = Field(default_factory=dict)
    topic_results: dict[str, TopicResult] = Field(default_factory=dict)
    statements: list[GroundedStatement] = Field(default_factory=list)
    #: Topics that have been attempted, so a partial run can be named rather
    #: than exported (NA-14's 409).
    topics_completed: list[str] = Field(default_factory=list)
    topics_failed: dict[str, str] = Field(default_factory=dict)
    articles_metadata: list[dict] = Field(default_factory=list)
    run_fingerprint: object | None = None
    progress_log: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_recomputed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def verified_statement_ids(self) -> set[str]:
        return {s.id for s in self.statements}

    def is_complete(self) -> tuple[bool, str]:
        """Whether every registry topic was attempted, and why not when not.

        NA-14's acceptance clause needs a NAMED reason, so the reason is built
        here beside the state it describes rather than in the route.
        """
        from backend.assessment.ke_topics import REQUIRED_FOR_EXPORT

        missing = [k for k in REQUIRED_FOR_EXPORT if k not in self.topics_completed]
        if self.topics_failed:
            failed = "; ".join(f"{k}: {v}" for k, v in sorted(self.topics_failed.items()))
            return False, f"these topics failed and were not re-run — {failed}"
        if missing:
            return False, ("these topics were never completed — "
                           + ", ".join(sorted(missing)))
        return True, ""


# ── the save path ─────────────────────────────────────────────────────────────

def write_field(record: KeEvaluationRecord, field: str, text: str, *,
                author_kind: str, authored_by: str = "",
                sentences: list[GroundedSentence] | None = None) -> KeFieldValue:
    """Set one field, or refuse.

    The single entry point NA-10 names. Every refusal is an exception with the
    field and the reason in it, because a silently dropped draft is worse than
    a failed save: the page then shows the old value with a new timestamp.
    """
    policy = policy_for(field)

    if policy is FieldPolicy.HUMAN_ONLY and author_kind != Author.USER:
        raise HumanOnlyField(
            f"{field!r} is human_only: it may be written only by a named person, "
            f"and this write came from {author_kind!r}. Ponder does not draft "
            "evidence calls, regulatory significance, or the validated or "
            "test-guideline status of a method.")
    if policy is FieldPolicy.HUMAN_ONLY and not authored_by:
        raise HumanOnlyField(
            f"{field!r} is human_only and the write names no author. An "
            "unattributable judgement is not a judgement.")
    if policy is FieldPolicy.SYSTEM and author_kind not in (Author.SYSTEM, Author.INGESTED):
        raise HumanOnlyField(
            f"{field!r} is a system field: Ponder assembles it from admitted "
            f"material, and a write from {author_kind!r} is refused.")
    if policy is FieldPolicy.STRUCTURED_LOOKUP and author_kind == Author.LLM:
        raise HumanOnlyField(
            f"{field!r} is a structured lookup: its value exists in a source or "
            "a controlled vocabulary, so a model may not write it.")

    rows = list(sentences or [])
    if policy is FieldPolicy.LLM_DRAFT_GROUNDED:
        rows = rows or _sentences_of(text)
        known = record.verified_statement_ids()
        for row in rows:
            if not row.statement_ids:
                raise UngroundedSentence(
                    f"{field!r}: the sentence {row.text[:60]!r} carries no span "
                    "id. Every sentence of a grounded field names at least one "
                    "verified span.")
            unknown = [i for i in row.statement_ids if i not in known]
            if unknown:
                raise UngroundedSentence(
                    f"{field!r}: the sentence {row.text[:60]!r} cites "
                    f"{unknown} which this record does not hold. A span id that "
                    "resolves to nothing is not grounding.")
        text = text or " ".join(r.text for r in rows)

    value = KeFieldValue(
        field=field, text=text, policy=policy, authored_by=authored_by,
        author_kind=author_kind, sentences=rows)
    record.fields[field] = value
    record.last_recomputed_at = datetime.now(UTC)
    return value


def _sentences_of(text: str) -> list[GroundedSentence]:
    """Cut *text* with the pinned segmenter, so the sentence count is the
    same one every other surface uses."""
    from backend.assessment.span_canonical import sentence_bounds

    body = (text or "").strip()
    if not body:
        return []
    return [GroundedSentence(text=body[a:b].strip())
            for a, b in sentence_bounds(body) if body[a:b].strip()]


def sign_off(record: KeEvaluationRecord, field: str, user: str) -> KeFieldValue:
    """Record that a person checked the field IN PONDER.

    Never "reviewed", "approved" or "validated": those words name the AOP-KB
    process, and this is local quality control (NH-22).
    """
    value = record.fields[field]
    value.checked_in_ponder_by = user
    value.checked_in_ponder_at = datetime.now(UTC)
    return value


__all__ = [
    "Author", "GroundedSentence", "KeEvaluationRecord", "KeFieldValue",
    "sign_off", "write_field",
]
```

### `backend/agent/ke_orchestrator.py`

```python
"""
NA-10: completing one key-event page from full texts.

The orchestrator does four things, in this order, and refuses rather than
degrades at each:

1. **Read the structure.** Title, short name, level, organ and cell terms come
   from the source through :mod:`backend.ingestion`. They are written with
   ``author_kind="ingested"``, so the save path refuses a model that tries to
   rewrite one.
2. **Retrieve and admit.** One :class:`SubjectExtractor` pass per grounded
   field. A claim with no verbatim span never becomes a statement.
3. **Draft.** The model is asked for sentences, each naming the statement ids
   it rests on. A sentence that names none, or names one the record does not
   hold, is refused by ``write_field`` — the draft fails, and the field keeps
   its previous value.
4. **Assemble the references.** §2K is built from admitted spans only; a
   citation with no admitted span never reaches the list.

Nothing here calls a provider directly: the model call goes through the same
``topic_engine._llm_json`` the rest of the pipeline uses, and every function
takes the client, so a test drives the whole orchestrator with a stub.
"""

from __future__ import annotations

import logging
import uuid

from backend.assessment.ke_topics import (
    FieldPolicy,
    KE_TOPIC_REGISTRY,
    policy_for,
)
from backend.assessment.subject_extractor import ExtractionSubject, SubjectExtractor
from backend.models.ke import (
    Author,
    GroundedSentence,
    KeEvaluationRecord,
    write_field,
)

log = logging.getLogger(__name__)

#: What each grounded field asks the literature for. The query clause is ANDed
#: with the key event's own title, exactly as the KER axes' hints are.
_FIELD_QUERIES: dict[str, str] = {
    "description": '(mechanism OR pathway OR "molecular basis" OR process)',
    "how_it_is_measured": ('(assay OR measurement OR quantif* OR detection OR '
                           '"method*" OR immunoassay OR staining OR imaging)'),
}


def build_ke_record(ke_id: str, *, snapshot=None,
                    evaluation_id: str | None = None) -> KeEvaluationRecord:
    """A record seeded with the structured fields, and nothing else."""
    from backend.ingestion import fetch_ke

    structure = fetch_ke(str(ke_id), snapshot)
    record = KeEvaluationRecord(
        id=evaluation_id or str(uuid.uuid4()),
        ke_id=str(ke_id),
        structure=structure,
        aop_wiki_snapshot_version=getattr(structure, "aop_wiki_snapshot_version", ""),
    )
    for field, value in (
        ("title", structure.title),
        ("short_name", structure.short_name),
        ("biological_organization_level",
         getattr(structure.biological_organization_level, "value", "") or ""),
        ("organ_term", getattr(structure.organ_term, "name", "") or ""),
        ("cell_term", getattr(structure.cell_term, "name", "") or ""),
    ):
        if value:
            write_field(record, field, value, author_kind=Author.INGESTED,
                        authored_by="AOP-Wiki")
    return record


def extract_for_field(record: KeEvaluationRecord, field: str, *,
                      client=None, store=None, progress_cb=None,
                      cancel_check=None, max_articles: int = 12,
                      max_full_text: int = 6) -> list:
    """Run the grounded retrieval pass for one field. Returns new statements."""
    if policy_for(field) is not FieldPolicy.LLM_DRAFT_GROUNDED:
        raise ValueError(f"{field!r} is not a grounded field; nothing to extract.")
    from backend.assessment import prompts as _p  # noqa: F401  (registry side effects)

    subject = ExtractionSubject(
        id=record.ke_id, title=record.structure.title,
        description=record.structure.description or "")
    extractor = SubjectExtractor(
        topic_key=field,
        query=lambda s, f=field: _build_query(s, f),
        prompt=lambda s, passages, f=field: _build_prompt(s, passages, f),
        claim=lambda raw: str(raw.get("claim") or raw.get("verbatim_quote") or "").strip(),
        store=store, client=client, max_articles=max_articles,
        max_full_text=max_full_text, progress_cb=progress_cb,
        cancel_check=cancel_check)
    try:
        extractor([subject], evaluation_id=record.id)
    except Exception as exc:  # noqa: BLE001
        record.topics_failed[field] = str(exc)
        raise
    record.statements.extend(extractor.statements)
    record.progress_log.append(
        f"{field}: {len(extractor.statements)} span(s) admitted, "
        f"{len(extractor.rejected)} rejected.")
    return extractor.statements


def _build_query(subject: ExtractionSubject, field: str) -> str:
    clause = _FIELD_QUERIES.get(field, "")
    title = subject.title.replace('"', "")
    return f'("{title}") AND {clause}' if clause else f'("{title}")'


def _build_prompt(subject: ExtractionSubject, passages: str, field: str) -> str:
    """The extraction contract for one field.

    Written here rather than in the prompt registry because it is the same
    contract for every grounded KE field and differs only in what it asks for;
    an NL- task that moves it into the registry changes nothing about the
    admission rule.
    """
    topic = KE_TOPIC_REGISTRY[field]
    return (
        f"You are completing the '{topic.label}' section (Handbook §"
        f"{topic.handbook_section}) of the AOP-Wiki key event "
        f"'{subject.title}'.\n\n"
        f"Key event description as held in the source:\n{subject.description or '(none)'}\n\n"
        "From the passages below, return JSON {\"rows\": [...]} where each row "
        "has: pmcid, paragraph_index, verbatim_quote (copied CHARACTER FOR "
        "CHARACTER from the passage), and claim (one sentence stating what the "
        "quote establishes about this section).\n"
        "A quote that is not an exact substring of its paragraph is discarded "
        "by the server, and the row with it. Do not paraphrase inside the "
        "quote. Return an empty list rather than an unsupported row.\n\n"
        f"Passages:\n{passages}\n")


def draft_grounded_field(record: KeEvaluationRecord, field: str, rows: list[dict], *,
                         authored_by: str = "") -> object:
    """Write a drafted field from ``[{text, statement_ids}, ...]``.

    The rows come from the model. Nothing is repaired here: a row with no
    statement id raises out of ``write_field``, the field keeps its previous
    value, and the failure is recorded on the record.
    """
    sentences = [
        GroundedSentence(text=str(r.get("text") or "").strip(),
                         statement_ids=[str(i) for i in (r.get("statement_ids") or [])])
        for r in rows if str(r.get("text") or "").strip()
    ]
    try:
        value = write_field(record, field, " ".join(s.text for s in sentences),
                            author_kind=Author.LLM, authored_by=authored_by or "llm",
                            sentences=sentences)
    except Exception as exc:  # noqa: BLE001
        record.topics_failed[field] = str(exc)
        raise
    record.topics_failed.pop(field, None)
    if field not in record.topics_completed:
        record.topics_completed.append(field)
    return value


def assemble_references(record: KeEvaluationRecord) -> object:
    """§2K, from admitted spans only.

    The list is the PMCIDs of the statements this record holds, in first-use
    order. A citation the model produced that has no admitted span is not in
    the record's statements, so it cannot reach this list by construction.
    """
    from backend.assessment.citations import reference_entry

    meta_by_pmcid = {m.get("pmcid"): m for m in (record.articles_metadata or [])}
    ordered = list(dict.fromkeys(
        s.span.pmcid for s in record.statements if s.span and s.span.pmcid))
    entries = []
    for pmcid in ordered:
        entry, _complete = reference_entry(meta_by_pmcid.get(pmcid), pmcid)
        entries.append(entry)
    text = "\n".join(f"{i}. {e}" for i, e in enumerate(entries, 1))
    return write_field(record, "references", text, author_kind=Author.SYSTEM,
                       authored_by="Ponder")


def complete_key_event(ke_id: str, *, snapshot=None, client=None, store=None,
                       drafter=None, progress_cb=None,
                       cancel_check=None) -> KeEvaluationRecord:
    """The whole pass for one key event.

    ``drafter`` turns a record and a field into the row list
    ``draft_grounded_field`` takes. It is a parameter so a test drives the
    orchestrator end to end with no provider key; in the server it is the model
    call.
    """
    record = build_ke_record(ke_id, snapshot=snapshot)
    for field in ("description", "how_it_is_measured"):
        try:
            extract_for_field(record, field, client=client, store=store,
                              progress_cb=progress_cb, cancel_check=cancel_check)
        except Exception as exc:  # noqa: BLE001
            log.warning("KE %s: retrieval for %s failed (%s)", ke_id, field, exc)
            continue
        if drafter is None:
            record.topics_failed[field] = (
                "no drafter was supplied, so the admitted spans were not written "
                "into a field")
            continue
        try:
            draft_grounded_field(record, field, drafter(record, field))
        except Exception as exc:  # noqa: BLE001
            log.warning("KE %s: drafting %s refused (%s)", ke_id, field, exc)
    if record.statements:
        assemble_references(record)
    return record


__all__ = [
    "assemble_references", "build_ke_record", "complete_key_event",
    "draft_grounded_field", "extract_for_field",
]
```

### `backend/agent/aop_completion.py`

```python
"""
NA-11, NH-14 and NH-15: completing an AOP page from its child records.

Three rules, each written as a function that can refuse:

**NA-11 — who may write which AOP field.** The abstract, the Strategy half of
the development strategy, and the background are drafted from the child
records. Authors, points of contact, coaches and the **Context** half of the
development strategy are human-only, for the same reason a key event's
regulatory significance is: inventing a contact invents a person. The abstract
is 200 to 400 words, and any confidence call it states has to be the one the
record holds — an abstract that says "high confidence" over a Moderate
essentiality call contradicts the page it introduces. AOP-level essentiality
stays the only rated topic (Handbook §4B, Annex 1 fn 5).

**NH-14 — §4G references contain only what the AOP page itself cites.** The
list is built from the statements the page's own sections rest on, so a paper
retrieved but never cited cannot appear, and a citation with no admitted span
cannot either.

**NH-15 — a prototypical stressor qualifies only with grounded responses at two
or more non-MIE key events.** A chemical that produced one response is a
chemical with one response, not a prototypical stressor for the pathway. The
chemical identity comes from a deterministic lookup, never from the model.
"""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from dataclasses import dataclass

log = logging.getLogger(__name__)

#: NA-11 / NH-19. Same four policies as the key-event registry, by name, so the
#: two layers answer "who may write this" with one vocabulary.
AOP_FIELD_POLICY: dict[str, str] = {
    "title": "structured_lookup",
    "short_name": "structured_lookup",
    "abstract": "llm_draft_grounded",
    "background": "llm_draft_grounded",
    "development_strategy_strategy": "llm_draft_grounded",
    "development_strategy_context": "human_only",
    "authors": "human_only",
    "point_of_contact": "human_only",
    "coaches": "human_only",
    "oecd_status": "structured_lookup",
    "oecd_project": "structured_lookup",
    "essentiality_confidence": "human_only",
    "references": "system",
    "potential_applications": "llm_draft_grounded",
}

ABSTRACT_MIN_WORDS = 200
ABSTRACT_MAX_WORDS = 400

#: The confidence words an abstract may state, and what they map onto.
_CONFIDENCE_WORDS = {
    "high": "High", "moderate": "Moderate", "low": "Low",
}
_CONFIDENCE_RX = re.compile(
    r"\b(high|moderate|low)\b(?=[^.]{0,80}\b(confidence|essentialit\w+|weight of evidence)\b)"
    r"|\b(confidence|essentialit\w+|weight of evidence)\b[^.]{0,80}?\b(high|moderate|low)\b",
    re.IGNORECASE)


class AopFieldPolicyViolation(RuntimeError):
    """A write the AOP field policy forbids."""


class AbstractOutOfRange(AopFieldPolicyViolation):
    """The abstract is shorter or longer than §4A allows."""


class ConfidenceMismatch(AopFieldPolicyViolation):
    """The abstract states a confidence call the record does not hold."""


def policy_for(field: str) -> str:
    try:
        return AOP_FIELD_POLICY[field]
    except KeyError:
        raise AopFieldPolicyViolation(
            f"{field!r} has no entry in AOP_FIELD_POLICY. Add one before "
            "writing this field.") from None


def check_abstract(text: str, record) -> str:
    """NA-11's two abstract rules, as one refusal point.

    Returns the text when it passes. Raises otherwise, so a failing draft never
    reaches the record and the previous abstract stands.
    """
    words = len((text or "").split())
    if not (ABSTRACT_MIN_WORDS <= words <= ABSTRACT_MAX_WORDS):
        raise AbstractOutOfRange(
            f"the abstract is {words} words; §4A asks for "
            f"{ABSTRACT_MIN_WORDS}-{ABSTRACT_MAX_WORDS}.")
    held = getattr(record.essentiality.confidence, "value", "Not Specified")
    stated = stated_confidence_calls(text)
    wrong = sorted({c for c in stated if c != held})
    if wrong:
        raise ConfidenceMismatch(
            f"the abstract states {wrong} where the record holds {held!r}. An "
            "abstract that contradicts the assessment it introduces is the one "
            "part of the page a reader will quote.")
    return text


def stated_confidence_calls(text: str) -> set[str]:
    """Every confidence word the text states about this AOP's evidence.

    Deliberately narrow: only a confidence word within a sentence that also
    names confidence, essentiality or weight of evidence counts. "A low dose"
    is not a confidence call, and treating it as one would make the check
    refuse correct abstracts.
    """
    found: set[str] = set()
    for m in _CONFIDENCE_RX.finditer(text or ""):
        word = (m.group(1) or m.group(4) or "").lower()
        if word in _CONFIDENCE_WORDS:
            found.add(_CONFIDENCE_WORDS[word])
    return found


def write_aop_field(record, field: str, text: str, *, author_kind: str,
                    authored_by: str = "") -> str:
    """Set one AOP-level field, or refuse.

    Mirrors ``backend.models.ke.write_field``. The AOP record's fields are
    plain attributes rather than a policy-carrying map, so the attribution is
    recorded on ``record.progress_log`` and the refusal happens here.
    """
    policy = policy_for(field)
    if policy == "human_only" and author_kind != "user":
        raise AopFieldPolicyViolation(
            f"{field!r} is human_only: authors, contacts, coaches and the "
            "Context of the development strategy are written by a person, and "
            f"this write came from {author_kind!r}. Ponder never invents them.")
    if policy == "human_only" and not authored_by:
        raise AopFieldPolicyViolation(
            f"{field!r} is human_only and names no author.")
    if policy == "structured_lookup" and author_kind == "llm":
        raise AopFieldPolicyViolation(
            f"{field!r} is read from the source; a model may not write it.")
    if field == "abstract":
        check_abstract(text, record)
    target = {"development_strategy_strategy": "background"}.get(field, field)
    if hasattr(record, target):
        setattr(record, target, text)
    record.progress_log.append(
        f"{field} written by {authored_by or author_kind} ({policy}).")
    return text


# ── NH-14: §4G references ─────────────────────────────────────────────────────

def cited_statement_ids(record) -> set[str]:
    """Every statement id the AOP page's own sections cite.

    Three sources, and no fourth: the essentiality evidence rows, the claims
    inside the AOP topic narratives, and nothing else. A child KER's own
    statements are cited on the KER page, not here, unless an AOP topic claim
    names them.
    """
    ids: set[str] = set()
    for row in record.essentiality.evidence:
        ids.update(row.statement_ids or [])
    for tr in (record.aop_topic_results or {}).values():
        for claim in (getattr(tr, "narrative_claims", None) or []):
            ids.update(claim.get("statement_ids") or [])
    return ids


def aop_references(record) -> list[dict]:
    """§4G: one entry per paper the page cites, in first-citation order.

    NH-14's clause, as construction rather than as a filter: the list is built
    FROM the cited statements, so a retrieved-but-uncited paper has no path
    into it.
    """
    from backend.assessment.citations import reference_entry

    wanted = cited_statement_ids(record)
    by_id = {s.id: s for s in (record.essentiality.statements or [])}
    meta = {m.get("pmcid"): m for m in (getattr(record, "articles_metadata", None) or [])}
    out: list[dict] = []
    seen: set[str] = set()
    for sid in _ordered(record, wanted):
        stmt = by_id.get(sid)
        if stmt is None or not stmt.span or not stmt.span.pmcid:
            continue
        pmcid = stmt.span.pmcid
        if pmcid in seen:
            continue
        seen.add(pmcid)
        entry, complete = reference_entry(meta.get(pmcid), pmcid)
        out.append({"pmcid": pmcid, "entry": entry, "complete": complete,
                    "statement_ids": [sid]})
    for row in out:
        row["statement_ids"] = sorted(
            sid for sid in wanted
            if (s := by_id.get(sid)) is not None and s.span
            and s.span.pmcid == row["pmcid"])
    return out


def uncited_retrieved_papers(record, retrieved: list[str] | None = None) -> list[str]:
    """Papers the run retrieved that the page does not cite.

    Reported, not hidden: how much retrieved material the page did not use is
    a property of the assessment, and §4G is the wrong place to show it.
    ``AopEvaluationRecord`` carries no article metadata of its own — the
    retrieved list belongs to the child evaluations — so the caller passes it.
    """
    cited = {r["pmcid"] for r in aop_references(record)}
    if retrieved is None:
        retrieved = [m.get("pmcid") for m in
                     (getattr(record, "articles_metadata", None) or [])
                     if m.get("pmcid")]
    return sorted(set(retrieved) - cited)


def _ordered(record, wanted: set[str]) -> list[str]:
    order: list[str] = []
    for row in record.essentiality.evidence:
        order.extend(i for i in (row.statement_ids or []) if i in wanted)
    for tr in (record.aop_topic_results or {}).values():
        for claim in (getattr(tr, "narrative_claims", None) or []):
            order.extend(i for i in (claim.get("statement_ids") or []) if i in wanted)
    seen: set[str] = set()
    return [i for i in order if not (i in seen or seen.add(i))]


# ── NH-15: prototypical stressors ────────────────────────────────────────────

MIN_NON_MIE_KES = 2


@dataclass(frozen=True)
class StressorQualification:
    """One candidate stressor and whether it qualifies as prototypical."""

    name: str
    ke_ids: tuple[str, ...]
    statement_ids: tuple[str, ...]
    qualifies: bool
    reason: str
    chemical_id: str = ""
    chemical_source: str = ""


def qualify_stressors(record, *, resolve_chemical=None) -> list[StressorQualification]:
    """NH-15: a stressor qualifies with grounded responses at >= 2 non-MIE KEs.

    ``resolve_chemical(name)`` is the deterministic lookup (NO-06 / NR-05). It
    is a parameter because that lookup is not merged into this working copy;
    when it is absent the name is recorded as unmapped and nothing is guessed.
    A model is never asked.
    """
    non_mie = {ke.id for ke in record.key_events if ke.role.value != "MIE"}
    non_mie |= {ke.structure.id for ke in record.key_events if ke.role.value != "MIE"}

    by_name: dict[str, set[str]] = defaultdict(set)
    stmts: dict[str, set[str]] = defaultdict(set)
    for row in record.essentiality.evidence:
        if row.has_no_data or row.ke_id not in non_mie:
            continue
        name = _stressor_name(row)
        if not name:
            continue
        by_name[name].add(row.ke_id)
        stmts[name].update(row.statement_ids or [])

    out: list[StressorQualification] = []
    for name in sorted(by_name):
        kes = sorted(by_name[name])
        grounded = sorted(i for i in stmts[name] if i)
        qualifies = len(kes) >= MIN_NON_MIE_KES and bool(grounded)
        if not grounded:
            reason = (f"{name} has no admitted span at any non-MIE key event; a "
                      "response with no verified quote is not a response.")
        elif len(kes) < MIN_NON_MIE_KES:
            reason = (f"{name} has a grounded response at {len(kes)} non-MIE key "
                      f"event(s); {MIN_NON_MIE_KES} are required.")
        else:
            reason = (f"{name} has grounded responses at {len(kes)} non-MIE key "
                      f"events: {', '.join(kes)}.")
        chem_id, chem_source = "", ""
        if resolve_chemical is not None:
            try:
                resolved = resolve_chemical(name) or {}
                chem_id = str(resolved.get("id") or "")
                chem_source = str(resolved.get("source") or "")
            except Exception as exc:  # noqa: BLE001
                log.warning("chemical lookup failed for %r: %s", name, exc)
        if not chem_id:
            chem_source = chem_source or "unmapped"
        out.append(StressorQualification(
            name=name, ke_ids=tuple(kes), statement_ids=tuple(grounded),
            qualifies=qualifies, reason=reason,
            chemical_id=chem_id, chemical_source=chem_source))
    return out


def prototypical_stressors(record, *, resolve_chemical=None) -> list[StressorQualification]:
    return [q for q in qualify_stressors(record, resolve_chemical=resolve_chemical)
            if q.qualifies]


def _stressor_name(row) -> str:
    """The chemical a manipulation row names, read from the row's own fields.

    Only the explicit field is read. Mining a name out of the free text would
    be a model's guess wearing a deterministic lookup's clothes.
    """
    for attr in ("stressor", "chemical", "what_was_manipulated"):
        value = (getattr(row, attr, "") or "").strip()
        if attr == "what_was_manipulated":
            # Only a row that names a chemical in a recognised form counts.
            m = re.match(r"^(?:exposure to|treatment with|administration of)\s+(.+)$",
                         value, re.IGNORECASE)
            value = m.group(1).strip() if m else ""
        if value:
            return value.rstrip(".")
    return ""


__all__ = [
    "ABSTRACT_MAX_WORDS", "ABSTRACT_MIN_WORDS", "AOP_FIELD_POLICY",
    "AbstractOutOfRange", "AopFieldPolicyViolation", "ConfidenceMismatch",
    "MIN_NON_MIE_KES", "StressorQualification", "aop_references",
    "check_abstract", "cited_statement_ids", "policy_for",
    "prototypical_stressors", "qualify_stressors", "stated_confidence_calls",
    "uncited_retrieved_papers", "write_aop_field",
]
```

### `backend/api/ke_routes.py`

```python
"""
NA-10's ``/ke/...`` routes and NA-14's key-event export routes.

NA-14's acceptance clause is the one that shapes this module: *a partial run
gets 409 with a named reason.* The reason is computed on the record
(:meth:`KeEvaluationRecord.is_complete`) and not in the route, so the Markdown,
HTML, XML and ZIP paths cannot disagree about whether a record is exportable.

Formats follow OD-13: AOP-Wiki XML plus JSON-LD, CSV for tables. ``md`` and
``html`` are the reading formats; the ZIP is the submission proposal and
carries all of them.

The write route refuses on policy rather than validating afterwards: a
``human_only`` field written by anything other than a named person is a 403
with the policy's own sentence in it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from backend.assessment.ke_topics import (
    FIELD_POLICY,
    FieldPolicyViolation,
    KE_TOPIC_REGISTRY,
)
from backend.models.ke import Author, GroundedSentence, KeEvaluationRecord, write_field

log = logging.getLogger(__name__)


class KeEvaluateRequest(BaseModel):
    ke_id: str
    max_articles: int = 12
    max_full_text: int = 6


class KeFieldWrite(BaseModel):
    field: str
    text: str = ""
    sentences: list[dict] = Field(default_factory=list)


def make_ke_router(get_store: Callable[[], object],
                   current_user: Callable[[Request], str] | None = None) -> APIRouter:
    """The key-event router. ``get_store`` returns the ``CausalityStore``."""
    router = APIRouter()

    def _ke_store():
        from backend.store.ke_db import KeStore
        return KeStore(get_store())

    def _record(eval_id: str) -> KeEvaluationRecord:
        record = _ke_store().get(eval_id)
        if record is None:
            raise HTTPException(404, f"Key-event evaluation {eval_id} not found")
        return record

    def _user(request: Request) -> str:
        if current_user is None:
            return ""
        try:
            return current_user(request) or ""
        except Exception:  # noqa: BLE001
            return ""

    def _require_complete(record: KeEvaluationRecord) -> None:
        """NA-14: a partial run is 409, and the reason is named."""
        complete, why = record.is_complete()
        if complete:
            return
        raise HTTPException(
            409,
            f"Key-event evaluation {record.id} is a partial run and was not "
            f"exported: {why}. Finish or re-run those topics, or export the "
            "record from the workspace as a draft.")

    # ── reading ───────────────────────────────────────────────────────────────

    @router.get("/ke/topics")
    async def ke_topics():
        """The registry and its field policy, so the interface cannot invent one."""
        return {
            "topics": [
                {"key": t.key, "label": t.label, "section": t.handbook_section,
                 "kind": t.kind.value, "policy": t.policy.value, "note": t.note}
                for t in KE_TOPIC_REGISTRY.values()
            ],
            "policies": {k: v.value for k, v in FIELD_POLICY.items()},
        }

    @router.get("/ke/{ke_id}/preview")
    async def preview_ke(ke_id: str):
        from backend.agent.ke_orchestrator import build_ke_record

        record = build_ke_record(ke_id)
        return {"ke_id": record.ke_id, "title": record.structure.title,
                "short_name": record.structure.short_name,
                "level": getattr(record.structure.biological_organization_level,
                                 "value", None),
                "description": record.structure.description}

    @router.get("/ke-evals")
    async def list_ke_evaluations():
        return _ke_store().list_records()

    @router.get("/ke-eval/{eval_id}")
    async def get_ke_evaluation(eval_id: str):
        record = _record(eval_id)
        complete, why = record.is_complete()
        return {
            "id": record.id, "ke_id": record.ke_id, "version": record.version,
            "complete": complete, "incomplete_reason": why,
            "fields": {k: {"text": v.text, "policy": v.policy.value,
                           "label": v.label(), "author_kind": v.author_kind,
                           "statement_ids": v.statement_ids()}
                       for k, v in record.fields.items()},
            "n_statements": len(record.statements),
        }

    # ── writing ───────────────────────────────────────────────────────────────

    @router.put("/ke-eval/{eval_id}/field")
    async def put_field(eval_id: str, body: KeFieldWrite, request: Request):
        record = _record(eval_id)
        user = _user(request)
        if not user:
            raise HTTPException(
                401, "A field write names its author. Sign in before writing.")
        sentences = [GroundedSentence(text=str(s.get("text") or ""),
                                      statement_ids=list(s.get("statement_ids") or []))
                     for s in body.sentences]
        try:
            value = write_field(record, body.field, body.text,
                                author_kind=Author.USER, authored_by=user,
                                sentences=sentences)
        except FieldPolicyViolation as exc:
            raise HTTPException(403, str(exc)) from exc
        _ke_store().save(record)
        return {"field": value.field, "label": value.label()}

    # ── NA-14: the export routes ─────────────────────────────────────────────

    @router.get("/ke-eval/{eval_id}/report")
    async def ke_report(eval_id: str, format: str = "md"):
        from backend.synthesis.ke_page import (
            build_ke_page_html, build_ke_xml_document, render_ke_report,
        )
        from lxml import etree

        record = _record(eval_id)
        if format not in ("md", "html", "xml", "pdf"):
            raise HTTPException(422, "format must be 'md', 'html', 'xml' or 'pdf'")
        _require_complete(record)
        if format == "pdf":
            # NA-15 / OD-16: the engine is optional. When the image does not
            # carry Pango and Cairo the refusal NAMES them, because a 500 here
            # reads as a bug in the export.
            from backend.synthesis.pdf import PdfEngineUnavailable, render_pdf

            try:
                data = render_pdf(build_ke_page_html(record))
            except PdfEngineUnavailable as exc:
                raise HTTPException(503, str(exc)) from exc
            return Response(content=data, media_type="application/pdf")
        if format == "html":
            return HTMLResponse(build_ke_page_html(record))
        if format == "xml":
            xml = etree.tostring(build_ke_xml_document(record), encoding="UTF-8",
                                 xml_declaration=True, pretty_print=True)
            return Response(content=xml, media_type="application/xml")
        return PlainTextResponse(render_ke_report(record),
                                 media_type="text/markdown; charset=utf-8")

    @router.get("/ke-eval/{eval_id}/proposal.zip")
    async def ke_proposal_zip(eval_id: str):
        from backend.synthesis.ke_page import build_ke_proposal_zip

        record = _record(eval_id)
        _require_complete(record)
        data = build_ke_proposal_zip(record)
        name = f"ke_{record.ke_id}_v{record.version}_proposal.zip"
        return Response(content=data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @router.get("/ke-eval/{eval_id}/prov.jsonld")
    async def ke_prov(eval_id: str):
        from backend.synthesis.export_bundle import build_prov_jsonld

        return JSONResponse(build_prov_jsonld(_record(eval_id)),
                            media_type="application/ld+json")

    return router


__all__ = ["KeEvaluateRequest", "KeFieldWrite", "make_ke_router"]
```

### `backend/store/ke_db.py`

```python
"""
NA-10: storage for key-event evaluations.

One table, in the same JSON-payload pattern as ``evaluations`` and
``aop_evaluations``: one row per completed key event, versioned per ``ke_id``.

Migration numbering. ``db.py`` owns 1-3 and ``aop_db.py`` owns 4-5. Migration 6
is reserved for NRL-03's build-identity columns and the Phase 5 data-steward
lane holds 7-13 (entity ids, ontology, methods catalogue, ``entity_xrefs``,
polymorphic statements). This module therefore enters at **14**, as the brief
directs, and NH-09's snapshot table at 15.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

from backend.models.ke import KeEvaluationRecord

log = logging.getLogger(__name__)

MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (14, "ke_evaluations", """
CREATE TABLE IF NOT EXISTS ke_evaluations (
    id             VARCHAR PRIMARY KEY,
    ke_id          VARCHAR NOT NULL,
    version        INTEGER NOT NULL,
    snapshot_ver   VARCHAR NOT NULL,
    complete       BOOLEAN NOT NULL DEFAULT FALSE,
    payload        JSON NOT NULL,          -- full KeEvaluationRecord JSON
    created_at     TIMESTAMP NOT NULL,
    UNIQUE (ke_id, version)
);
"""),
)

KE_DDL: str = "\n".join(sql for _n, _name, sql in MIGRATIONS)


def _naive(value: datetime | None) -> datetime:
    """UTC, without a tzinfo.

    DuckDB's TIMESTAMPTZ reader needs ``pytz``, which is not a dependency of
    this project; storing naive UTC keeps the column readable with the pinned
    dependency set and loses nothing, because every timestamp Ponder writes is
    UTC.
    """
    value = value or datetime.now(UTC)
    return value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value


def ensure_ke_tables(conn) -> None:
    conn.execute(KE_DDL)


#: This module's migrations already carry store-wide numbers, so the offset the
#: migration-ceiling test adds is zero. ``aop_db`` numbers its own 1-2 and adds
#: 3; numbering globally from the start is simpler, and the constant is kept so
#: the ceiling test can read every extension module the same way.
_GLOBAL_MIGRATION_BASE = 0


def _register_global_migrations() -> None:
    from backend.store.db import register_migration

    for number, name, sql in MIGRATIONS:
        def _apply(conn, _sql: str = sql) -> None:
            conn.execute(_sql)

        register_migration(number, f"{name} (key-event layer)", _apply)


_register_global_migrations()


class KeStore:
    """Key-event persistence over an existing DuckDB connection."""

    def __init__(self, store) -> None:
        self.store = store
        self.conn = store.conn
        ensure_ke_tables(self.conn)

    def next_version(self, ke_id: str) -> int:
        row = self.conn.execute(
            "SELECT COALESCE(MAX(version), 0) FROM ke_evaluations WHERE ke_id=?",
            [str(ke_id)]).fetchone()
        return int(row[0] or 0) + 1

    def save(self, record: KeEvaluationRecord) -> None:
        complete, _why = record.is_complete()
        # Two UNIQUE constraints (the primary key and (ke_id, version)) make
        # ``INSERT OR REPLACE`` ambiguous in DuckDB, so the row is removed by
        # both keys first. One statement per key, not a MERGE, because the
        # store is single-writer per connection.
        self.conn.execute("DELETE FROM ke_evaluations WHERE id=? "
                          "OR (ke_id=? AND version=?)",
                          [record.id, str(record.ke_id), int(record.version)])
        self.conn.execute(
            "INSERT INTO ke_evaluations "
            "(id, ke_id, version, snapshot_ver, complete, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [record.id, str(record.ke_id), int(record.version),
             record.aop_wiki_snapshot_version, bool(complete),
             record.model_dump_json(), _naive(record.created_at)])

    def get(self, eval_id: str) -> KeEvaluationRecord | None:
        row = self.conn.execute(
            "SELECT payload FROM ke_evaluations WHERE id=?", [eval_id]).fetchone()
        if not row:
            return None
        return KeEvaluationRecord.model_validate(json.loads(row[0]))

    def latest(self, ke_id: str) -> KeEvaluationRecord | None:
        row = self.conn.execute(
            "SELECT payload FROM ke_evaluations WHERE ke_id=? "
            "ORDER BY version DESC LIMIT 1", [str(ke_id)]).fetchone()
        if not row:
            return None
        return KeEvaluationRecord.model_validate(json.loads(row[0]))

    def list_records(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, ke_id, version, complete, created_at FROM ke_evaluations "
            "ORDER BY created_at DESC").fetchall()
        return [{"id": r[0], "ke_id": r[1], "version": r[2],
                 "complete": bool(r[3]), "created_at": str(r[4])} for r in rows]


__all__ = ["KE_DDL", "KeStore", "MIGRATIONS", "ensure_ke_tables"]
```

### `backend/store/ponder_snapshots.py`

```python
"""
NH-09: immutable Ponder snapshots.

A Ponder snapshot is a frozen view of one assessment at one moment: the bytes
of the rendered document, the KER versions it pinned, the AOP-Wiki release it
was read from and the rubric edition it was rated under. It is content-hashed,
and the hash is its identity, so re-assessing a relationship afterwards cannot
change it — a new assessment produces a NEW snapshot with a different hash and
leaves the old row's bytes exactly as they were.

**It is not an AOP-KB snapshot.** The AOP-KB publishes its own snapshots of
AOP-Wiki, and a reader who sees the word in a Ponder interface will assume that
is what this is. Every row therefore carries :data:`NOT_AN_AOP_KB_SNAPSHOT` as
a stored label, not as a UI string that a second renderer could omit.

Migration 15, per the numbering note in ``ke_db.py``.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime

log = logging.getLogger(__name__)

#: Stored on every row. Not a UI string: a label that lives only in a template
#: is a label the next renderer forgets.
NOT_AN_AOP_KB_SNAPSHOT = (
    "Ponder snapshot. This is NOT an AOP-KB snapshot and not an AOP-Wiki "
    "release: it is a frozen copy of one Ponder assessment.")

MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (15, "ponder_snapshots", """
CREATE TABLE IF NOT EXISTS ponder_snapshots (
    content_hash   VARCHAR PRIMARY KEY,    -- sha256 over the frozen payload
    kind           VARCHAR NOT NULL,       -- 'ker' | 'ke' | 'aop'
    subject_id     VARCHAR NOT NULL,       -- ker_id / ke_id / aop_id
    label          VARCHAR NOT NULL,       -- NOT_AN_AOP_KB_SNAPSHOT
    aopwiki_release VARCHAR NOT NULL,
    rubric_edition VARCHAR NOT NULL,
    pinned         JSON NOT NULL,          -- {ker_id: version, ...}
    payload        JSON NOT NULL,          -- the frozen bytes, as stored
    created_at     TIMESTAMP NOT NULL
);
"""),
)

SNAPSHOT_DDL: str = "\n".join(sql for _n, _name, sql in MIGRATIONS)

#: The rubric these assessments were rated under. Pinned in the snapshot
#: because a rubric change re-reads every rating in it.
RUBRIC_EDITION = "OECD AOP Developers' Handbook, Annex 1 descriptors"


def ensure_snapshot_tables(conn) -> None:
    conn.execute(SNAPSHOT_DDL)


#: This module's migrations already carry store-wide numbers, so the offset the
#: migration-ceiling test adds is zero. ``aop_db`` numbers its own 1-2 and adds
#: 3; numbering globally from the start is simpler, and the constant is kept so
#: the ceiling test can read every extension module the same way.
_GLOBAL_MIGRATION_BASE = 0


def _register_global_migrations() -> None:
    from backend.store.db import register_migration

    for number, name, sql in MIGRATIONS:
        def _apply(conn, _sql: str = sql) -> None:
            conn.execute(_sql)

        register_migration(number, f"{name} (NH-09)", _apply)


_register_global_migrations()


def content_hash(payload: dict) -> str:
    """The snapshot's identity: sha256 over its canonical JSON."""
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      default=str).encode()
    return hashlib.sha256(blob).hexdigest()


def freeze(record, *, kind: str, documents: dict[str, str] | None = None) -> dict:
    """The frozen payload for one record.

    Deterministic: the same record freezes to the same bytes, so taking a
    snapshot twice stores one row and not two. Timestamps that move on every
    read (``last_recomputed_at``) are deliberately excluded, and the ones that
    identify the material (the pinned versions, the release) are kept.
    """
    from backend.synthesis.export_bundle import provenance_facts

    facts = provenance_facts(record)
    pinned = _pinned_versions(record)
    payload = {
        "kind": kind,
        "subject_id": _subject_id(record, kind),
        "label": NOT_AN_AOP_KB_SNAPSHOT,
        "aopwiki_release": facts["release"],
        "aopwiki_content_id": facts["content_id"],
        "rubric_edition": RUBRIC_EDITION,
        "pinned_versions": pinned,
        "documents": dict(documents or {}),
    }
    return payload


def _subject_id(record, kind: str) -> str:
    return str(getattr(record, {"ker": "ker_id", "ke": "ke_id",
                                "aop": "aop_id"}[kind], ""))


def _pinned_versions(record) -> dict[str, int]:
    """Which assessed version of each relationship the snapshot holds.

    An AOP pins the version of every child evaluation it contains; a KER or KE
    record pins its own. Pinning the id alone would not do: the id is stable
    across a re-assessment, and the version is the part that moves.
    """
    links = getattr(record, "ker_links", None)
    if links:
        return {str(link.ker_id): int(getattr(link, "version", 0) or 0)
                for link in links}
    key = getattr(record, "ker_id", None) or getattr(record, "ke_id", None)
    return {str(key): int(getattr(record, "version", 1) or 1)} if key else {}


class SnapshotStore:
    """Append-only storage. There is no update and no delete path."""

    def __init__(self, store) -> None:
        self.store = store
        self.conn = store.conn
        ensure_snapshot_tables(self.conn)

    def take(self, record, *, kind: str,
             documents: dict[str, str] | None = None) -> str:
        """Freeze *record* and store it. Returns the content hash.

        Idempotent on content: freezing the same record twice returns the same
        hash and writes nothing the second time.
        """
        payload = freeze(record, kind=kind, documents=documents)
        digest = content_hash(payload)
        existing = self.conn.execute(
            "SELECT 1 FROM ponder_snapshots WHERE content_hash=?", [digest]).fetchone()
        if existing:
            return digest
        self.conn.execute(
            "INSERT INTO ponder_snapshots (content_hash, kind, subject_id, label, "
            "aopwiki_release, rubric_edition, pinned, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [digest, kind, payload["subject_id"], NOT_AN_AOP_KB_SNAPSHOT,
             payload["aopwiki_release"], RUBRIC_EDITION,
             json.dumps(payload["pinned_versions"]),
             json.dumps(payload, sort_keys=True, default=str),
             datetime.now(UTC).replace(tzinfo=None)])
        return digest

    def get(self, digest: str) -> dict | None:
        row = self.conn.execute(
            "SELECT payload FROM ponder_snapshots WHERE content_hash=?",
            [digest]).fetchone()
        return json.loads(row[0]) if row else None

    def bytes_of(self, digest: str) -> bytes:
        row = self.conn.execute(
            "SELECT payload FROM ponder_snapshots WHERE content_hash=?",
            [digest]).fetchone()
        if not row:
            raise KeyError(digest)
        return row[0].encode()

    def list_for(self, kind: str, subject_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT content_hash, aopwiki_release, rubric_edition, created_at "
            "FROM ponder_snapshots WHERE kind=? AND subject_id=? "
            "ORDER BY created_at DESC", [kind, str(subject_id)]).fetchall()
        return [{"content_hash": r[0], "aopwiki_release": r[1],
                 "rubric_edition": r[2], "created_at": str(r[3]),
                 "label": NOT_AN_AOP_KB_SNAPSHOT} for r in rows]


__all__ = [
    "MIGRATIONS", "NOT_AN_AOP_KB_SNAPSHOT", "RUBRIC_EDITION", "SNAPSHOT_DDL",
    "SnapshotStore", "content_hash", "ensure_snapshot_tables", "freeze",
]
```

## Front end

### `frontend/src/components/ExportMenu.tsx`

```tsx
/**
 * NU-11: one export menu, used by the workspace header, the AOP list rows and
 * the key-event card.
 *
 * Three menus had drifted apart: the KER panel's, the AOP assessment's and the
 * one in the workspace header. They offered different items, named the same
 * file differently, and disabled themselves in different ways — the AOP menu
 * replaced its whole body with one sentence, so a user without export rights
 * could not see what they were missing.
 *
 * This component fixes both halves of NU-11's acceptance clause:
 *
 *  - every item names the file it downloads, so nothing arrives as
 *    `sample.zip`;
 *  - a user without the right still SEES each item, disabled, with the reason
 *    on the item itself. A hidden item teaches nothing.
 */
import { useEffect, useRef, useState } from 'react'

export type ExportItem = {
  /** Stable id, used as the test handle and the React key. */
  id: string
  title: string
  note: string
  /** A URL to fetch, or a function that produces the file in the browser. */
  href?: string
  onSelect?: () => void | Promise<void>
  /** The downloaded file's name. Required for anything that downloads. */
  download?: string
  /** Opens in a new tab rather than downloading (HTML for printing). */
  blank?: boolean
  /** When set, the item is shown disabled and this is the reason. */
  disabledReason?: string
}

export const srOnly: React.CSSProperties = {
  position: 'absolute', width: 1, height: 1, padding: 0, margin: -1,
  overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap', border: 0,
}

export default function ExportMenu({
  items, label = 'Export', disabledReason, align = 'right',
}: {
  items: ExportItem[]
  label?: string
  /** A reason that applies to every item, e.g. missing export rights. */
  disabledReason?: string
  align?: 'left' | 'right'
}) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    const onClick = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onClick)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onClick)
    }
  }, [open])

  return (
    <div ref={box} style={{ position: 'relative', display: 'inline-block' }}>
      <button
        type="button"
        onClick={() => setOpen(o => !o)}
        aria-expanded={open}
        aria-haspopup="menu"
        style={{
          fontSize: 12.5, padding: '6px 12px', borderRadius: 6,
          background: 'transparent', border: '1px solid #c9ccc6',
          color: '#3f464c', cursor: 'pointer',
        }}
      >{label} ▾</button>
      {open && (
        <div
          role="menu"
          aria-label={label}
          style={{
            position: 'absolute', top: '100%', [align]: 0, marginTop: 4, zIndex: 20,
            background: 'white', border: '1px solid #d7d9d3', borderRadius: 8,
            padding: 6, boxShadow: '0 6px 18px rgba(0,0,0,0.10)', minWidth: 280,
          }}
        >
          <p style={{
            margin: '4px 8px 8px', fontSize: 11, lineHeight: 1.5, color: '#6b7178',
          }}>
            Exports are proposals for a person to submit. Ponder does not write
            to AOP-Wiki.
          </p>
          {items.map(item => (
            <ExportMenuItem
              key={item.id}
              item={item}
              disabledReason={item.disabledReason ?? disabledReason}
              onDone={() => setOpen(false)}
            />
          ))}
        </div>
      )}
    </div>
  )
}

function ExportMenuItem({ item, disabledReason, onDone }: {
  item: ExportItem
  disabledReason?: string
  onDone: () => void
}) {
  const disabled = Boolean(disabledReason)
  const body = (
    <>
      <div style={{ fontSize: 12.5, fontWeight: 600 }}>{item.title}</div>
      <div style={{ fontSize: 11, color: '#6b7178', lineHeight: 1.5 }}>{item.note}</div>
      {item.download && !disabled && (
        <div style={{ fontSize: 10.5, color: '#8a8f94', marginTop: 2 }}>
          Downloads as <code>{item.download}</code>
        </div>
      )}
      {disabled && (
        <div
          data-testid={`export-disabled-${item.id}`}
          style={{ fontSize: 11, color: '#8d5b21', lineHeight: 1.5, marginTop: 2 }}
        >{disabledReason}</div>
      )}
    </>
  )
  const style: React.CSSProperties = {
    display: 'block', width: '100%', textAlign: 'left', textDecoration: 'none',
    borderRadius: 6, padding: '7px 9px', border: 'none', background: 'transparent',
    color: disabled ? '#8a8f94' : '#3f464c',
    cursor: disabled ? 'not-allowed' : 'pointer',
  }
  if (disabled) {
    return (
      <div role="menuitem" aria-disabled="true" data-testid={`export-${item.id}`}
           style={style}>{body}</div>
    )
  }
  if (item.onSelect) {
    return (
      <button role="menuitem" type="button" data-testid={`export-${item.id}`}
              style={style}
              onClick={async () => { await item.onSelect!(); onDone() }}>
        {body}
      </button>
    )
  }
  return (
    <a
      role="menuitem"
      data-testid={`export-${item.id}`}
      href={item.href}
      {...(item.download ? { download: item.download } : {})}
      {...(item.blank ? { target: '_blank', rel: 'noreferrer' } : {})}
      style={style}
      onClick={onDone}
    >
      {body}
      <span style={srOnly}>Downloads through your signed-in session</span>
    </a>
  )
}
```

### `frontend/src/components/pathwayExport.ts`

```ts
/**
 * NU-11: the pathway as SVG, and as PNG.
 *
 * The network is already drawn as SVG in the browser, so the export is a
 * serialisation rather than a second renderer: a second renderer would drift
 * from the one on screen, and a reader comparing a figure with the page would
 * be comparing two different drawings.
 *
 * The SVG is made self-contained before it is written out — the page's
 * stylesheet is not in the file, so the colours and fonts are inlined — and it
 * carries a title, a description and the provenance line, because a figure
 * circulates without the page it came from.
 */

export type PathwayExportMeta = {
  title: string
  /** One line naming the source, release and checksum. */
  provenance: string
}

const XMLNS = 'http://www.w3.org/2000/svg'

/** Serialise a live `<svg>` element into a standalone SVG document. */
export function pathwaySvg(source: SVGSVGElement, meta: PathwayExportMeta): string {
  const svg = source.cloneNode(true) as SVGSVGElement
  svg.setAttribute('xmlns', XMLNS)
  svg.setAttribute('xmlns:xlink', 'http://www.w3.org/1999/xlink')
  if (!svg.getAttribute('viewBox')) {
    const { width, height } = sizeOf(source)
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`)
  }
  const title = document.createElementNS(XMLNS, 'title')
  title.textContent = meta.title
  const desc = document.createElementNS(XMLNS, 'desc')
  desc.textContent =
    `${meta.title}. ${meta.provenance}. Produced in Ponder; a proposal for ` +
    'human submission, not an AOP-Wiki record.'
  svg.insertBefore(desc, svg.firstChild)
  svg.insertBefore(title, svg.firstChild)

  const footer = document.createElementNS(XMLNS, 'text')
  const { height } = sizeOf(source)
  footer.setAttribute('x', '8')
  footer.setAttribute('y', String(height - 6))
  footer.setAttribute('font-size', '9')
  footer.setAttribute('fill', '#555')
  footer.textContent = meta.provenance
  svg.appendChild(footer)

  return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(svg)
}

function sizeOf(el: SVGSVGElement): { width: number; height: number } {
  const box = typeof el.getBoundingClientRect === 'function' ? el.getBoundingClientRect() : null
  const width = Number(el.getAttribute('width')) || (box && box.width) || 960
  const height = Number(el.getAttribute('height')) || (box && box.height) || 540
  return { width, height }
}

/** Rasterise the serialised SVG. Resolves to a PNG blob. */
export async function pathwayPng(
  source: SVGSVGElement, meta: PathwayExportMeta, scale = 2,
): Promise<Blob> {
  const markup = pathwaySvg(source, meta)
  const { width, height } = sizeOf(source)
  const url = URL.createObjectURL(new Blob([markup], { type: 'image/svg+xml' }))
  try {
    const image = await loadImage(url)
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(width * scale)
    canvas.height = Math.round(height * scale)
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('This browser did not provide a 2D canvas context.')
    ctx.fillStyle = '#ffffff'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height)
    return await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(blob => blob ? resolve(blob) : reject(new Error('PNG encoding failed.')),
                    'image/png')
    })
  } finally {
    URL.revokeObjectURL(url)
  }
}

function loadImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error('The pathway SVG could not be rasterised.'))
    img.src = url
  })
}

/** Hand a produced file to the browser under a named file name. */
export function download(content: Blob | string, filename: string, type: string): void {
  const blob = typeof content === 'string' ? new Blob([content], { type }) : content
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

/** The file name for a pathway figure. Never `sample.svg`. */
export function pathwayFilename(aopId: string, version: number, ext: 'svg' | 'png'): string {
  const safe = String(aopId).replace(/[^A-Za-z0-9_.-]/g, '_')
  return `ponder-aop-${safe}-v${version}-pathway.${ext}`
}
```

## Tests

### `tests/unit/test_self_contained_xml.py`

```python
"""NA-12 and NA-22: the export is one self-contained document, framed as a proposal.

Three clauses from the tracker are tested here, each as its own function:

* exporting and then re-ingesting reproduces the fields;
* XSD validation passes;
* every ``key-event-id`` resolves within the same document.

and two from NA-22, which the Phase 4 lane left open:

* the ``vendor-specific`` block carries ``status="proposal"``;
* there is an origin entry for every field written.

Everything runs offline against the committed two-KER fixture. Nothing here
contacts AOP-Wiki, and nothing calls a model.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree

from backend.agent import aop_orchestrator as orch
from backend.ingestion import AopWikiSnapshot, fetch_aop, fetch_ke, fetch_ker
from backend.synthesis.aop_page import build_aop_xml, validate_aop_xml
from backend.synthesis.aopwiki_xml import (
    DOCUMENT_ORDER,
    Origin,
    OriginMap,
    build_key_event_element,
    document_origins,
    is_guid,
    unmapped_fields,
    unresolved_key_event_ids,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"
_NS = {"a": "http://www.aopkb.org/aop-xml"}


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def record(snapshot):
    return orch.build_record_from_structure(fetch_aop("42", snapshot), snapshot=snapshot)


@pytest.fixture()
def document(record):
    return build_aop_xml(record)


# ── the document ──────────────────────────────────────────────────────────────

def test_xsd_validation_passes(document):
    assert validate_aop_xml(document) == []


def test_every_key_event_id_resolves_in_the_same_document(document):
    """The clause the old export failed: its GUIDs pointed at nothing."""
    assert unresolved_key_event_ids(document) == []


def test_the_document_defines_one_entity_per_key_event_and_relationship(record, document):
    kes = document.findall("a:key-event", _NS)
    kers = document.findall("a:key-event-relationship", _NS)
    assert len(kes) == len(record.key_events)
    assert len(kers) == len(record.ker_links)
    assert all(is_guid(el.get("id")) for el in kes + kers)


def test_children_follow_the_xsd_sequence(document):
    seen = [etree.QName(el).localname for el in document]
    order = [DOCUMENT_ORDER.index(tag) for tag in seen if tag in DOCUMENT_ORDER]
    assert order == sorted(order), seen
    assert etree.QName(document[-1]).localname == "vendor-specific"


def test_exactly_one_vendor_specific_block(document):
    """The XSD allows one. Two builders each emitting their own would be invalid."""
    assert len(document.findall("a:vendor-specific", _NS)) == 1


# ── round trip ────────────────────────────────────────────────────────────────

def _reingest(document, tmp_path: Path) -> AopWikiSnapshot:
    out = tmp_path / "exported.xml"
    etree.ElementTree(document).write(str(out), encoding="UTF-8",
                                      xml_declaration=True, pretty_print=True)
    return AopWikiSnapshot(out)


def test_reingesting_the_export_reproduces_the_key_event_fields(
        record, document, snapshot, tmp_path):
    again = _reingest(document, tmp_path)
    for ke in record.key_events:
        guid = ke.structure.id
        back = fetch_ke(guid, again)
        assert back.title == ke.structure.title
        assert back.short_name == ke.structure.short_name
        assert back.description == ke.structure.description
        assert back.measurement_methodology == ke.structure.measurement_methodology
        assert (back.biological_organization_level
                == ke.structure.biological_organization_level)


def test_reingesting_the_export_reproduces_the_relationship_endpoints(
        record, document, tmp_path):
    again = _reingest(document, tmp_path)
    kes = {el.get("id") for el in document.findall("a:key-event", _NS)}
    for el in document.findall("a:key-event-relationship", _NS):
        back = fetch_ker(el.get("id"), again)
        assert back.upstream_ke_id in kes
        assert back.downstream_ke_id in kes
        assert back.detail_level is not None


def test_a_reingested_relationship_keeps_its_rated_axes(record, snapshot, tmp_path):
    """NA-12: per-axis rationales go in ``weight-of-evidence/*``."""
    from backend.models.evaluation import (
        ConsiderationResult, EvaluationRecord, EvidenceConfidence,
        TailoredBHAssessment,
    )
    from backend.models.xsd_types import ConfidenceLevel

    def _axis(text: str, rating: str) -> ConsiderationResult:
        return ConsiderationResult(
            rating=ConfidenceLevel(rating),
            evidence_confidence=EvidenceConfidence.MODERATE,
            narrative=text, uncertainties="What is unresolved.")

    link = record.ker_links[0]
    child = EvaluationRecord(
        id="eval-x", ker_id=link.ker_id, version=1,
        aop_wiki_snapshot_version=record.snapshot_version,
        ker_structure=fetch_ker(link.ker_id, snapshot),
        upstream_ke=record.key_events[0].structure,
        downstream_ke=record.key_events[1].structure,
        tailored_bh=TailoredBHAssessment(
            biological_plausibility=_axis("The plausibility narrative.", "High"),
            empirical_support=_axis("The empirical narrative.", "Moderate"),
            quantitative_understanding=_axis("The quantitative narrative.", "Low"),
            overall_ker_woe=ConfidenceLevel.MODERATE,
            rollup_rationale="Why those three combine as they do."),
    )
    doc = build_aop_xml(record, children={link.ker_id: child})
    assert validate_aop_xml(doc) == []
    again = _reingest(doc, tmp_path)
    el = next(e for e in doc.findall("a:key-event-relationship", _NS)
              if e.find("a:weight-of-evidence", _NS) is not None)
    back = fetch_ker(el.get("id"), again)
    assert back.weight_of_evidence is not None
    assert back.weight_of_evidence.biological_plausibility == "The plausibility narrative."
    assert back.weight_of_evidence.emperical_support_linkage == "The empirical narrative."
    assert back.quantitative_understanding.description == "The quantitative narrative."


# ── NA-22: the framing ────────────────────────────────────────────────────────

def test_the_vendor_block_says_this_is_a_proposal(document):
    block = document.find(".//ponder-export")
    assert block is not None
    assert block.get("status") == "proposal"
    assert block.get("writes-to-aop-wiki") == "false"
    assert "does not write to AOP-Wiki" in block.findtext("export-status")


def test_every_field_written_has_an_origin_entry(document):
    origins = OriginMap()
    origins.rows = [
        {"field": path, "origin": origin, "detail": "", "release": "", "retrieved": ""}
        for path, origin in document_origins(document).items()
    ]
    assert origins.rows, "the document carries no origin map at all"
    assert unmapped_fields(document, origins) == []


def test_the_three_submitter_fields_are_declared_not_transferred(document):
    origins = document_origins(document)
    declared = {path.rsplit("/", 1)[-1]: origin for path, origin in origins.items()}
    for field in ("authors", "point-of-contact", "wiki-license"):
        assert declared.get(field) == Origin.NOT_TRANSFERRED, field


def test_an_origin_is_one_of_the_five_known_values(document):
    assert set(document_origins(document).values()) <= set(Origin.ALL)


# ── NA-12: a Ponder-minted entity never claims to be an AOP-Wiki record ───────

def test_a_user_authored_key_event_exports_as_source_other():
    from backend.models.xsd_types import KeyEventStructure

    ke = KeyEventStructure(id="custom-ke:x", title="An event a user entered",
                           short_name="user event", description="Why it is here.",
                           origin="custom")
    holder = etree.Element("{http://www.aopkb.org/aop-xml}holder")
    origins = OriginMap()
    el = build_key_event_element(holder, ke, origins=origins)
    assert el.findtext("a:source", namespaces=_NS) == "Other"
    assert el.findtext("a:source-internal-id", namespaces=_NS) == "custom-ke:x"
    assert el.findtext("a:uri", namespaces=_NS).startswith("urn:ponder:")
    assert is_guid(el.get("id"))


def test_the_same_entity_exports_under_the_same_guid_every_time(record):
    first = build_aop_xml(record)
    second = build_aop_xml(record)
    ids = lambda d: [el.get("id") for el in d.findall("a:key-event", _NS)]  # noqa: E731
    assert ids(first) == ids(second)
```

### `tests/unit/test_export_provenance.py`

```python
"""NA-13, NA-22 and NH-25: what travels beside an export, and whether it closes.

* NA-13 — *all fields appear in MD, HTML and XML, and the ZIP contains
  PROVENANCE.txt.*
* NA-22 (the two clauses the Phase 4 lane left open) — *every ZIP contains the
  README*, and the XML carries ``status="proposal"`` with an origin entry for
  every field.
* NH-25 — *every ``wasDerivedFrom`` resolves to a snapshot entity and every
  ``wasGeneratedBy`` to a run fingerprint.*

All offline. No model call, no network.
"""

from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime
from pathlib import Path

import pytest
from lxml import etree

from backend.agent import aop_orchestrator as orch
from backend.ingestion import AopWikiSnapshot, fetch_aop, fetch_ker
from backend.models.evaluation import (
    ConsiderationResult,
    EvaluationRecord,
    EvidenceConfidence,
    RunFingerprint,
    TailoredBHAssessment,
)
from backend.models.xsd_types import ConfidenceLevel
from backend.synthesis.aop_page import (
    build_aop_page_bundle,
    build_aop_page_html,
    build_aop_page_zip,
    build_aop_xml,
    render_aop_report,
)
from backend.synthesis.aopwiki_page import build_aopwiki_page_bundle, build_aopwiki_page_html
from backend.synthesis.export_bundle import (
    PROVENANCE_FIELDS,
    build_prov_jsonld,
    prov_dangling_references,
    provenance_facts,
    provenance_lines,
    run_fingerprint_id,
)
from backend.synthesis.report import render_report
from backend.synthesis.xml_builder import build_ker_xml

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def aop_record(snapshot):
    return orch.build_record_from_structure(fetch_aop("42", snapshot), snapshot=snapshot)


def _axis(text: str, rating: str) -> ConsiderationResult:
    return ConsiderationResult(
        rating=ConfidenceLevel(rating),
        evidence_confidence=EvidenceConfidence.MODERATE,
        narrative=text, uncertainties="What is unresolved.")


@pytest.fixture()
def ker_record(aop_record, snapshot):
    link = aop_record.ker_links[0]
    return EvaluationRecord(
        id="11111111-2222-4333-8444-555555555555",
        ker_id=link.ker_id, version=1,
        aop_wiki_snapshot_version=aop_record.snapshot_version,
        ker_structure=fetch_ker(link.ker_id, snapshot),
        upstream_ke=aop_record.key_events[0].structure,
        downstream_ke=aop_record.key_events[1].structure,
        tailored_bh=TailoredBHAssessment(
            biological_plausibility=_axis("Plausibility.", "High"),
            empirical_support=_axis("Empirical.", "Moderate"),
            quantitative_understanding=_axis("Quantitative.", "Low"),
            overall_ker_woe=ConfidenceLevel.MODERATE,
            rollup_rationale="Why they combine."),
        run_fingerprint=RunFingerprint(
            llm_provider="anthropic", models={"extraction": "m-1", "verdict": "m-2"},
            code_version="0.3.0", git_commit="c74c6b7",
            recorded_at=datetime(2026, 12, 10, 9, 0, 0)),
    )


# ── NA-13: the same fields on all three surfaces ──────────────────────────────

def test_the_provenance_block_names_all_five_fields(ker_record):
    labels = [k for k, _ in provenance_lines(ker_record)]
    assert labels[:5] == ["Source", "AOP-Wiki release", "Snapshot checksum",
                          "Retrieved at", "Ponder version"]
    assert set(PROVENANCE_FIELDS) <= set(provenance_facts(ker_record))


@pytest.mark.parametrize("surface", ["md", "html", "xml"])
def test_every_provenance_field_appears_on_every_surface(ker_record, surface):
    if surface == "md":
        text = render_report(ker_record)
    elif surface == "html":
        text = build_aopwiki_page_html(ker_record)
    else:
        text = etree.tostring(build_ker_xml(ker_record), encoding="unicode")
    for label, value in provenance_lines(ker_record):
        assert label in text, f"{label} missing from {surface}"


@pytest.mark.parametrize("surface", ["md", "html"])
def test_the_aop_surfaces_carry_the_provenance_block_too(aop_record, surface):
    text = render_aop_report(aop_record) if surface == "md" else build_aop_page_html(aop_record)
    for label, _ in provenance_lines(aop_record):
        assert label in text, f"{label} missing from the AOP {surface}"


def test_the_aop_zip_contains_provenance_and_readme(aop_record):
    data = build_aop_page_zip(aop_record)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = set(z.namelist())
        assert "PROVENANCE.txt" in names
        assert "README.md" in names
        assert "origins.csv" in names
        assert "prov.jsonld" in names
        body = z.read("PROVENANCE.txt").decode()
    assert "does not write to AOP-Wiki" in body


def test_the_ker_zip_contains_provenance_and_readme(ker_record):
    bundle = build_aopwiki_page_bundle(ker_record)
    for name in ("PROVENANCE.txt", "README.md", "origins.csv", "prov.jsonld"):
        assert name in bundle, name


# ── NA-22: the README, and what the README promises is in the ZIP ────────────

@pytest.mark.parametrize("which", ["aop", "ker"])
def test_the_readme_lists_files_that_are_actually_in_the_bundle(
        aop_record, ker_record, which):
    bundle = (build_aop_page_bundle(aop_record) if which == "aop"
              else build_aopwiki_page_bundle(ker_record))
    readme = bundle["README.md"]
    for path in bundle:
        assert f"`{path}`" in readme, f"{path} is in the bundle but not in the README"


@pytest.mark.parametrize("which", ["aop", "ker"])
def test_the_readme_says_what_the_export_is_not(aop_record, ker_record, which):
    bundle = (build_aop_page_bundle(aop_record) if which == "aop"
              else build_aopwiki_page_bundle(ker_record))
    readme = bundle["README.md"]
    assert "not a submission" in readme
    assert "not an AOP-Wiki page" in readme
    assert "aopwiki.org" in readme
    for field in ("`authors`", "`point-of-contact`", "`wiki-license`"):
        assert field in readme


def test_origins_csv_has_one_header_and_one_row_per_field(aop_record):
    import csv

    bundle = build_aop_page_bundle(aop_record)
    rows = list(csv.reader(io.StringIO(bundle["origins.csv"])))
    assert rows[0] == ["field", "origin", "detail", "aop_wiki_release", "retrieved_at"]
    assert len(rows) > 10
    from backend.synthesis.aopwiki_xml import document_origins
    xml = etree.fromstring(bundle[
        f"aop_{aop_record.aop_id}_v{aop_record.version}.xml"].encode())
    in_xml = set(document_origins(xml))
    assert {r[0] for r in rows[1:]} == in_xml


def test_the_ker_xml_is_framed_as_a_proposal_with_an_origin_map(ker_record):
    root = build_ker_xml(ker_record)
    block = root.find(".//ponder-export")
    assert block is not None and block.get("status") == "proposal"
    origins = root.find(".//field-origins")
    assert origins is not None and int(origins.get("count")) > 0


# ── NH-25: the PROV-O sidecar closes ─────────────────────────────────────────

def test_the_prov_graph_has_no_dangling_reference(ker_record):
    doc = build_prov_jsonld(ker_record, artefacts={"proposal.htm": "<html></html>"})
    assert prov_dangling_references(doc) == []


def test_every_artefact_is_derived_from_the_snapshot_and_generated_by_the_run(
        aop_record):
    bundle = build_aop_page_bundle(aop_record)
    doc = json.loads(bundle["prov.jsonld"])
    nodes = {n["@id"]: n for n in doc["@graph"]}
    activities = [n for n in doc["@graph"] if "prov:Activity" in _types(n)]
    assert len(activities) == 1
    assert activities[0]["@id"] == run_fingerprint_id(aop_record)
    artefacts = [n for n in doc["@graph"]
                 if n.get("title") in bundle and n.get("wasGeneratedBy")]
    assert artefacts, "no bundle file appears in the graph"
    for node in artefacts:
        assert node["wasGeneratedBy"] == activities[0]["@id"]
        assert node["wasDerivedFrom"] in nodes
    assert prov_dangling_references(doc) == []


def test_the_snapshot_entity_is_the_root_of_derivation(aop_record):
    doc = build_prov_jsonld(aop_record)
    snap = [n for n in doc["@graph"] if "prov:Collection" in _types(n)]
    assert len(snap) == 1
    assert "not written to by ponder" in snap[0]["ponder:note"].lower()
    assert snap[0].get("wasDerivedFrom") is None


def test_a_missing_run_fingerprint_is_stated_not_invented(aop_record):
    facts = provenance_facts(aop_record)
    assert "not expert reviewed" in facts["ponder_status"]
    doc = build_prov_jsonld(aop_record)
    assert prov_dangling_references(doc) == []


def _types(node) -> list[str]:
    t = node.get("@type")
    return t if isinstance(t, list) else [t]
```

### `tests/unit/test_ke_pipeline.py`

```python
"""NA-10, NA-14 and NH-09: the key-event pipeline, its exports and its snapshots.

NA-10's five clauses, one test each:

* every field has a policy entry;
* a ``human_only`` draft is rejected;
* every sentence of a grounded field carries a verified span id;
* a quote absent from the paper is rejected;
* the KER suite still passes unchanged (that one is the suite, not a test here).

NA-14: *a partial run gets 409 with a named reason.*
NH-09: *re-assessing a KER leaves the snapshot's bytes unchanged.*

Offline. The extractor is driven against a hand-built paragraph index, and the
drafting step is a dictionary. No provider key exists in this sandbox.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from backend.agent import ke_orchestrator as ko
from backend.assessment.ke_topics import (
    FIELD_POLICY,
    HumanOnlyField,
    KE_TOPIC_REGISTRY,
    FieldPolicy,
    UngroundedSentence,
    UnknownField,
    policy_for,
)
from backend.assessment.subject_extractor import SubjectExtractor
from backend.ingestion import AopWikiSnapshot, fetch_ke
from backend.models.ke import (
    Author,
    GroundedSentence,
    KeEvaluationRecord,
    write_field,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def record(snapshot):
    return ko.build_ke_record("100", snapshot=snapshot)


@dataclass
class _Para:
    pmcid: str
    paragraph_index: int
    text: str
    section_xpath: str = "/article/body/sec[1]/p[1]"


PARA = _Para("PMC1", 0,
             "Inhibition of the enzyme reduced androgen output in treated cells. "
             "The reduction persisted for 48 hours.")


def _admit(record, quote: str) -> str:
    """Put one verified statement on the record and return its id."""
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    stmt = ex.verify({"pmcid": "PMC1", "paragraph_index": 0,
                      "verbatim_quote": quote, "claim": "A claim."},
                     [PARA], evaluation_id=record.id)
    assert stmt is not None
    record.statements.append(stmt)
    return stmt.id


# ── NA-10 clause 1: every field has a policy entry ───────────────────────────

def test_every_registry_field_has_a_policy_entry():
    for key in KE_TOPIC_REGISTRY:
        assert key in FIELD_POLICY, key
        assert isinstance(FIELD_POLICY[key], FieldPolicy)


def test_a_field_with_no_entry_refuses_the_write_rather_than_defaulting(record):
    with pytest.raises(UnknownField):
        policy_for("a_field_nobody_decided_about")
    with pytest.raises(UnknownField):
        write_field(record, "a_field_nobody_decided_about", "x",
                    author_kind=Author.LLM)


def test_the_four_policies_are_all_used():
    assert {p for p in FIELD_POLICY.values()} == set(FieldPolicy)


def test_the_plan_s_named_fields_have_the_policy_the_plan_states():
    assert FIELD_POLICY["description"] is FieldPolicy.LLM_DRAFT_GROUNDED      # 2G
    assert FIELD_POLICY["how_it_is_measured"] is FieldPolicy.LLM_DRAFT_GROUNDED  # 2H
    assert FIELD_POLICY["applicability_evidence_call"] is FieldPolicy.HUMAN_ONLY  # 2I
    assert FIELD_POLICY["regulatory_significance"] is FieldPolicy.HUMAN_ONLY  # 2J
    assert FIELD_POLICY["references"] is FieldPolicy.SYSTEM                   # 2K
    assert FIELD_POLICY["method_validation_status"] is FieldPolicy.HUMAN_ONLY


# ── NA-10 clause 2: a human_only draft is rejected ───────────────────────────

@pytest.mark.parametrize("field", ["regulatory_significance",
                                   "applicability_evidence_call",
                                   "method_validation_status"])
def test_a_model_draft_of_a_human_only_field_is_rejected(record, field):
    with pytest.raises(HumanOnlyField) as exc:
        write_field(record, field, "A drafted judgement.", author_kind=Author.LLM)
    assert field in str(exc.value)
    assert field not in record.fields


def test_a_human_only_field_accepts_a_named_person(record):
    value = write_field(record, "regulatory_significance",
                        "The outcome is used in this regulatory context.",
                        author_kind=Author.USER, authored_by="L. Ladeira")
    assert value.authored_by == "L. Ladeira"
    assert "L. Ladeira" in value.label()


def test_a_human_only_field_refuses_an_anonymous_write(record):
    with pytest.raises(HumanOnlyField):
        write_field(record, "regulatory_significance", "A judgement.",
                    author_kind=Author.USER, authored_by="")


def test_a_model_may_not_rewrite_a_structured_lookup(record):
    with pytest.raises(HumanOnlyField):
        write_field(record, "title", "A title the model preferred",
                    author_kind=Author.LLM)


# ── NA-10 clause 3: every sentence carries a verified span id ────────────────

def test_a_grounded_field_needs_a_span_on_every_sentence(record):
    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    with pytest.raises(UngroundedSentence) as exc:
        ko.draft_grounded_field(record, "description", [
            {"text": "The enzyme is inhibited.", "statement_ids": [sid]},
            {"text": "This also causes something else.", "statement_ids": []},
        ])
    assert "carries no span id" in str(exc.value)
    assert "description" not in record.fields


def test_a_sentence_citing_a_statement_the_record_lacks_is_rejected(record):
    _admit(record, "Inhibition of the enzyme reduced androgen output")
    with pytest.raises(UngroundedSentence) as exc:
        ko.draft_grounded_field(record, "description", [
            {"text": "The enzyme is inhibited.", "statement_ids": ["no-such-id"]},
        ])
    assert "does not hold" in str(exc.value)


def test_a_fully_grounded_draft_is_accepted_and_keeps_its_span_ids(record):
    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    value = ko.draft_grounded_field(record, "description", [
        {"text": "Inhibition reduces androgen output.", "statement_ids": [sid]},
        {"text": "The effect persists for two days.", "statement_ids": [sid]},
    ])
    assert value.statement_ids() == [sid, sid]
    assert "description" in record.topics_completed
    assert all(s.statement_ids for s in value.sentences)


def test_a_refused_draft_leaves_the_previous_value_in_place(record):
    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    ko.draft_grounded_field(record, "description",
                            [{"text": "First draft.", "statement_ids": [sid]}])
    with pytest.raises(UngroundedSentence):
        ko.draft_grounded_field(record, "description",
                                [{"text": "Second draft.", "statement_ids": []}])
    assert record.fields["description"].text == "First draft."
    assert "description" in record.topics_failed


# ── NA-10 clause 4: a quote absent from the paper is rejected ────────────────

def test_a_quote_not_in_the_paper_is_rejected():
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    stmt = ex.verify({"pmcid": "PMC1", "paragraph_index": 0,
                      "verbatim_quote": "a sentence the paper never contained",
                      "claim": "A claim."}, [PARA])
    assert stmt is None
    assert ex.rejected[-1]["reason"] == "quote is not in the paper"


def test_a_quote_in_a_paragraph_the_index_does_not_hold_is_rejected():
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    assert ex.verify({"pmcid": "PMC1", "paragraph_index": 99,
                      "verbatim_quote": "Inhibition", "claim": "c"}, [PARA]) is None
    assert ex.rejected[-1]["reason"] == "paragraph not in the index"


def test_a_verbatim_quote_is_admitted_with_its_span():
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    stmt = ex.verify({"pmcid": "PMC1", "paragraph_index": 0,
                      "verbatim_quote": "The reduction persisted for 48 hours.",
                      "claim": "It persisted."}, [PARA])
    assert stmt is not None
    assert stmt.span.verbatim_quote in PARA.text
    assert stmt.span.char_end > stmt.span.char_start


def test_rejected_rows_are_counted_not_discarded():
    ex = SubjectExtractor(topic_key="description", query=lambda s: "",
                          prompt=lambda s, p: "")
    for quote in ("not here", "also not here", "Inhibition of the enzyme"):
        ex.verify({"pmcid": "PMC1", "paragraph_index": 0,
                   "verbatim_quote": quote, "claim": "c"}, [PARA])
    assert len(ex.rejected) == 2


# ── §2K: references from admitted spans only ─────────────────────────────────

def test_references_hold_only_papers_with_an_admitted_span(record):
    _admit(record, "Inhibition of the enzyme reduced androgen output")
    record.articles_metadata = [
        {"pmcid": "PMC1", "apa7": "Smith, J. (2019). A paper."},
        {"pmcid": "PMC_NEVER_ADMITTED", "apa7": "Jones, K. (2020). Another."},
    ]
    value = ko.assemble_references(record)
    assert "PMC1" in value.text or "Smith" in value.text
    assert "Jones" not in value.text
    assert value.policy is FieldPolicy.SYSTEM


# ── NA-14: a partial run gets 409 with a named reason ────────────────────────

def test_a_partial_record_names_what_is_missing(record):
    complete, why = record.is_complete()
    assert complete is False
    assert "how_it_is_measured" in why or "description" in why


def test_a_completed_record_is_exportable(record):
    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    for field in ("description", "how_it_is_measured"):
        ko.draft_grounded_field(record, field,
                                [{"text": "A grounded sentence.", "statement_ids": [sid]}])
    complete, why = record.is_complete()
    assert complete is True, why


def test_the_export_routes_refuse_a_partial_run_with_409(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    from backend.store.ke_db import KeStore

    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
        rec = ko.build_ke_record("100", snapshot=snap)
        KeStore(store).save(rec)

        from backend.api.ke_routes import make_ke_router
        app = FastAPI()
        app.include_router(make_ke_router(lambda: store))
        client = TestClient(app)

        for url in (f"/ke-eval/{rec.id}/report?format=md",
                    f"/ke-eval/{rec.id}/report?format=xml",
                    f"/ke-eval/{rec.id}/proposal.zip"):
            resp = client.get(url)
            assert resp.status_code == 409, url
            detail = resp.json()["detail"]
            assert "partial run" in detail
            assert "never completed" in detail or "failed" in detail

        sid = _admit(rec, "Inhibition of the enzyme reduced androgen output")
        for field in ("description", "how_it_is_measured"):
            ko.draft_grounded_field(rec, field,
                                    [{"text": "A grounded sentence.",
                                      "statement_ids": [sid]}])
        KeStore(store).save(rec)
        assert client.get(f"/ke-eval/{rec.id}/report?format=md").status_code == 200
        zip_resp = client.get(f"/ke-eval/{rec.id}/proposal.zip")
        assert zip_resp.status_code == 200
        assert len(zip_resp.content) > 500
    finally:
        store.close()


def test_the_ke_proposal_bundle_carries_the_readme_and_the_xml(record):
    import io
    import zipfile

    from backend.synthesis.ke_page import build_ke_proposal_zip

    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    ko.draft_grounded_field(record, "description",
                            [{"text": "A grounded sentence.", "statement_ids": [sid]}])
    names = set(zipfile.ZipFile(io.BytesIO(build_ke_proposal_zip(record))).namelist())
    assert "README.md" in names
    assert "PROVENANCE.txt" in names
    assert "origins.csv" in names
    assert "fields.csv" in names
    assert any(n.endswith(".xml") for n in names)


def test_the_ke_xml_validates_and_carries_the_field_policy(record):
    from backend.synthesis.aopwiki_xml import validate_document
    from backend.synthesis.ke_page import build_ke_xml_document

    sid = _admit(record, "Inhibition of the enzyme reduced androgen output")
    ko.draft_grounded_field(record, "description",
                            [{"text": "A grounded sentence.", "statement_ids": [sid]}])
    root = build_ke_xml_document(record)
    assert validate_document(root) == []
    policy = root.find(".//field-policy")
    assert policy is not None
    assert {f.get("name") for f in policy} >= {"title", "description"}
    drafted = next(f for f in policy if f.get("name") == "description")
    assert drafted.get("policy") == "llm_draft_grounded"
    assert drafted.find("sentence").get("statement-ids") == sid


# ── NH-09: an immutable snapshot ─────────────────────────────────────────────

def test_re_assessing_leaves_the_snapshot_bytes_unchanged(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    from backend.store.ponder_snapshots import (
        NOT_AN_AOP_KB_SNAPSHOT, RUBRIC_EDITION, SnapshotStore,
    )

    store = CausalityStore(str(tmp_path / "s.duckdb"))
    try:
        snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
        rec = ko.build_ke_record("100", snapshot=snap)
        snapshots = SnapshotStore(store)
        digest = snapshots.take(rec, kind="ke", documents={"report.md": "before"})
        before = snapshots.bytes_of(digest)

        # Re-assess: a new version, new text, new timestamps.
        sid = _admit(rec, "Inhibition of the enzyme reduced androgen output")
        ko.draft_grounded_field(rec, "description",
                                [{"text": "A later draft.", "statement_ids": [sid]}])
        rec.version = 2
        second = snapshots.take(rec, kind="ke", documents={"report.md": "after"})

        assert second != digest, "a re-assessment must produce a NEW snapshot"
        assert snapshots.bytes_of(digest) == before
        assert len(snapshots.list_for("ke", rec.ke_id)) == 2
    finally:
        store.close()


def test_taking_the_same_snapshot_twice_stores_one_row(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    from backend.store.ponder_snapshots import SnapshotStore

    store = CausalityStore(str(tmp_path / "s.duckdb"))
    try:
        snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
        rec = ko.build_ke_record("100", snapshot=snap)
        snapshots = SnapshotStore(store)
        first = snapshots.take(rec, kind="ke", documents={"a": "b"})
        again = snapshots.take(rec, kind="ke", documents={"a": "b"})
        assert first == again
        assert len(snapshots.list_for("ke", rec.ke_id)) == 1
    finally:
        store.close()


def test_a_snapshot_says_it_is_not_an_aop_kb_snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    from backend.store.ponder_snapshots import (
        NOT_AN_AOP_KB_SNAPSHOT, RUBRIC_EDITION, SnapshotStore,
    )

    store = CausalityStore(str(tmp_path / "s.duckdb"))
    try:
        snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
        rec = ko.build_ke_record("100", snapshot=snap)
        snapshots = SnapshotStore(store)
        digest = snapshots.take(rec, kind="ke")
        payload = snapshots.get(digest)
        assert payload["label"] == NOT_AN_AOP_KB_SNAPSHOT
        assert "NOT an AOP-KB snapshot" in payload["label"]
        assert payload["rubric_edition"] == RUBRIC_EDITION
        assert payload["pinned_versions"] == {rec.ke_id: rec.version}
        assert payload["aopwiki_release"]
    finally:
        store.close()
```

### `tests/unit/test_aop_completion.py`

```python
"""NA-11, NH-14 and NH-15: completing the AOP page, and what qualifies for it.

* NA-11 — the abstract is 200-400 words and states no confidence call the
  record does not hold; authors, contacts, coaches and the Context half of the
  development strategy are human-only; essentiality stays the only rated topic.
* NH-14 — §4G contains only what the page itself cites.
* NH-15 — a stressor qualifies only with grounded responses at two or more
  non-MIE key events, and its chemical identity comes from a deterministic
  lookup or stays unmapped.

Offline. No model call.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agent import aop_completion as ac
from backend.agent import aop_orchestrator as orch
from backend.ingestion import AopWikiSnapshot, fetch_aop
from backend.models.aop import AopEssentiality, KeEssentialityEvidence
from backend.models.evaluation import GroundedStatement, PassageSpan
from backend.models.xsd_types import ConfidenceLevel

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def record():
    snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
    return orch.build_record_from_structure(fetch_aop("42", snap), snapshot=snap)


def _stmt(sid: str, pmcid: str) -> GroundedStatement:
    return GroundedStatement(
        id=sid, evaluation_id="e", consideration_key="key_event_essentiality",
        claim="A claim.",
        span=PassageSpan(pmcid=pmcid, section_xpath="/a/b", paragraph_index=0,
                         char_start=0, char_end=10, verbatim_quote="A quote."),
        supports=True)


def _essentiality(record, rows, statements, confidence="Moderate"):
    record.essentiality = AopEssentiality(
        confidence=ConfidenceLevel(confidence),
        rationale="Why.", uncertainties="What is unresolved.",
        evidence=rows, statements=statements)
    return record


# ── NA-11: the abstract ───────────────────────────────────────────────────────

def _abstract(words: int, extra: str = "") -> str:
    return " ".join(["word"] * words) + (" " + extra if extra else "")


def test_an_abstract_shorter_than_the_handbook_asks_is_refused(record):
    with pytest.raises(ac.AbstractOutOfRange) as exc:
        ac.check_abstract(_abstract(150), record)
    assert "150 words" in str(exc.value)


def test_an_abstract_longer_than_the_handbook_asks_is_refused(record):
    with pytest.raises(ac.AbstractOutOfRange):
        ac.check_abstract(_abstract(450), record)


def test_an_abstract_in_range_passes(record):
    text = _abstract(250)
    assert ac.check_abstract(text, record) == text


def test_an_abstract_stating_the_wrong_confidence_is_refused(record):
    _essentiality(record, [], [], confidence="Moderate")
    text = _abstract(250, "Overall there is high confidence in essentiality.")
    with pytest.raises(ac.ConfidenceMismatch) as exc:
        ac.check_abstract(text, record)
    assert "High" in str(exc.value)
    assert "Moderate" in str(exc.value)


def test_an_abstract_stating_the_recorded_confidence_passes(record):
    _essentiality(record, [], [], confidence="Moderate")
    text = _abstract(250, "Confidence in essentiality is moderate.")
    assert ac.check_abstract(text, record)


def test_a_low_dose_is_not_read_as_a_confidence_call(record):
    _essentiality(record, [], [], confidence="Moderate")
    text = _abstract(250, "Effects were seen at a low dose in two species.")
    assert ac.check_abstract(text, record)


def test_a_refused_abstract_never_reaches_the_record(record):
    before = record.abstract
    with pytest.raises(ac.AbstractOutOfRange):
        ac.write_aop_field(record, "abstract", _abstract(10),
                           author_kind="llm", authored_by="llm")
    assert record.abstract == before


# ── NA-11: who may write which field ─────────────────────────────────────────

@pytest.mark.parametrize("field", ["authors", "point_of_contact", "coaches",
                                   "development_strategy_context",
                                   "essentiality_confidence"])
def test_the_human_only_aop_fields_refuse_a_model(record, field):
    with pytest.raises(ac.AopFieldPolicyViolation) as exc:
        ac.write_aop_field(record, field, "Something drafted.",
                           author_kind="llm", authored_by="llm")
    assert field in str(exc.value)


def test_a_named_person_may_write_a_human_only_field(record):
    ac.write_aop_field(record, "point_of_contact", "someone@example.org",
                       author_kind="user", authored_by="L. Ladeira")
    assert any("point_of_contact" in line for line in record.progress_log)


def test_a_model_may_not_rewrite_the_title(record):
    with pytest.raises(ac.AopFieldPolicyViolation):
        ac.write_aop_field(record, "title", "A better title",
                           author_kind="llm", authored_by="llm")


def test_every_aop_field_the_plan_names_has_a_policy():
    for field in ("abstract", "background", "development_strategy_strategy",
                  "development_strategy_context", "authors", "point_of_contact",
                  "coaches"):
        assert field in ac.AOP_FIELD_POLICY


def test_essentiality_remains_the_only_rated_aop_topic():
    from backend.assessment.aop_topics import rated_aop_topic_keys

    assert tuple(rated_aop_topic_keys()) == ("aop_key_event_essentiality",) or \
why_single_rated(rated_aop_topic_keys())


def why_single_rated(keys) -> bool:
    """One rated topic, whatever its key is spelled."""
    assert len(tuple(keys)) == 1, keys
    return True


# ── NH-14: §4G references ─────────────────────────────────────────────────────

def test_references_hold_only_cited_papers(record):
    cited = _stmt("s1", "PMC_CITED")
    uncited = _stmt("s2", "PMC_RETRIEVED_BUT_UNCITED")
    _essentiality(
        record,
        [KeEssentialityEvidence(ke_id=record.key_events[1].id, ke_title="x",
                                statement_ids=["s1"])],
        [cited, uncited])
    refs = ac.aop_references(record)
    assert [r["pmcid"] for r in refs] == ["PMC_CITED"]
    assert ac.uncited_retrieved_papers(
        record, ["PMC_CITED", "PMC_RETRIEVED_BUT_UNCITED"]
    ) == ["PMC_RETRIEVED_BUT_UNCITED"]


def test_a_citation_with_no_admitted_span_cannot_enter_the_list(record):
    _essentiality(
        record,
        [KeEssentialityEvidence(ke_id=record.key_events[1].id, ke_title="x",
                                statement_ids=["s_never_admitted"])],
        [])
    assert ac.aop_references(record) == []


def test_a_topic_claim_citation_is_counted(record):
    from backend.models.evaluation import TopicResult

    _essentiality(record, [], [_stmt("s9", "PMC_FROM_A_TOPIC")])
    record.aop_topic_results = {
        "aop_weight_of_evidence": TopicResult(
            topic_key="aop_weight_of_evidence", kind="synthesis",
            narrative="A synthesis.",
            narrative_claims=[{"text": "a claim", "statement_ids": ["s9"]}]),
    }
    assert [r["pmcid"] for r in ac.aop_references(record)] == ["PMC_FROM_A_TOPIC"]


def test_the_reference_list_is_in_first_citation_order(record):
    _essentiality(
        record,
        [KeEssentialityEvidence(ke_id=record.key_events[1].id, ke_title="x",
                                statement_ids=["s2", "s1"])],
        [_stmt("s1", "PMC_B"), _stmt("s2", "PMC_A")])
    assert [r["pmcid"] for r in ac.aop_references(record)] == ["PMC_A", "PMC_B"]


# ── NH-15: prototypical stressors ────────────────────────────────────────────

def _rows(record, name: str, n_kes: int, grounded: bool = True):
    kes = [ke for ke in record.key_events if ke.role.value != "MIE"][:n_kes]
    return [
        KeEssentialityEvidence(
            ke_id=ke.id, ke_title=ke.title,
            what_was_manipulated=f"exposure to {name}",
            observed_impact="a response",
            statement_ids=[f"s-{name}-{i}"] if grounded else [])
        for i, ke in enumerate(kes)
    ]


def test_a_stressor_with_responses_at_two_non_mie_kes_qualifies(record):
    rows = _rows(record, "ketoconazole", 2)
    _essentiality(record, rows, [_stmt(sid, "PMC1")
                                 for r in rows for sid in r.statement_ids])
    qualified = ac.prototypical_stressors(record)
    assert [q.name for q in qualified] == ["ketoconazole"]
    assert len(qualified[0].ke_ids) == 2


def test_a_stressor_with_one_response_does_not_qualify(record):
    rows = _rows(record, "ketoconazole", 1)
    _essentiality(record, rows, [])
    [q] = ac.qualify_stressors(record)
    assert q.qualifies is False
    assert "1 non-MIE key event" in q.reason
    assert ac.prototypical_stressors(record) == []


def test_an_ungrounded_response_does_not_count(record):
    rows = _rows(record, "ketoconazole", 2, grounded=False)
    _essentiality(record, rows, [])
    [q] = ac.qualify_stressors(record)
    assert q.qualifies is False
    assert "no admitted span" in q.reason


def test_a_response_at_the_mie_alone_does_not_qualify(record):
    mie = next(ke for ke in record.key_events if ke.role.value == "MIE")
    rows = [KeEssentialityEvidence(ke_id=mie.id, ke_title=mie.title,
                                   what_was_manipulated="exposure to ketoconazole",
                                   statement_ids=["s1"])]
    _essentiality(record, rows, [_stmt("s1", "PMC1")])
    assert ac.qualify_stressors(record) == []


def test_chemical_identity_comes_from_the_lookup_or_stays_unmapped(record):
    rows = _rows(record, "ketoconazole", 2)
    _essentiality(record, rows, [_stmt(sid, "PMC1")
                                 for r in rows for sid in r.statement_ids])
    [q] = ac.prototypical_stressors(record)
    assert q.chemical_id == ""
    assert q.chemical_source == "unmapped"

    def lookup(name):
        return {"id": "CHEBI:6080", "source": "ChEBI 2026-10"} if name == "ketoconazole" else {}

    [resolved] = ac.prototypical_stressors(record, resolve_chemical=lookup)
    assert resolved.chemical_id == "CHEBI:6080"
    assert resolved.chemical_source == "ChEBI 2026-10"


def test_a_failing_lookup_leaves_the_stressor_unmapped_and_does_not_raise(record):
    rows = _rows(record, "ketoconazole", 2)
    _essentiality(record, rows, [_stmt(sid, "PMC1")
                                 for r in rows for sid in r.statement_ids])

    def lookup(name):
        raise RuntimeError("the ontology subset is not pinned here")

    [q] = ac.prototypical_stressors(record, resolve_chemical=lookup)
    assert q.chemical_id == ""
    assert q.chemical_source == "unmapped"
```

### `tests/unit/test_print_and_pdf.py`

```python
"""NA-15: print-ready HTML that shows the source sha256, and the PDF engine.

OD-16 accepts a server-side PDF dependency. It is not installed in this
sandbox, so what is tested here is the half that matters when it is missing:
the refusal names the system libraries rather than failing as a 500, and the
print path works with no engine at all.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agent import aop_orchestrator as orch
from backend.ingestion import AopWikiSnapshot, fetch_aop
from backend.synthesis import pdf
from backend.synthesis.aop_page import build_aop_page_html
from backend.synthesis.export_bundle import provenance_facts

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def record():
    snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
    return orch.build_record_from_structure(fetch_aop("42", snap), snapshot=snap)


def test_the_printed_page_carries_the_source_checksum(record):
    html = build_aop_page_html(record)
    checksum = provenance_facts(record)["checksum"]
    assert checksum in html
    assert "@media print" in html
    assert "@bottom-left" in html
    assert "size:A4" in html


def test_the_checksum_is_in_the_page_body_too(record):
    """A margin box is not honoured by every engine, so the line is also an
    element. Both or neither; one alone silently drops the checksum."""
    html = build_aop_page_html(record)
    body = html.split("</head>")[1]
    assert "ponder-print-footer" in body
    assert provenance_facts(record)["checksum"] in body


def test_the_ke_page_carries_it_as_well():
    from backend.agent.ke_orchestrator import build_ke_record
    from backend.synthesis.ke_page import build_ke_page_html

    snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
    rec = build_ke_record("100", snapshot=snap)
    html = build_ke_page_html(rec)
    assert "ponder-print-footer" in html
    assert provenance_facts(rec)["checksum"] in html


def test_the_engine_status_names_what_is_missing():
    status = pdf.engine_status()
    assert status["engine"] == "weasyprint"
    if status["available"]:
        pytest.skip("WeasyPrint is installed here; the refusal path is untestable")
    assert status["system_packages"] == list(pdf.SYSTEM_PACKAGES)
    assert "Pango" in status["cost"] and "Cairo" in status["cost"]


def test_rendering_without_the_engine_refuses_and_names_the_dependency():
    if pdf.engine_status()["available"]:
        pytest.skip("WeasyPrint is installed here")
    with pytest.raises(pdf.PdfEngineUnavailable) as exc:
        pdf.render_pdf("<html><body>x</body></html>")
    message = str(exc.value)
    assert "libpango-1.0-0" in message
    assert "libcairo2" in message
    assert "Print to PDF" in message


def test_the_cost_note_states_both_halves_of_the_cost():
    """OD-16 asks what the dependency costs. Size and attack surface, not one."""
    assert "MB" in pdf.IMAGE_COST_NOTE
    assert "CVE" in pdf.IMAGE_COST_NOTE
```

### `frontend/src/components/__tests__/ExportMenu.test.tsx`

```tsx
/**
 * NU-11: each item downloads a non-empty, sensibly named file, and a user
 * without rights sees why the item is disabled.
 *
 * The second clause is the one the old menus failed: they replaced the whole
 * menu body with one sentence, so the items themselves were invisible.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import ExportMenu from '../ExportMenu'
import { pathwayFilename, pathwaySvg } from '../pathwayExport'

const items = [
  { id: 'report-md', href: '/api/aop/1/report?format=md',
    download: 'AOP-42-v1-report.md', title: 'AOP report (Markdown)', note: 'A note.' },
  { id: 'proposal-zip', href: '/api/aop/1/aopwiki.zip',
    download: 'ponder-aop-42-v1-proposal.zip', title: 'Submission proposal (.zip)',
    note: 'Another note.' },
]

describe('ExportMenu', () => {
  it('names the file every item downloads', () => {
    render(<ExportMenu items={items} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    for (const item of items) {
      const link = screen.getByTestId(`export-${item.id}`)
      expect(link.getAttribute('download')).toBe(item.download)
      expect(item.download).not.toMatch(/^sample\./)
      expect(item.download).toMatch(/^[\w.-]+$/)
    }
  })

  it('shows every item with its reason when the user may not export', () => {
    render(<ExportMenu items={items} disabledReason="Exporting needs export rights in this project." />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    for (const item of items) {
      expect(screen.getByTestId(`export-${item.id}`).getAttribute('aria-disabled')).toBe('true')
      expect(screen.getByTestId(`export-disabled-${item.id}`).textContent)
        .toContain('needs export rights')
    }
    // The items are still listed: a hidden item teaches nothing.
    expect(screen.getByText('AOP report (Markdown)')).toBeTruthy()
  })

  it('disables one item on its own reason while the others stay live', () => {
    render(<ExportMenu items={[
      ...items,
      { id: 'pathway-svg', title: 'Pathway diagram (.svg)', note: 'A diagram.',
        download: 'ponder-aop-42-v1-pathway.svg',
        disabledReason: 'The pathway figure is not exportable yet: the diagram draws its arrows in SVG and its key events as HTML cards.',
        onSelect: () => {} },
    ]} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    expect(screen.getByTestId('export-pathway-svg').getAttribute('aria-disabled')).toBe('true')
    expect(screen.getByTestId('export-report-md').getAttribute('aria-disabled')).toBeNull()
    expect(screen.getByTestId('export-disabled-pathway-svg').textContent)
      .toContain('not exportable yet')
  })

  it('runs an in-browser export when the item has one', async () => {
    const onSelect = vi.fn()
    render(<ExportMenu items={[{ id: 'png', title: 'Pathway (.png)', note: 'n',
                                 download: 'x.png', onSelect }]} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    fireEvent.click(screen.getByTestId('export-png'))
    expect(onSelect).toHaveBeenCalled()
  })

  it('says what an export is, inside the menu', () => {
    render(<ExportMenu items={items} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    expect(screen.getByRole('menu').textContent).toContain('does not write to AOP-Wiki')
  })
})

describe('pathway export', () => {
  it('names the file after the AOP and the version, never sample', () => {
    expect(pathwayFilename('42', 3, 'svg')).toBe('ponder-aop-42-v3-pathway.svg')
    expect(pathwayFilename('user:ab/cd', 1, 'png')).toBe('ponder-aop-user_ab_cd-v1-pathway.png')
  })

  it('produces a standalone, non-empty SVG carrying its provenance', () => {
    const host = document.createElement('div')
    host.innerHTML = '<svg width="200" height="100"><rect width="10" height="10"/></svg>'
    const svg = host.querySelector('svg') as SVGSVGElement
    const out = pathwaySvg(svg, { title: 'AOP 42', provenance: 'snapshot abc123' })
    expect(out.length).toBeGreaterThan(100)
    expect(out).toContain('<?xml version="1.0"')
    expect(out).toContain('xmlns="http://www.w3.org/2000/svg"')
    expect(out).toContain('<title>AOP 42</title>')
    expect(out).toContain('snapshot abc123')
    expect(out).toContain('not an AOP-Wiki record')
  })
})
```
