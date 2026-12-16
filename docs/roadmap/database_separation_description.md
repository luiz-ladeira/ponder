# Data architecture and data model of Ponder

## Architecture

Ponder stores mechanistic assessments of adverse outcome pathways (AOPs) [1,2]. The assessments cover key event relationships (KERs), key events (KEs) and complete AOPs, together with the literature evidence on which each assessment rests. The records are held in three embedded DuckDB databases [3], one secrets file and one erasure ledger. The databases are partitioned by provenance, sensitivity and lifecycle. The assessments database (`assessments.duckdb`) holds the scientific products: the KER and AOP assessments, the KEs and KERs that users author, the corpus manifest, the methods catalogue, the ontologies, the register of AOP-Wiki snapshots and the identifier aliases. The statements database (`statements.duckdb`) holds the evidence: the statements grounded in the literature, a reusable statement bank and the validations by reviewers. The users database (`users.duckdb`) holds accounts, sessions, projects, project membership and the assignment of assessments to projects. It is the only database that holds personal data. The secrets file (`assessments.duckdb.secrets`) holds the saved API key of each user in encrypted form, and the erasure ledger (`assessments.duckdb.erasures`) holds the identifier and the date of each deleted account.

No database or file holds the full text of an article. Text from articles with an open licence is held in the memory of the server process for the length of the login session and is emptied when the session ends, so no backup or export of a file can contain it. Ponder keeps the article identifiers, the licence, a content hash, the quotes that a statement cites with their offsets, and its own structured assessments, and it retrieves the text again when a later run needs it.

The partition follows from the different release conditions of the data. Assessments and statements are research outputs that should meet the FAIR principles [4], and they can leave the instance only through a filtered release export. User records are personal data under the General Data Protection Regulation [5] [CITE 1: confirm article-level basis]. Holding each class in its own file allows independent versioning, backup and restoration, and confines a corrupted file or a failed migration to one store.

The filtered release export is the only route by which research records leave an instance (`POST /admin/release`, administrators only). It writes the assessments whose effective visibility is public and the statements of the public KER assessments, together with an anonymous tally of reviewer validations. It starts only when the cross-store consistency check finds no unresolved reference. Every authorship and reviewer field is replaced by the label "reviewer", every text value is scanned for e-mail addresses and ORCID iDs, and the export stops if a user identifier, or the name of a user in a person-typed field, appears anywhere in the output. The export contains no article text. A verbatim quote is written in full only when the licence of its source article is CC0, public domain or CC BY, and any other quote is cut at a sentence boundary to at most 240 characters. The users database, the secrets file and the erasure ledger are never part of the export. The export ends with a manifest that records the SHA-256 hash of each file, the schema version of each database, the code revision and the model and prompt versions of the runs. The licence of the deposit is not yet chosen, and the manifest records it as NOASSERTION.

One server process opens the assessments file as the owning connection and attaches the statements and users files to the same connection, so a query can read across the three files. Each thread works through its own cursor with a search path that resolves a table name to the file that holds it. Every table name is unique across the files, and the migration table `schema_meta` is the only name that exists in all three. The engine accepts writes to a single attached database within one transaction, because transactions are atomic only within each database file [6]. Operations that span files therefore write in a fixed order, assessments first, statements second and users last, and each step is idempotent, so a retry after an interruption completes the missing writes. A reconciliation procedure reports references whose target is missing. It runs before every release export and after every restore.

Schema changes follow one global sequence of numbered, forward-only migrations (1 to 36 in this version, with 27 unused). Each migration declares the files it changes. Each file records the migrations that apply to it in its own `schema_meta` table and refuses to open under code older than its own version, and a copy of the files is taken before any pending migration runs. Backups are taken as one set of the three databases and the secrets file under a single timestamp, with a manifest of file hashes that is verified before a restore. After a restore, the erasures recorded in the ledger are replayed. In read-write mode one process opens the database files [7], and the session cache lives in the memory of one process, so one server process serves the data folder.

## Data model

The tables of each database are grouped below. The glossary after Figure 1 explains each group.

### Users database

| Table group | Tables | Content |
|---|---|---|
| Accounts | `users` | One row per person: identifier, name, e-mail address, credential, role, approval state, affiliation, model preferences and, for accounts that link one, the ORCID iD [8]. A deleted user keeps a row with the identifier, the deletion date, the creation time, the role `rejected`, a disabled flag and placeholders for name and e-mail address. |
| Sessions | `sessions`, `stream_tickets` | Login sessions and the short-lived tickets for streaming responses. The session API key is stored encrypted. |
| Projects | `projects`, `project_members`, `project_id_seq` | Projects, their members and roles, and the counter for project codes. |
| Assessment scope | `project_items`, `evaluation_projects` | The assessments and authored records that each project can read. |
| Access control | `membership_requests`, `rights_matrix_state`, `rights_capabilities`, `admin_audit` | Requests to join a project, the capability matrix and the administrative audit trail. |

### Assessments database

| Table group | Tables | Content |
|---|---|---|
| KER assessments | `evaluations` | Versioned assessments of a KER, with the identifier of the project that started the run. |
| AOP assessments | `aop_evaluations`, `aop_ker_links` | Assessments of whole AOPs, including authored AOPs, and the KER assessments each one rests on. |
| Authored records | `authored_entities`, `authored_entity_versions`, `authored_usage` | KEs and KERs written in Ponder, with every version. |
| Corpus manifest | `corpus_manifest` | One row per paper considered for an assessment, with metadata only: the identifiers, the search arm that found it, the retrieval status, the licence and the hash of the text that was read. |
| Methods catalogue | `catalogue_method`, `method_ke_link`, `catalogue_test_system`, `catalogue_method_ref`, `catalogue_provenance`, `source_record`, `wiki_span`, `m2a_field`, views `catalogue_assay` and `catalogue_observation` | Laboratory test methods and the KEs they measure. |
| Ontologies | `ontology_release`, `ontology_term`, `ontology_ancestor`, `ke_component` | Pinned ontology releases, their terms and ancestors, and the components of each KE. |
| Project notes | `item_notes` | Free-text notes that a project member writes on an AOP, KE or KER inside one project, visible to that project's members. Each note carries the author's user identifier. |
| Term annotations | `entity_term` | Ontology terms attached to an entity field, with the original free text kept beside the term. |
| Snapshot register | `snapshot_releases` | The AOP-Wiki releases that Ponder has loaded. |
| Identifier aliases | `entity_aliases` | Alternative identifiers that resolve to the same entity. |
| Other reference tables | `ke_evaluations`, `entity_xrefs`, `stressor_xref`, `retired_id`, `ponder_snapshots`, `split_state` | Tables that exist in the schema and that no part of the interface fills in this version, plus the marker that records that the one-time split finished. |
| Allocator | `public_id_seq` | Counter for public identifiers minted in this file. |

### Statements database

| Table group | Tables | Content |
|---|---|---|
| Grounded statements | `grounded_statements` | A statement extracted from a paper, anchored to a span of its text, with the licence of the source article. |
| Statement bank | `statement_bank` | Statements kept for reuse across assessments, with the same licence field. |
| Reviewer validations | `user_validations` | The accept or reject decision of each reviewer on a statement. The voter's user identifier is in the column `user_session`, and a legacy client label (such as `ui-user`) is kept in `legacy_session`. |
| Orphans | `orphan_statements` | The place where an administrator's repair parks a statement whose assessment is gone. |
| Allocator | `statement_id_seq` | Counter for statement codes. |

### Identifiers and references between stores

No foreign key spans two files. A record in one file refers to a record in another file by its identifier, and a reference that no longer resolves is reported by the reconciliation procedure.

- `project_items.item_id` and `evaluation_projects.evaluation_id` (users) point to assessments and authored records (assessments).
- `evaluations.project_id` (assessments) points to the project that started the run (users). It records provenance. The right to read an assessment is decided from `evaluation_projects` and `project_items` in the users database.
- `evaluation_id` (statements, in `grounded_statements`, `statement_bank` and `user_validations`) points to the KER assessment from which the statement was extracted. It is empty for a statement about a KE. `subject_id` (`grounded_statements`) points to the KE or KER that the statement is about, which can be an AOP-Wiki identifier or an authored `uke:` or `uker:` identifier.

The user identifier is the one link that carries information about people. It is a random UUID that is not derived from a name, an e-mail address or an ORCID iD. The assessments database stores it in authorship and decision columns such as `created_by` (authored records), `curated_by` (catalogue methods), `confirmed_by` (method-to-KE links) and `author_id` (project notes), the statements database stores it as the voter of a validation, the secrets file stores it as the owner of a key and the erasure ledger stores it as the identifier of an erased user. The server derives the identifier from the authenticated caller and never from the request body. Name, e-mail address, affiliation and ORCID iD exist only in the users database, and public responses and release exports carry the identifier alone. Members of a project resolve an identifier to a name through a lookup that checks the project membership of the caller and of the target. Because the users database can still resolve an identifier to a person, the identifier is pseudonymous and remains personal data in the sense of the regulation [5] [VERIFY 3: Art. 4(5) and Recital 26]. When an account is deleted, its row is reduced to the tombstone described in the data model, its sessions, memberships and secrets entry are removed, the personal fields copied into the audit trail are cleared, and the identifier and date are written to the erasure ledger.

Each file allocates its own permanent public identifiers: codes for KEs, KERs, AOPs and methods in the assessments database, statement codes in the statements database and project codes in the users database. AOP-Wiki records keep their AOP-Wiki integer identifiers. Authored KEs carry the public code PKU and authored KERs the code PRU, each followed by five digits (their internal identifiers are `uke:` and `uker:` followed by a UUID), and authored AOPs carry `user:` followed by eight hexadecimal characters.

![Architecture diagram: users, assessments and statements databases, a secrets file, an erasure ledger and an in-memory session cache, linked by identifiers](database_separation_diagram.svg)

**Figure 1. Data architecture of Ponder.** Three DuckDB databases (users, assessments and statements), a secrets file and an erasure ledger hold the persistent records. The session cache is held in process memory only and is drawn with a dashed border because it is not a file. The database cards list the groups of tables, and the other cards list their contents. Grey arrows are references by identifier between stores (no foreign key), labelled with the column that carries the reference. They point to the store that holds the referenced record. Terracotta arrows carry the opaque user identifier from the users database to the stores that record who created, curated, confirmed or reviewed a record, who owns a saved key and which user was erased. Writes that span stores run in the order assessments, statements, users.

### Glossary

**Databases and files**

- **DuckDB.** The embedded database engine that stores each of the three databases as one file on disk. Ponder runs it inside the server process and needs no separate database server.
- **Users database (`users.duckdb`).** The file that holds everything about people and who may see what. It is the only store with names, e-mail addresses and credentials.
- **Assessments database (`assessments.duckdb`).** The file that holds Ponder's assessments and the reference data they use. It is the owning connection, and the other two files are attached to it.
- **Statements database (`statements.duckdb`).** The file that holds the statements drawn from the literature and the reviewers' decisions on them.
- **Secrets file.** A single file, readable only by its owner, that holds the saved API key of each user. Each key is encrypted with AES-GCM, an authenticated encryption method that also detects tampering, and the encryption key is kept outside the data folder.
- **Erasure ledger.** A single file of identifiers and dates, one line for each deleted user. It is kept outside the backups and replayed after a restore, so a restore cannot bring a deleted person back.
- **Session cache.** A store in the memory of the server process that holds the full text of articles with an open licence while a user works. It is written to no file, so no backup or export can contain it, and it is emptied when the login session ends.

**Users database**

- **Accounts.** The table `users`. Each row has an identifier, name, e-mail address, credential, approval state, affiliation, model preferences and the ORCID iD for accounts that link one. A deleted user keeps the identifier, the deletion date, the creation time, the role `rejected` and a disabled flag, with placeholders for the name and e-mail address.
- **Sessions and stream tickets.** The record of each login and the short-lived tickets that authorise a streaming response. The API key a user supplies for one session is stored encrypted and ends with the session.
- **Projects and members.** Projects are the unit that decides who may read an assessment. Members have a role in the project. The project-code allocator is the counter that issues codes such as PJ0001.
- **Assessment-to-project scope.** The tables `project_items` (each assessment or authored record a project may read) and `evaluation_projects` (the same for KER assessments).
- **Membership requests, rights, audit.** The table `membership_requests` holds the requests to join a project, `rights_matrix_state` and `rights_capabilities` hold the matrix of capabilities that each role has, and `admin_audit` logs administrative actions.

**Assessments database**

- **AOP, KE and KER.** An adverse outcome pathway (AOP) is a chain of key events (KEs) that links a molecular initiating event to an adverse outcome. A key event relationship (KER) is the link between two key events. These are the terms of the AOP-Wiki and of the OECD handbook.
- **KER assessments (versioned).** Ponder's weight-of-evidence assessment of one KER. Each new run of the same KER is stored as a new version, and earlier versions stay readable.
- **AOP assessments and KER links.** The assessment of a whole AOP and the table that links it to the KER assessments it rests on. Authored AOPs, which users write in Ponder, are stored here too.
- **Authored KEs and KERs (versioned).** Key events and relationships that a user writes in Ponder and that the AOP-Wiki does not hold. Every edit creates a version.
- **Corpus manifest.** The list of papers considered for an assessment, with metadata only. For each paper it records the identifiers (PMCID, PMID, DOI), the search that found it, the retrieval status (for example retrieved, no full text or not an open licence), the licence, the time of retrieval and a hash (SHA-256 fingerprint) of the text that was read. The hash lets a later run detect that a paper has changed. The article text itself is not stored here or in any other database.
- **Methods catalogue.** A reference library of laboratory test methods and the key events they measure. A method is a way of measuring something, such as an assay, an imaging method or a sequencing method. The table `catalogue_method` has one row per method with its title, kind, read-out (the `endpoint`) and public code (PM followed by digits). The table `method_ke_link` records that a method measures, perturbs or reports a given key event, with the quote that supports the link. The table `catalogue_test_system` records the species, tissue or cell line in which a method is run. The table `catalogue_method_ref` lists the protocols, papers and guidelines that describe a method. The table `source_record` is the register of every source the catalogue cites (paper, AOP-Wiki snapshot, ontology release, dataset, guideline). The table `catalogue_provenance` records who or what created or changed each row and when, in the structure of the W3C PROV-O model [9]. The table `wiki_span` anchors a field to a character range of an AOP-Wiki snapshot. The table `m2a_field` holds the list of 58 fields of the Methods2AOP dataset (Karmaus et al., Zenodo, CC BY 4.0) [10], which tells curators which fields to record and from which ontology each field takes its values. The views `catalogue_assay` and `catalogue_observation` expose the method and link tables under the field names of the EMOD data model. In this version the catalogue has the schema, read routes (`/catalogue/...`) and one route that confirms a proposed method. No seeding step runs at start-up, and the interface has no catalogue page.
- **Ontologies.** Controlled vocabularies such as the Gene Ontology and ChEBI, loaded as pinned releases so that a term always means what it meant on the day it was used. The table `ontology_release` records each release with its file hash and licence, `ontology_term` holds the terms (identifier, label, obsolete flag, replacement), `ontology_ancestor` holds each term's ancestors so that a search by parent term is a lookup, and `ke_component` splits a key event into its action, object term and process term. In this version these tables exist and no route or start-up step fills them.
- **Project notes and term annotations.** The table `item_notes` holds notes that members write on an item within one project, each with the author's user identifier and a soft-delete flag. The table `entity_term` holds ontology terms attached to a field of an entity, with the original free text kept beside the term.
- **AOP-Wiki snapshot register.** The table `snapshot_releases`, which records each AOP-Wiki release that Ponder has loaded, so an assessment can state which release it used.
- **Identifier aliases.** The table `entity_aliases`, which maps alternative identifiers of an entity (for example, a retired or authored identifier) to the identifier Ponder uses.
- **`aop_ker_links` and `authored_usage`.** `aop_ker_links` joins an AOP assessment to the KER assessments it uses, and `authored_usage` records where an authored KE or KER is used.
- **Public-id allocator.** The table `public_id_seq`, a counter per prefix that issues the next public code in this file.

**Statements database**

- **Grounded statements, each with its source licence.** A statement in plain language that Ponder extracted from a paper and anchored to a quote and its position in the text. The licence of the source article is stored with the statement and decides how much of the quote may leave the system.
- **Statement bank (reusable), each with its source licence.** Statements kept so that several assessments can reuse them, with the same licence field.
- **Reviewer validations.** The decision of each reviewer to accept or reject a statement. The reviewer is stored as a user identifier.
- **Statement-code allocator.** The table `statement_id_seq`, which issues statement codes.

**Arrows, labels and legend**

- **`project_items.item_id`.** The column in the users database that holds the identifier of an assessment or authored record that a project may read.
- **`evaluation_projects.evaluation_id`.** The column in the users database that holds the identifier of a KER assessment linked to a project.
- **`evaluations.project_id`.** The column in the assessments database that holds the project from which an assessment was started. The right to read the assessment is decided from `evaluation_projects` and `project_items`, so this column records only where the run started.
- **`grounded_statements.evaluation_id`.** The column in the statements database that holds the identifier of the KER assessment from which a statement was extracted. It is empty for a statement about a KE.
- **`grounded_statements.subject_id`.** The column in the statements database that holds the identifier of the KE or KER the statement is about.
- **`created_by`, `curated_by`, `confirmed_by`.** Columns in the assessments database that hold the user identifier of the person who created an authored record (`authored_entities`), curated a catalogue method (`catalogue_method`) or confirmed a method-to-KE link (`method_ke_link`). Other authorship columns of the same kind exist, for example `deleted_by` and `linked_by`.
- **Reviewer user id.** The user identifier of the voter, stored with each validation in the statements database (column `user_session`).
- **Key owner.** The user identifier under which a saved API key is stored in the secrets file.
- **Erased user id.** The user identifier written to the erasure ledger when an account is deleted.
- **Opaque user id.** A random identifier assigned when an account is created. It contains no name, e-mail address or ORCID iD, and it is the only link between a person and the records they touched. The legend note "copied from the users database" means that the users database holds the original and the other stores hold a copy of the identifier.
- **Reference by identifier.** A record in one file names a record in another file by its identifier, with no foreign-key constraint between files. The legend note "arrow points to the referenced store" means that each grey arrow ends at the store that holds the record being referred to.

## Software

The databases are implemented with DuckDB 2.0.0 [3], pinned to an exact version because the behaviour of an embedded engine differs between releases and the per-thread cursor design of the store was verified against that version. Ponder accesses the three files from one Python process (Python 3.12 or later). The assessment and statement records are validated with Pydantic version 2 models and stored as JSON payload columns next to the identifier columns that the queries and the cross-store references use. The shared token ledger that limits concurrent language-model calls is a separate SQLite file in write-ahead-log mode beside the databases. Password credentials are stored as scrypt hashes [11] (N = 2^14, r = 8, p = 1) with a random salt per user. The saved API keys are encrypted with AES-256-GCM [12] through the cryptography library, with a key derived from the key-encryption key by HKDF-SHA256 [13] and with the user identifier bound to each ciphertext as associated data, so a ciphertext copied to another user fails authentication. The key-encryption key is read from an environment variable or from a key file that the code refuses to accept inside the data folder, and a production installation does not start without it. The secrets file is a JSON document with a version number and a map from user identifier to ciphertext, written atomically with a flush and fsync before replacement, protected by a cross-process lock and restricted to its owner. The erasure ledger is an append-only file of one JSON line per erased user, opened with owner-only permissions and synchronised to disk on each write. The API key that a user supplies for one session stays in the `sessions` table of the users database, encrypted in the same way, and ends with the session. Provider credentials for the installation remain in a separate settings file, encrypted per value. The session cache refuses text whose licence is not on a short list of open licences and limits its size per session, per user and per process. The source code is hosted at github.com/luiz-ladeira/ponder (version 0.3.0.dev0), and a CITATION.cff file records how to cite it, following the software citation principles [14] [GAP 5: add the licence and a code-availability statement before submission].

## Comments

1. CITE: Supports the claim that user records are personal data. Candidate: Regulation (EU) 2016/679 (GDPR), OJ L 119, 4.5.2016, p. 1–88, via EUR-Lex (CELEX 32016R0679). A web search returned only secondary sources, so confirm the article and recital numbers on EUR-Lex before citing at article level.
2. NOTE: Checked against the DuckDB 2.0 documentation on 16 December 2026. The ATTACH page (ref. 6) states that "the system only supports writing to a single attached database in a single transaction" and that "transactions are only atomic within each database file". The Concurrency page (ref. 7) states that in read-write mode one process can read and write. The documentation gives no scope for the `search_path` option, no statement about cursors, and no statement that ATTACH creates a missing file. The per-cursor search path and the refusal to attach a missing file are therefore Ponder behaviours verified by the store's test suite on DuckDB 2.0.0, not documented behaviour.
3. VERIFY: Pseudonymised data stay in scope of the GDPR while additional information allows re-identification (Art. 4(5) defines pseudonymisation, Recital 26 covers the scope). A secondary source agrees, but the primary text was not read. Confirm on EUR-Lex.
4. GAP: The authors and year of the Methods2AOP dataset (ref. 10) come from the repository's seed module and the Zenodo record number, and the record was not re-read. Confirm them before citing. Ref. 2 also needs its edition and year confirmed against the OECD record: the search result identifies a second edition that replaced the 2017 version.
5. GAP: The repository declares its licence as NOASSERTION (all rights reserved) and the version is a development release (0.3.0.dev0). A journal will ask for a licence and a code-availability statement. The settings above are those declared in `pyproject.toml`, `compose.yaml` and the store code, so re-read them at the release you describe. Only the DuckDB version is pinned exactly: the repository sets floors for cryptography (42.0 or later) and Pydantic (2.6 or later) and has no lock file, so the resolved versions cannot be stated.
6. CHOICE: Ref. 3 describes DuckDB as published in 2019, and the text uses version 2.0.0 with the engine documentation (refs. 6 and 7) for version-specific behaviour. Replace them with a later publication if one exists. The venue and citation style are not known, so the reference list uses a provisional numbered format. Figure 1 has an explanatory glossary in place of a long caption, and the glossary can move to a supplementary table if the venue limits length.

## References
1. Ankley GT, Bennett RS, Erickson RJ, Hoff DJ, Hornung MW, Johnson RD, et al. Adverse outcome pathways: a conceptual framework to support ecotoxicology research and risk assessment. Environ Toxicol Chem. 2010;29(3):730–741. doi:10.1002/etc.34. PMID: 20821501.
2. OECD. Users' Handbook supplement to the Guidance Document for developing and assessing Adverse Outcome Pathways. OECD Series on Adverse Outcome Pathways No. 1. Paris: OECD Publishing. doi:10.1787/5jlv1m9d1g32-en.
3. Raasveldt M, Mühleisen H. DuckDB: an embeddable analytical database. In: Proceedings of the 2019 International Conference on Management of Data (SIGMOD '19). New York: ACM; 2019. p. 1981–1984. doi:10.1145/3299869.3320212.
4. Wilkinson MD, Dumontier M, Aalbersberg IJ, Appleton G, Axton M, Baak A, et al. The FAIR Guiding Principles for scientific data management and stewardship. Sci Data. 2016;3:160018. doi:10.1038/sdata.2016.18. PMID: 26978244.
5. Regulation (EU) 2016/679 of the European Parliament and of the Council of 27 April 2016 on the protection of natural persons with regard to the processing of personal data (General Data Protection Regulation). OJ L 119, 4.5.2016, p. 1–88.
6. DuckDB documentation. ATTACH and DETACH statements, version 2.0. https://duckdb.org/docs/2.0/sql/statements/attach.html (accessed 15 December 2026).
7. DuckDB documentation. Concurrency, version 2.0. https://duckdb.org/docs/2.0/connect/concurrency.html (accessed 16 December 2026).
8. Haak LL, Fenner M, Paglione L, Pentz E, Ratner H. ORCID: a system to uniquely identify researchers. Learned Publishing. 2012;25(4):259–264. doi:10.1087/20120404.
9. Lebo T, Sahoo S, McGuinness D, editors. PROV-O: the PROV ontology. W3C Recommendation, 30 April 2013. https://www.w3.org/TR/prov-o/.
10. Karmaus AL, et al. Methods2AOP dataset. Zenodo. doi:10.5281/zenodo.18400991. Licence CC BY 4.0.
11. Percival C, Josefsson S. The scrypt password-based key derivation function. RFC 7914. 2016. doi:10.17487/RFC7914.
12. Dworkin M. Recommendation for block cipher modes of operation: Galois/Counter Mode (GCM) and GMAC. NIST Special Publication 800-38D. 2007. doi:10.6028/NIST.SP.800-38D.
13. Krawczyk H, Eronen P. HMAC-based extract-and-expand key derivation function (HKDF). RFC 5869. 2010. doi:10.17487/RFC5869.
14. Smith AM, Katz DS, Niemeyer KE; FORCE11 Software Citation Working Group. Software citation principles. PeerJ Comput Sci. 2016;2:e86. doi:10.7717/peerj-cs.86.
