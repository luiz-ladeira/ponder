# Draft: the README that ships inside a submission-proposal export

**Status: draft text for NA-22. Not wired to any export.** The ZIP builders
(`backend/synthesis/aopwiki_page.py`, `backend/synthesis/aop_page.py`) do not read this
file. Adding it to the bundle is a behaviour change and belongs to the task that renames
the routes to `proposal.zip` and `proposal.html`.

---

## What this file is

You are reading an export produced by Ponder, an independent third-party tool for
AI-assisted weight-of-evidence assessment of Adverse Outcome Pathways.

**This is a proposal for a person to review and submit. It is not a submission, and it is
not an AOP-Wiki page.** Ponder has no write access to AOP-Wiki and never contacts it to
deposit anything.

Ponder is not part of AOP-Wiki, of the AOP Knowledge Base or of the OECD. Nothing in this
bundle has authoritative status, and no part of it has been reviewed or endorsed by any
of those bodies.

## What is in the bundle

| Path | What it holds |
|---|---|
| `proposal.htm` | The assessment, laid out for reading and printing. |
| `proposal_files/` | The stylesheet and images the page needs. Nothing is fetched from the network. |
| `proposal.xml` | The same content in AOP-Wiki XML, with a `vendor-specific` block carrying `status="proposal"` and a per-field origin map. |
| `origins.csv` | One row per field: the field, where its value came from, the AOP-Wiki snapshot release where it came from a snapshot, and the time it was read. |
| `README.md` | This file. |

## Where each value came from

Every field carries an origin. A field read from AOP-Wiki names the snapshot release it was
read from and keeps its CC BY-SA 4.0 licence and its attribution. A field drafted by the
language model names the model and the run. A field edited by a person names that person.
Read `origins.csv` before relying on any value.

Three fields are deliberately empty, because inventing them would misattribute the work:
`authors`, `point-of-contact` and `wiki-license`. Complete them yourself before submitting.

## Submitting this proposal

1. Read the whole proposal and check every statement against the source it cites. The
   assessment was drafted by a language model and can be wrong.
2. Complete `authors`, `point-of-contact` and `wiki-license`.
3. Sign in to AOP-Wiki and create or edit the entry through the wiki's own author
   interface, at https://aopwiki.org.
4. Transfer the content yourself. There is no import path from this bundle into AOP-Wiki,
   and this bundle is not a file AOP-Wiki accepts.
5. Follow AOP-Wiki's own guidance on authorship, status and review. Ponder's internal
   states, such as "checked in Ponder", carry no meaning there.

## Licence

Content derived from AOP-Wiki stays under CC BY-SA 4.0, is attributed to AOP-Wiki, carries
a link to the licence and carries the list of changes in `origins.csv`. An export of an
AOP sourced from AOP-Wiki is distributed under CC BY-SA 4.0 and is never marked all rights
reserved. Exports of Key Events and Key Event Relationships are CC BY-SA 4.0. The licence
of user-authored content is stated in the file itself.

Ponder, the software, is all rights reserved and is not distributed with this bundle.
