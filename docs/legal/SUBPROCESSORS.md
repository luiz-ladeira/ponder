# Ponder: sub-processor and data-flow register

**Version:** 0.1-draft · **Date:** 2026-12-10 · **Status: DRAFT. NOT IN FORCE.**

> Part of the [Terms of Service](TERMS_OF_SERVICE.md) and the
> [Privacy notice](PRIVACY_NOTICE.md). Every transfer mechanism below is **[COUNSEL]** and
> must be confirmed against the recipient's current terms before publication.

This register lists every host outside this instance that Ponder's code contacts, or links
a User to. `tests/unit/test_subprocessor_register.py` fails when the code names an outbound
host that is absent from the table below, so the register cannot silently fall behind the
code.

**Direction** says who makes the request. `server` means the Ponder backend makes the
request and sends data. `browser` means the host appears as a link or an image in the
interface, and nothing is sent beyond what the User's browser sends when they follow it.
`install` means the request happens when Ponder is installed or when a model is first
loaded, and carries no User data.

| Host | Service | Direction | Data sent | Purpose | Region | Transfer mechanism | Terms |
|---|---|---|---|---|---|---|---|
| `api.anthropic.com` | Anthropic Claude | server | Search terms, passages of retrieved publications, the User's prompts, notes and instructions | Draft assessments, extract grounded statements, derive ratings | United States **[COUNSEL]** confirm | **[COUNSEL]** SCCs or an EU endpoint | https://www.anthropic.com/legal/commercial-terms |
| `www.ebi.ac.uk` | Europe PMC REST (EMBL-EBI) | server | Search queries, article identifiers | Find and retrieve open-access full texts | EU (United Kingdom) **[COUNSEL]** | **[COUNSEL]** adequacy decision for the UK | https://www.ebi.ac.uk/about/terms-of-use |
| `europepmc.org` | Europe PMC article pages | browser | Nothing beyond the request for the page | Link to the source article | EU (United Kingdom) | **[COUNSEL]** | https://europepmc.org/Help |
| `eutils.ncbi.nlm.nih.gov` | NCBI E-utilities (taxonomy, publication coverage, and NCBI PMC as the second full-text source) | server | Taxonomy and publication queries, and the PMCID of an article when Europe PMC cannot serve it (article identifiers only, never User data); the NCBI API key and a contact email address only where the instance administrator has set them | Resolve taxonomy terms and publication coverage; download open-access full text from NCBI PMC when Europe PMC is not responding | United States | **[COUNSEL]** | https://www.ncbi.nlm.nih.gov/home/about/policies/ |
| `www.ncbi.nlm.nih.gov` | NCBI web pages | browser, server | Taxonomy lookups; links shown to the User | Taxonomy resolution, source links | United States | **[COUNSEL]** | https://www.ncbi.nlm.nih.gov/home/about/policies/ |
| `pubmed.ncbi.nlm.nih.gov` | PubMed article pages | browser | Nothing beyond the request for the page | Link to the source article | United States | **[COUNSEL]** | https://www.ncbi.nlm.nih.gov/home/about/policies/ |
| `doi.org` | DOI resolver | browser | Nothing beyond the request for the page | Link to the source article | International | **[COUNSEL]** | https://www.doi.org/the-identifier/resources/factsheets/ |
| `aopwiki.org` | AOP-Wiki public JSON endpoints and pages | server, browser | Entity identifiers | Read Key Event, Key Event Relationship and AOP structure; link to the source page | **[COUNSEL]** confirm | **[COUNSEL]** | https://aopwiki.org/info_pages/5 |
| `www.aopkb.org` | AOP Knowledge Base | browser | Nothing beyond the request for the page | Reference link, XML namespace identifier | **[COUNSEL]** | **[COUNSEL]** | https://aopkb.oecd.org/ |
| `aopwiki.cloud.vhp4safety.nl` | VHP4Safety AOP-Wiki mirror service | server | Entity identifiers | Alternative source for AOP-Wiki JSON | Netherlands (EU) | Not applicable, EU | **[COUNSEL]** confirm the service's terms |
| `www.oecd.org` | OECD web pages | browser | Nothing beyond the request for the page | Reference link to Handbook and guidance documents | International | Not applicable | https://www.oecd.org/termsandconditions/ |
| `huggingface.co` | Hugging Face model hub | install | Nothing about any User | Download the sentence-transformers embedding model on first use | United States | Not applicable, no personal data | https://huggingface.co/terms-of-service |
| `orcid.org` | ORCID, sign-in and public record pages | browser, server | The authorisation request and the User's ORCID iD and name as ORCID returns them; the authorisation code and the client credentials on the token exchange | Sign a User in against their ORCID iD, and link out to the public record of an iD already on the account | International | **[COUNSEL]** | https://info.orcid.org/document/orcid-terms-of-use/ |
| `sandbox.orcid.org` | ORCID member sandbox | browser, server | The same exchange as the row above, against test accounts | The sign-in flow when the installation is registered against ORCID's sandbox rather than production | International | **[COUNSEL]** | https://info.orcid.org/document/orcid-terms-of-use/ |
| `aopwiki.rdf.bigcat-bioinformatics.org` | AOPWikiRDF SPARQL endpoint (BiGCaT, Maastricht University) | server | SPARQL queries carrying entity identifiers | Read AOP-Wiki as RDF, including the ontology cross-references the JSON feeds do not carry | Netherlands (EU) | Not applicable, EU | **[COUNSEL]** confirm the service's terms |
| `github.com` | GitHub | browser | Nothing beyond the request for the page | Link to the repository and to version information | United States | **[COUNSEL]** | https://docs.github.com/site-policy |
| `platform.claude.com` | Anthropic console | browser | Nothing beyond the request for the page | Link shown in the setup wizard, where a User obtains their own API key | United States | Not applicable | https://www.anthropic.com/legal/consumer-terms |
| `claude.ai` | Anthropic product page | browser | Nothing beyond the request for the page | Link in the About panel | United States | Not applicable | https://www.anthropic.com/legal/consumer-terms |
| `www.biomech.ulg.ac.be` | University of Liège, Biomechanics Research Unit | browser | Nothing beyond the request for the page | Partner logo link on the landing page | Belgium (EU) | Not applicable, EU | Institutional site |
| `www.giga.uliege.be` | University of Liège, GIGA Institute | browser | Nothing beyond the request for the page | Partner logo link on the landing page | Belgium (EU) | Not applicable, EU | Institutional site |
| `www.uliege.be` | University of Liège | browser | Nothing beyond the request for the page | Partner logo link on the landing page | Belgium (EU) | Not applicable, EU | Institutional site |
| `www.w3.org` | W3C | none | Nothing | XML and SVG namespace identifier in markup. No request is made. | Not applicable | Not applicable | Not applicable |

## Recipients that are not yet reachable

These are named so the register does not have to be rediscovered when the adapters land.
Nothing is sent to them by this version.

| Host | Service | Status |
|---|---|---|
| Google Gemini endpoints | LLM provider | Adapter planned after the first release (NL- tasks). Not called by this version. |
| OpenAI endpoints | LLM provider | Adapter planned after the first release (NL- tasks). Not called by this version. |
| *(none)* | | ORCID sign-in has now shipped and is listed above with its endpoints. |

## Named in the code, and not recipients

Every host below appears in a URL in the source and **receives nothing**. They are identifier
namespaces, licence links, vocabulary prefixes and configuration examples. They are listed because
`test_subprocessor_register.py` scans for a URL rather than for a request, and because a reader of
this register should be able to see that each one was examined and dismissed, not overlooked.

| Host | Where | What it is | Is a request made? |
|---|---|---|---|
| `aopkb.org` | `backend/export/jsonld.py` | The AOP ontology namespace IRI, `http://aopkb.org/aop_ontology#`, written into exported JSON-LD | No. The IRI is a name, not an address Ponder opens. |
| `purl.obolibrary.org` | `backend/ontology/curies.py`, `backend/sources/aopwikirdf.py` | The OBO Foundry IRI prefix a CURIE such as `GO:0008283` expands to | No |
| `data.europa.eu` | `backend/catalogue/sop_refs.py` | The persistent id of the JRC dataset that holds the DB-ALM protocols, stored as text beside a DB-ALM number | No. Ponder stores the id; it does not open it. |
| `purl.org` | `backend/export/jsonld.py`, `backend/synthesis/export_bundle.py` | The Dublin Core terms namespace in the JSON-LD context | No |
| `schema.org` | `backend/export/jsonld.py` | The schema.org term prefix in the JSON-LD context | No |
| `id.nlm.nih.gov` | `backend/ontology/curies.py`, `backend/export/jsonld.py` | The MeSH IRI prefix a `MESH:` CURIE expands to | No |
| `identifiers.org` | `backend/ontology/curies.py`, `backend/export/identifiers_org.py`, `backend/export/catalogue_export.py` | The identifiers.org IRI form Ponder *writes* for an exported entity, so a third party can resolve it later | No. Ponder constructs the IRI; it does not resolve it. |
| `creativecommons.org` | `backend/export/attribution.py`, `backend/synthesis/export_bundle.py` | The CC BY-SA 4.0 licence URL printed in the attribution block of an export | No. It is a link in generated text. |
| `w3id.org` | `backend/export/catalogue_export.py` | The RO-Crate 1.1 context and specification IRIs written into an exported crate | No. Both are names inside the crate's metadata. |
| `schemas.openxmlformats.org` | `scripts/convert_methods2aop_seed.py` | The SpreadsheetML XML namespace, used to read element names out of an `.xlsx` file already on disk | No |
| `ponder.example.org` | `backend/export/jsonld.py`, `backend/export/shapes.py`, `backend/export/catalogue_export.py` | Ponder's own placeholder namespace for the vocabulary and SHACL shapes it emits | No. It resolves to nothing and is replaced when the instance has a published base IRI. |
| `ponder.uliege.be` | `backend/api/app.py` | An example value in the error message that tells an operator how to set `PONDER_ALLOWED_ORIGINS` | No |
| `ponder.example.com.attacker.test` | `backend/api/app.py` | A hostname inside a comment, showing what a suffix-matching origin rule would wrongly admit. It is the counter-example the exact-match rule exists to exclude. | No. Naming it here does not make it a recipient; it is documented so the scan's hit on it is accounted for. |

## Hosting

**[COUNSEL]** Name the hosting provider of this instance, the country the server sits in,
and the data-processing agreement in force with that provider. The deployment target is a
university virtual machine, and the entry cannot be completed before the Operator is named
(OD-24).
