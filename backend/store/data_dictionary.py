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

from backend.store import catalogue_map as cmap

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
    "admin_audit": {
        "action": "What was done, as a verb the audit view prints.",
        "actor_email": "The administrator's address at the time, kept so the trail reads without a join.",
        "actor_id": "The administrator who took the action.",
        "actor_name": "The administrator's display name at the time.",
        "actor_orcid": "The administrator's ORCID iD at the time, empty when they had none.",
        "after_value": "The value after the change.",
        "before_value": "The value before the change, for a reversible record.",
        "field": "The field that changed, when the action changed one.",
        "id": "Primary key of one recorded administrative action.",
        "note": "Free text the administrator gave as a reason.",
        "occurred_at": "When the action was taken.",
        "subject_id": "The account or object the action was taken on.",
    },
    "aop_evaluations": {
        "aop_id": "The AOP this assessment is of.",
        "created_at": "When the assessment row was written.",
        "id": "Primary key of one AOP-level assessment.",
        "snapshot_ver": "The AOP-Wiki snapshot release the assessment read.",
        "version": "Assessment version, incremented per re-run.",
        "visibility": "Privacy level of this assessment: private, platform or public (NP-01).",
        "visibility_confirmed_at": "When the level was widened.",
        "visibility_confirmed_by": "Who widened the level, since widening is never implicit.",
    },
    "aop_ker_links": {
        "aop_eval_id": "The AOP assessment this link belongs to.",
        "ker_id": "The key event relationship linked into that AOP.",
        "order_index": "Position of the relationship in the AOP's own order.",
    },
    "authored_entities": {
        "created_at": "When the entity was first written.",
        "created_by": "The user id of who wrote it (never a name); members see the name through the lookup.",
        "current_ver": "The version a read without a version returns.",
        "deleted_at": "When it was soft-deleted; null while live.",
        "deleted_by": "The user id of who deleted it.",
        "derived_from": "The AOP-Wiki entity this was forked from (NH-11, OD-14); null when authored outright.",
        "id": "The Ponder-minted identifier of an authored key event or relationship (NF-12).",
        "kind": "ke or ker.",
        "visibility": "Privacy level of this item: private, platform or public; null inherits the project's (NP-01, project console).",
        "visibility_confirmed_at": "When the level was widened.",
        "visibility_confirmed_by": "Who widened the level, since widening is never implicit.",
    },
    "authored_entity_versions": {
        "change_note": "What the author said changed.",
        "created_at": "When this version was written.",
        "created_by": "The user id of who wrote it (never a name); members see the name through the lookup.",
        "entity_id": "The authored entity this version is of.",
        "etag": "Concurrency token; an edit without a matching If-Match is refused.",
        "payload": "The stored structure for this version, as JSON.",
        "version": "Version number, increasing by one per edit.",
    },
    "authored_usage": {
        "aop_eval_id": "The AOP assessment that uses it.",
        "entity_id": "The authored entity being used.",
        "used_ver": "The version that AOP was built against, never upgraded silently (NA-07).",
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
        "limit_of_detection": "The smallest amount the method detects, with its unit, as stated; empty when not stated.",
        "limit_of_quantification": "The smallest amount the method quantifies reliably, with its unit, as stated; empty when not stated.",
        "lod_unit": "Unit of the limit of detection: a UCUM code from the catalogue unit list, or free text when lod_unit_free is true; empty reads as 'unit not recorded'.",
        "lod_unit_free": "True when lod_unit is free text that is not in the unit list, flagged as such.",
        "loq_unit": "Unit of the limit of quantification: a UCUM code, or free text when loq_unit_free is true.",
        "loq_unit_free": "True when loq_unit is flagged free text.",
        "uloq": "The upper limit of quantification, as stated; empty when not stated.",
        "uloq_unit": "Unit of the upper limit of quantification: a UCUM code, or free text when uloq_unit_free is true.",
        "uloq_unit_free": "True when uloq_unit is flagged free text.",
        "dynamic_range": "The working or dynamic range, as stated; empty when not stated.",
        "dynamic_range_unit": "Unit of the dynamic range: a UCUM code, or free text when dynamic_range_unit_free is true.",
        "dynamic_range_unit_free": "True when dynamic_range_unit is flagged free text.",
        "readout_unit": "Unit the method's readout is reported in: a UCUM code, or free text when readout_unit_free is true.",
        "readout_unit_free": "True when readout_unit is flagged free text.",
        "readout_scale": "The measurement scale of the readout: ratio, interval, ordinal, count, binary, nominal or censored; empty when not recorded.",
        "readout_basis": "What the readout is relative to: absolute, relative_to_control or other; empty when not recorded.",
        "readout_basis_note": "Free-text note on the basis, for example fold of vehicle, per cent of control or per mg protein.",
        "controls": "The controls the method itself requires, as its description or guideline states them (for example a positive and a negative control, a blank). Never the controls one experiment used.",
        "lod_basis": "How the limit of detection was obtained: determined_here, cited_from_source or manufacturer_stated; empty unless the quoted sentence shows it.",
        "loq_basis": "How the limit of quantification was obtained: determined_here, cited_from_source or manufacturer_stated; empty unless the quoted sentence shows it.",
        "uloq_basis": "How the upper limit of quantification was obtained: determined_here, cited_from_source or manufacturer_stated; empty unless the quoted sentence shows it.",
        "saturation_note": "A statement about signal saturation or a hook effect of the method, as the source states it; empty when not stated.",
        "interference_note": "A statement about substances or conditions that interfere with the readout, as the source states it; empty when not stated. Kept apart from limitations.",
        "applicability_domain": "What the method says it applies to, as the source states it; empty when not stated.",
        "precision_intra_assay": "The coefficient of variation the source calls intra-assay (within-run), as written, with its n only as the source states it; never estimated or computed.",
        "precision_inter_assay": "The coefficient of variation the source calls inter-assay (between-run), as written, with its n only as the source states it; never estimated or computed.",
        "tg_number": "The test guideline number as written, for example 442D; empty when the method follows none. A quote supports it.",
        "tg_version": "The adoption year or version of that guideline, as text; a person enters it.",
        "gd_number": "The number of a guidance document (a separate series from test guidelines), as text; a person enters it.",
        "demonstrated_taxon": "The taxon the method was shown to work in, as the source states it; empty when not stated.",
        "window_of_sensitivity": "The life stage or period in which the method works, as the source states it; empty when not stated. A quote supports it.",
        "method_type": "The kind of method, in the Methods2AOP sense, as a person types it (free text; no closed list is published).",
        "complexity_level": "How demanding the method is to run, in the Methods2AOP sense, as a person types it (free text). Not a rating of quality.",
        "assay_term_id": "The assay term from OBI or BAO as an OBO id such as OBI:0000070; syntax checked, nothing looked up. Empty when nobody set it.",
        "entry_status": "Whether the author has finished a hand-entered method: draft or complete. Every other row is complete. A draft stays private; only a complete entry can be shared.",
        "assay_term_label": "The label of that assay term, as typed.",
        "domain_match": "Whether demonstrated_taxon matches the key event's taxonomic applicability: match, mismatch or unknown; empty when nobody has assessed it. A person sets it.",
        "validation_state": "Whether the method is validated, and by what, as stated; empty when not stated. A person enters it; an extraction never does.",
        "measurement_principle": "The physical or biological principle the readout rests on, as the paper states it; empty when not stated.",
        "analyte": "The entity actually measured (a protein, a transcript, an ion current), as the paper states it.",
        "sample_matrix": "The sample the method reads (plasma, culture medium, tissue homogenate), as the paper states it.",
        "quote_sha256": "SHA-256 of the stored quote, so a cut or edited quote can be told from the original.",
        "extractor_confidence": "How clearly the paper states the method: high, medium or low. Never a number; empty on a row nobody extracted.",
        "extraction_version": "The extraction prompt version the row was written under; 0 for a row that was not extracted from a paper.",
        "seed_key": "Natural key of a seeded row, which is what makes seeding idempotent.",
        "origin": "How the row came to be: extracted from a paper, seeded from Methods2AOP, or user_entered (typed by a user, who owns the statement).",
        "visibility": "Who may see a user-entered row: private (the author), projects (members of the projects it was shared into) or platform (every approved user). catalogue for every other row, which the key-event scope rules govern.",
        "created_by": "The user who typed a user-entered row; empty on a withdrawn row and on every other row. Never exported.",
        "created_at": "When a user-entered row was typed.",
        "source_kind": "Where a user-entered method comes from: publication, in_house_sop, vendor, other or none.",
        "source_url": "A link to the method's source, as the user typed it (http or https only).",
        "source_basis": "A short free-text basis for a method with no DOI or link, such as an SOP number.",
        "contribution_licence": "The licence the author granted on the text of a platform-shared user entry.",
        "licence_consent": "True when the author consented to that licence; required for platform sharing.",
        "source_doi": "DOI of the paper or dataset the method was read from.",
        "source_pmcid": "Europe PMC id of the paper the method was read from.",
        "source_pmid": "PubMed id of that paper, when it has one.",
        "study_type": "Study type of the method: in vitro, in vivo, ex vivo, in silico, in chemico, human observational, clinical, human, ecological or other/unclear. Empty means not stated.",
        "test_guideline": "Study Test Guideline (Methods2AOP name): the published test guideline the method follows, when any.",
        "title": "The method's name, as a reader would say it.",
    },
    "catalogue_method_field": {
        "method_id": "The method the detail belongs to.",
        "value": "The detail in a few words, as the paper states it, or as a reviewer corrected it.",
        "quote": "The verbatim span of the paper that states the detail.",
        "paragraph_id": "Where in the paper that span sits (a section sign and the paragraph number).",
        "quote_sha256": "SHA-256 of the quote.",
        "recorded_at": "When the detail was recorded.",
    },
    "catalogue_method_ref": {
        "added_at": "When the reference was attached.",
        "method_id": "The method the reference belongs to.",
    },
    "catalogue_provenance": {
        "id": "Primary key of one provenance event.",
        "note": "Free text about the event, for a reader.",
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
        "taxon_text": "The species as the source wrote it.",
    },
    "corpus_manifest": {
        "doi": "DOI of the candidate.",
        "evaluation_id": "The assessment whose corpus this row belongs to.",
        "fetched_at": "When the full text was fetched.",
        "fulltext_source": "Which full-text source served the body: europepmc or pmc (NCBI PMC). The search arm is in source.",
        "jats_sha256": "Digest of the JATS body that was chunked.",
        "licence": "Licence class the gate read for the candidate (UNKNOWN when unreadable).",
        "licence_source": "Where the licence came from: search_result or batch_lookup.",
        "licence_url": "Licence URL, when the metadata gave one.",
        "paragraph_count": "How many paragraphs the body yielded.",
        "pmcid": "Europe PMC id of the candidate.",
        "pmid": "PubMed id of the candidate.",
    },
    "entity_aliases": {
        "created_at": "When the alias was recorded.",
    },
    "item_notes": {
        "author_id": "The signed-in user who wrote the note, never taken from the request body.",
        "created_at": "When the note was first written.",
        "deleted_at": "Soft delete; a deleted note is hidden but a reassessment that read it stays accountable.",
        "id": "Primary key of the note.",
        "item_id": "Ponder id of the item the note is about.",
        "item_kind": "aop, ker or ke.",
        "project_id": "The project the note belongs to; only its members can read it.",
        "text": "The note, free text, treated as data and never as instructions.",
        "updated_at": "When the note was last edited.",
        "version": "How many times the note has been edited, starting at 1.",
    },
    "entity_term": {
        "annotated_by": "The user who made a person's term annotation; NULL for script-made terms.",
        "entity_id": "The entity the annotation is about.",
        "iri": "IRI of the term, expanded from the CURIE.",
        "label": "Label of the term, or the free text when unmapped.",
        "mapped": "True when the value resolved to a pinned term.",
        "ontology": "Which ontology the term belongs to.",
        "recorded_at": "When the annotation was written.",
    },
    "entity_xrefs": {
        "asserted_at": "When the correspondence was recorded.",
        "left_id": "The identifier on the left of the correspondence.",
        "note": "Why the correspondence was asserted.",
        "right_id": "The identifier on the right.",
    },
    "evaluation_projects": {
        "added_at": "When it was placed.",
        "added_by": "Which user placed it.",
        "evaluation_id": "The assessment placed in a project.",
        "project_id": "The project it was placed in.",
    },
    "evaluations": {
        "created_at": "When the assessment row was written.",
        "id": "Primary key of one KER assessment.",
        "is_canonical": "True for the version shown by default.",
        "ker_id": "The key event relationship assessed.",
        "project_id": "The project the assessment belongs to, when it is in one.",
        "snapshot_ver": "The AOP-Wiki snapshot release the assessment read.",
        "version": "Assessment version, incremented per re-run.",
        "visibility": "Privacy level of this assessment: private, platform or public (NP-01).",
        "visibility_confirmed_at": "When the level was widened.",
        "visibility_confirmed_by": "Who widened the level, since widening is never implicit.",
    },
    "ke_component": {
        "action": "The action term, as the wiki writes it.",
        "ke_id": "The key event the component belongs to.",
        "object_curie": "CURIE of the biological object.",
        "object_iri": "IRI of that object term.",
        "object_label": "Label of that object term.",
        "process_curie": "CURIE of the biological process.",
        "process_iri": "IRI of that process term.",
        "process_label": "Label of that process term.",
    },
    "ke_evaluations": {
        "complete": "Whether every required field was filled; an export of a partial run is refused.",
        "created_at": "When the evaluation row was written.",
        "id": "Primary key of one key-event evaluation (NA-10).",
        "ke_id": "The key event evaluated.",
        "snapshot_ver": "The AOP-Wiki snapshot release the evaluation read.",
        "version": "Evaluation version, incremented per re-run.",
        "visibility": "Privacy level of this item: private, platform or public; null inherits the project's (NP-01, project console).",
        "visibility_confirmed_at": "When the level was widened.",
        "visibility_confirmed_by": "Who widened the level, since widening is never implicit.",
    },
    "m2a_field": {
        "definition": "The term definition as published.",
        "example_input": "The example value as published.",
        "field_name": "The field's name in the published table.",
        "ontology": "The ontology Methods2AOP suggests for it.",
        "ontology_iri": "The IRI the published table gives.",
        "source_id": "The source_record row for the published table.",
    },
    "membership_requests": {
        "decided_at": "When it was decided; null while pending.",
        "decided_by": "Who decided it.",
        "id": "Primary key of one request to join a project.",
        "project_id": "The project asked to join.",
        "reason": "What the requester said, shown to whoever decides.",
        "requested_at": "When the request was made.",
        "rights_asked": "The rights requested, so a grant is never wider than the ask.",
        "status": "pending, granted or refused.",
        "user_id": "The account asking.",
    },
    "method_ke_link": {
        "accepted": "The user's note on whether the method is accepted in the scientific or regulatory community (Handbook v2.8). Blank until a person writes it.",
        "authority": "Who stands behind this observation.",
        "confidence_at": "When the user last wrote the confidence fields of this link.",
        "confidence_by": "The person who last wrote the confidence fields of this link.",
        "confirmed_at": "When they confirmed it.",
        "confirmed_by": "The person who confirmed it, when one did.",
        "direct_or_indirect": "The user's note on whether the method measures the key event directly or indirectly (Handbook v2.8). Blank until a person writes it.",
        "direction": "The direction of change, from EMOD's BiologicalActionEnum.",
        "fit_for_purpose": "The user's note on whether the method is fit for purpose for this key event (Handbook v2.8). Blank until a person writes it.",
        "linked_at": "When the link was written.",
        "method_id": "The method this observation is about.",
        "paragraph_id": "Where in the source that span sits.",
        "polarity": "Whether the reading supports the key event, is null, or contradicts it.",
        "proxy_for_effect": "True when the method measures a stand-in for the key event. Read with relevance as the Methods2AOP Endpoint Relationship: a proxy is shown as 'proxy'.",
        "quote": "The verbatim span the link rests on.",
        "reproducible": "The user's note on whether the method is reproducible (Handbook v2.8). Blank until a person writes it.",
        "relevance": "Endpoint Relationship (Methods2AOP name): how the method relates to this key event, direct, indirect or unrated. Together with proxy_for_effect it gives direct, indirect or proxy.",
        "source_id": "The source_record row this observation rests on.",
        "source_pmcid": "The paper the link was read from.",
        "status": "proposed, confirmed or rejected.",
    },
    "ontology_ancestor": {
        "curie": "The term whose ancestors these are.",
        "distance": "Steps from the term to the ancestor; 0 is itself.",
        "release_id": "The release the closure was built in.",
    },
    "ontology_release": {
        "loaded_at": "When the subset was loaded.",
        "term_count": "How many terms the subset loaded.",
    },
    "ontology_term": {
        "curie": "CURIE of the term, as data writes it.",
        "iri": "IRI of the term.",
        "label": "The term's label in this release.",
        "obsolete": "True when the release marks the term obsolete.",
        "release_id": "The release this row belongs to.",
    },
    "ponder_snapshots": {
        "aopwiki_release": "The AOP-Wiki release the frozen assessment read.",
        "created_at": "When the snapshot was taken.",
        "rubric_edition": "The rubric edition the ratings were made under; a rubric change re-reads them all.",
    },
    "project_items": {
        "added_at": "When the item was placed in the project.",
        "added_by": "Who placed it.",
        "item_id": "The item's own identifier, in its kind's scheme.",
        "item_kind": "What kind of thing the item is: aop_eval, ke_eval, authored_ke, authored_ker, catalogue_row. KER assessments are not listed here: evaluation_projects places them.",
        "project_id": "The project this item belongs to.",
    },
    "project_members": {
        "granted_at": "When membership was granted.",
        "granted_by": "Who granted it.",
        "project_id": "The project.",
        "user_id": "The member.",
    },
    "projects": {
        "created_at": "When the project was created.",
        "description": "What the project is for.",
        "id": "Primary key of one project.",
        "name": "The project's name.",
        "owner_id": "The user who owns the project.",
        "public_id": "The citable PJ\u2026 code of the project.",
        "start_mode": "Retired and unused; kept only so older databases keep their shape.",
        "visibility": "Privacy level of the project, which its contents inherit (NP-01, NP-02).",
    },
    "retired_id": {
        "entity_kind": "What kind of entity it named.",
        "local_id": "The identifier that is now spent.",
        "merged_into": "The identifier it was merged into, when it was.",
        "retired_at": "When it was retired.",
        "retired_by": "Who retired it.",
    },
    "rights_capabilities": {
        "capability": "The capability granted.",
        "rights": "The rights level a capability is granted to.",
        "updated_at": "When the grant last changed.",
        "updated_by": "Who changed it.",
    },
    "rights_matrix_state": {
        "id": "Single-row key of the saved matrix.",
        "saved_at": "When the matrix was saved.",
        "saved_by": "Who saved it.",
    },
    "schema_meta": {
        "applied_at": "When it was applied.",
        "description": "What that migration did.",
        "version": "The migration number applied.",
    },
    "sessions": {
        "api_key_ephemeral": "A provider key held for this session only.",
        "created_at": "When the session started.",
        "expires_at": "When it expires.",
        "token": "The session token.",
        "user_id": "The user the session belongs to.",
    },
    "source_record": {
        "doi": "DOI of the source.",
        "licence": "The licence, or the literal 'unknown'.",
        "pmcid": "Europe PMC id, for an article.",
        "pmid": "PubMed id, for an article.",
        "registered_at": "When the source was first registered.",
        "title": "The source's title.",
        "url": "Where the source was read from.",
    },
    "statement_bank": {
        "statement_id": "The use the bank row indexes: the id of a statement_use row, and the id votes are cast under.",
        "evaluation_id": "The assessment that grounded the statement.",
        "ker_id": "The relationship the statement was grounded for; decides who may reuse it.",
        "upstream_title": "Title of the upstream key event, for the mechanism match.",
        "downstream_title": "Title of the downstream key event, for the mechanism match.",
        "mechanism": "The relationship's mechanism text, for the similarity match against a new assessment.",
        "created_at": "When the bank row was written.",
        "validation_status": "Where the statement stands after review: a cache written only by refresh_bank_status from the votes and admin_override.",
        "admin_override": "An administrator's ruling (accepted or rejected) that wins over the votes; empty when the votes decide. Every change is in the admin audit.",
    },
    # Split layout only (database separation, step 2): one allocator per file.
    # Split layout only (rollout step 4).
    "split_state": {
        "key": "The name of the fact recorded ('split_complete').",
        "value": "The JSON record of it: hashes, counts and the backup used.",
        "written_at": "When it was written.",
    },
    "paper": {
        "pmcid": "Primary key: the paper's PMCID. One row per paper, shared by every project.",
        "pmid": "The paper's PubMed id, when known.",
        "doi": "The paper's DOI, when known.",
        "record_type": "What kind of record it is, as a code: PRI primary research, SYS systematic review, MAN meta-analysis, NAR narrative or other review, GDL guideline or consensus, OTH other.",
        "system": "What was studied, as a code: HUM human, ANI animal in vivo, EXV ex vivo, VIT in vitro, CHM in chemico, SIL in silico, FLD field, UNC unclear. Empty for a review, guideline or other record.",
        "design": "How a human or animal study was designed, as a code: RCT, NRT, COH, CCS, XSE, CAS, EXA controlled experiment, NA not applicable. Empty when it does not apply.",
        "design_status": "How far to trust the three codes: auto (metadata and model agree), disputed (metadata is specific and the model differs), unverified (the quote failed or the model could not tell), confirmed (a person checked it).",
        "design_by": "The user id of the person who confirmed the design; empty when it was assigned automatically.",
        "design_quote": "The exact Methods or abstract sentence that shows the design, checked against the cached text.",
        "design_paragraph": "Index of the paragraph that holds that sentence.",
        "checked_at": "When the design was assigned or last confirmed.",
    },
    "public_id_seq": {
        "next_value": "The next number that prefix will hand out.",
        "prefix": "The identifier prefix being allocated.",
    },
    "project_id_seq": {
        "next_value": "The next number that prefix will hand out.",
        "prefix": "The identifier prefix being allocated.",
    },
    "statement_id_seq": {
        "next_value": "The next number that prefix will hand out.",
        "prefix": "The identifier prefix being allocated.",
    },
    "stream_tickets": {
        "created_at": "When it was issued.",
        "expires_at": "When it expires.",
        "ticket": "The one-time ticket for a stream.",
        "user_id": "The user it was issued to.",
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
        "release_id": "The ChEBI release it resolved in.",
    },
    "user_validations": {
        "evaluation_id": "The assessment the vote is about.",
        "id": "Primary key of one validation vote.",
        "rationale": "Why the voter decided as they did.",
        "statement_id": "The statement voted on.",
        "timestamp": "When the vote was cast.",
        "reason_code": "Why a rejection was cast: quote_does_not_support, wrong_direction, wrong_study_type, wrong_key_events, too_vague or other. Empty for an accept or a withdrawal.",
        "legacy_session": "Split layout only: the raw voter label when it is not a user id ('ui-user', 'anonymous'); empty for a real user.",
        "user_session": "Who cast the vote: the voter's user id for a signed-in vote, never a name. A client-supplied label ('ui-user', 'anonymous') for legacy votes; legacy_session then holds the raw label when it is not a users.id.",
    },
    "users": {
        "affiliation": "The user's stated affiliation.",
        "approved_at": "When the account was admitted; null while it is still pending.",
        "approved_by": "The administrator who admitted the account (NS-04).",
        "created_at": "When the account was created.",
        "deleted_at": "When the account was erased; the row then stays as a tombstone (id and this date only) so ids in records keep resolving to 'a deleted user'.",
        "disabled": "True when the account may not sign in.",
        "id": "Primary key of one user.",
        "must_change_password": "True until the user sets their own password.",
        "name": "The user's display name.",
        "orcid": "The ORCID iD this account signs in with, empty for a development password account.",
        "orcid_name": "The name ORCID returned, kept so a record names a person and not an iD.",
        "password_hash": "Hash of the password; never the password.",
        "password_salt": "Salt used for that hash.",
        "preferred_model": "The model this user's runs default to.",
        "preferred_preset": "The run preset this user defaults to.",
        "role": "Account tier: what this account may do without asking (NS-01).",
    },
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
    # Joined on the catalogue and schema too, and DISTINCT: information_schema
    # lists every attached file, and schema_meta exists in each of them, so a
    # split store would otherwise list its columns three times.
    rows = conn.execute(
        "SELECT DISTINCT t.table_name, c.column_name, c.data_type, "
        "c.ordinal_position "
        "FROM information_schema.tables t "
        "JOIN information_schema.columns c ON c.table_name = t.table_name "
        "AND c.table_catalog = t.table_catalog "
        "AND c.table_schema = t.table_schema "
        "WHERE t.table_type = 'BASE TABLE' "
        "ORDER BY t.table_name, c.ordinal_position").fetchall()
    tables: dict[str, list[tuple[str, str]]] = {}
    for table, column, data_type, _position in rows:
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
    # The two per-file allocators exist only in a split store.
    views = set(VIEW_NOTES) | set(cmap.SPLIT_ONLY_TABLES) | cmap.DROPPED_TABLES
    return sorted(name for name in described - live
                  if name.split(".")[0] not in views
                  and name not in cmap.SPLIT_ONLY_COLUMNS)


def _table_blocks(names, tables, known) -> list[str]:
    lines: list[str] = []
    for table in names:
        lines += [f"### `{table}`", "", "| column | type | description |", "|---|---|---|"]
        described = known.get(table, {})
        for column, data_type in tables[table]:
            text = (described.get(column) or "").strip() or "**no entry**"
            lines.append(f"| `{column}` | {data_type} | {text} |")
        lines.append("")
    return lines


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
    tables = schema_columns(conn)
    # Rollout step 6: the document follows the split layout, one section per
    # file. The map is static, so a table nobody has assigned still gets a
    # section ("Unassigned") instead of being dropped.
    sections = [
        (cmap.ASSESSMENTS, "File: `assessments.duckdb`",
         "Public-facing assessments, authored entities, ontology and catalogue "
         "data. Shareable only through the filtered release export "
         "(`POST /admin/release`), never as a file. No article text is stored "
         "in any file: full text is held in memory for one login session only."),
        (cmap.STATEMENTS, "File: `statements.duckdb`",
         "Statements and the validation votes cast on them (`user_validations`). "
         "Shareable only through the filtered release export; a vote is "
         "attributed by user id, never by name."),
        (cmap.USERS, "File: `users.duckdb`",
         "Accounts, sessions, projects, memberships, rights and the admin audit. "
         "Personal data. It never leaves the instance."),
    ]
    placed: set[str] = set()
    for db, heading, blurb in sections:
        mine = sorted(t for t in tables
                      if cmap.TABLE_FILE.get(t) == db and t not in cmap.PER_FILE_TABLES)
        placed.update(mine)
        lines += [f"## {heading}", "", blurb, ""]
        lines += _table_blocks(mine, tables, known)
    lines += ["## In every file", "",
              "Each file keeps its own migration history.", ""]
    lines += _table_blocks(sorted(t for t in tables if t in cmap.PER_FILE_TABLES),
                           tables, known)
    rest = sorted(t for t in tables
                  if t not in placed and t not in cmap.PER_FILE_TABLES)
    if rest:
        lines += ["## Unassigned", ""] + _table_blocks(rest, tables, known)
    if VIEW_NOTES:
        lines += ["## Views", "", "| view | what it is |", "|---|---|"]
        for view, note in sorted(VIEW_NOTES.items()):
            lines.append(f"| `{view}` | {note} |")
        lines.append("")
    return "\n".join(lines)
