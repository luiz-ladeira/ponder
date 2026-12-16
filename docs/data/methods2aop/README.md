# Methods2AOP Extended Data — third-party data, CC BY 4.0

**This directory is not Ponder's work.** The three TSVs here are a format
conversion of one published dataset, redistributed under CC BY 4.0, and that
licence requires the credit below to travel with the files. It is repeated here,
beside the data, precisely so that it survives someone copying this directory
out of the repository — `NOTICE` and `docs/SOURCES.yaml` do not.

## The record

| | |
|---|---|
| Title | Methods2AOP Extended Data: Supplementary Table of Structured Method Metadata and Ontology Terms |
| Version DOI (what is pinned) | [10.5281/zenodo.18400991](https://doi.org/10.5281/zenodo.18400991) |
| Concept DOI (all versions) | [10.5281/zenodo.17650865](https://doi.org/10.5281/zenodo.17650865) |
| Published | 2026-01-28 |
| Licence | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Accessed | 2026-12-11 |
| Upstream file | `Methods2AOP_SUPPLEMENTAL_v2.xlsx`, 34,777 bytes |
| Upstream sha256 | `4b0c539fa254058824badf065977d652d50e8eedafed43707e16244fccd25f34` |
| Upstream md5 | `5c1afa5562dc2ed0aa156941416e84a3` |

**Creators:** Karmaus, Agnes; Bisson, William; Fostel, Jennifer; Masci, Anna
Maria; Wittwehr, Clemens; Hogberg, Helena.

The accompanying paper is Karmaus *et al.*, *Methods2AOP*, F1000Research
2026;14:1375, v2, [10.12688/f1000research.172881.2](https://doi.org/10.12688/f1000research.172881.2)
(CC BY 4.0). The paper is **not** in this repository and the files here are
not derived from it; see `docs/methods2aop/METHOD_REPORTING_FRAMEWORKS.md` for
what the paper contains that this workbook does not.

**Attribution string** — the one `MANIFEST.json` carries and every export
quotes, reproduced verbatim:

> Methods2AOP Extended Data (Karmaus, Bisson, Fostel, Masci, Wittwehr, Hogberg),
> doi:10.5281/zenodo.18400991, CC BY 4.0. Converted to TSV by Ponder; content
> unchanged.

Pin by the **version** DOI (`…18400991`), never by the concept DOI. The concept
DOI resolves to the latest version, so a v3 of the record would silently change
what a "pinned" reference means; the digests above are of v2 and only v2.

## What is in here, and what was changed

| File | Rows (excl. header) | sha256 (first 8) | From |
|---|---|---|---|
| `fields.tsv` | 58 | `f7200364` | sheet *Suggested Ontologies and Fields* |
| `examples.tsv` | 109 | `b0120d6a` | the four `EXAMPLE_*` sheets (hCLAT, ADRA, EpiSensA, rat ECG) |
| `ontology_sources.tsv` | 15 | `d953dd09` | sheet *Ontology Sources Defined* |
| `MANIFEST.json` | — | — | written by hand; the digests above in full, plus creators and attribution |

CC BY 4.0 requires indicating whether changes were made. **Changes made:
format only.** `scripts/convert_methods2aop_seed.py` reads cell values verbatim
out of the workbook's XML and writes them as TSV; the only transformation is
that a tab, carriage return or newline *inside* a cell becomes a space, so that
one record stays on one line, and surrounding whitespace is stripped. No cell
value, column order or row was otherwise altered, nothing was reworded, and
nothing was added. Column headers are the converter's (the workbook's own header
row is dropped), and the `example` and `study_type` columns of `examples.tsv`
are derived from the sheet names.

Two consequences worth knowing about:

* **Non-breaking spaces survive in the files.** Four published cells contain
  U+00A0 (`PMID:\xa025944145`, `DOI:\xa010.1002/jat.4559` and two
  `Spontaneously Hypertensive (SHR)\xa0rat` strain cells). They are left exactly
  as published here and normalised to ordinary spaces when the seed *reads*
  them (`backend/catalogue/seed_methods2aop._norm`). Normalising in the
  converter would change the bytes, and therefore the digests, of a file whose
  attribution says "content unchanged".
* **Hyperlink targets are lost.** The workbook carries 18 hyperlinks whose URL
  lives in the sheet's relationship part rather than in the cell, so only the
  display text is captured. Checked cell by cell: in 15 of the 18 the display
  text *is* the target URL; in the remaining three it is `DOI:\xa010.1002/jat.4559`,
  `PMID:\xa025944145` and a URL followed by a parenthetical note, each of which
  identifies the same document its target points at. Nothing is therefore
  unresolvable, but a reader of the TSV resolves it rather than clicking it.

Why TSV at all, rather than committing the `.xlsx`: reading `.xlsx` needs
`openpyxl`, which Ponder does not depend on, and a TSV shows up in a diff where
a binary blob does not. The cost — the conversion cannot be reproduced without
re-downloading the workbook — is paid for by the pinned digests above.

## Do not hand-edit the TSVs

Really: not even to fix an obvious typo, and not to add a row. Three things
break at once if you do.

1. `backend/catalogue/seed_methods2aop.seed()` verifies every file in this
   directory against `MANIFEST.json` before it loads anything and raises
   `SeedDigestMismatch` on disagreement. An edited TSV does not seed; it fails.
2. The CC BY attribution Ponder attaches to every exported row says "content
   unchanged". After a hand-edit that sentence is false, and it is false in
   someone else's export.
3. The digests are quoted in the phase-7F audit as evidence that the
   conversion is reproducible. An edit without a re-derivation makes that
   evidence wrong and unfalsifiable at the same time.

A genuine upstream correction is taken by re-running the converter against the
new workbook with `--allow-new-upstream`, then updating `MANIFEST.json`,
`docs/SOURCES.yaml` and `NOTICE` in the same commit. Ponder's own reading of
the table — which fields are indispensable, how a cell maps onto a catalogue
column — belongs in `backend/catalogue/seed_methods2aop.py`, never in these
files.

## Checking and regenerating

```sh
make seed-verify                 # offline: do the files still match MANIFEST.json?
make seed-refresh XLSX=/path/to/Methods2AOP_SUPPLEMENTAL_v2.xlsx
```

`seed-refresh` converts into a temporary directory and replaces the files here
only if the workbook's sha256 and all three derived digests match the manifest;
otherwise it prints what differs and writes nothing. To take a new version of
the record deliberately:

```sh
make seed-refresh XLSX=/path/to/new.xlsx CONVERT_FLAGS=--allow-new-upstream
```

The workbook itself is at
<https://zenodo.org/api/records/18400991/files/Methods2AOP_SUPPLEMENTAL_v2.xlsx/content>.
Verify its sha256 against the table above before converting; the converter does
this too, and refuses.

`tests/unit/test_methods2aop_seed_data.py` is the offline guard on all of the
above and needs no database.
