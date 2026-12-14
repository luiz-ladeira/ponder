# OD7E-06: the server-side PDF engine goes in the image

**Owner's answer, 2026-12-11: option A.** Delivered as an increment on top of
`ponder_backend_merge.patch.txt`, as `ponder_backend_pdf_engine.patch.txt`
(5 files, +325 / −30). It applies with one `git apply` to a tree that already
has the merge patch; verified against a fresh extraction, and the result is
byte-identical to the tree the figure below was measured on.

---

## 1. The headline finding: there is no image to put it in

The brief said to install the system libraries "in the image in `compose.yaml`
/ the Dockerfile, whichever the repository actually uses. Check which before
writing." I checked. **The repository uses neither.** There is:

* no `Dockerfile` and no `Containerfile`;
* no `build:` stanza in `compose.yaml` — its own header says the image "is built and published by CI on a version tag and is **never built here**", because a host that builds its own image cannot be told which commit it is running, which is the point of pinning `PONDER_VERSION`;
* no image job in `.github/workflows/ci.yml`, which builds only the frontend;
* nothing anywhere in the tree matching `FROM python`, `apt-get install` or `apk add`.

`compose.yaml` only *pulls* `ghcr.io/${PONDER_IMAGE_OWNER}/ponder:${PONDER_VERSION}`.

**I did not invent a Dockerfile.** Choosing a base image, a build strategy, a
runtime user and an entrypoint is NA-28's design work, it was not asked for,
and dropping that surface into the tree while the frontend lane rebases is
exactly the kind of thing that was ruled out of scope. What I did instead:

* declared the Python dependency, which is real and takes effect immediately;
* recorded the system libraries, with the licence each declares, in `SUBPROCESSORS.md`;
* made `pdf.SYSTEM_PACKAGES` and that register mutually binding with a test, so the list cannot rot while it waits for a build to live in.

When the image build lands, the whole of what this decision adds to it is:

```
apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 \
    libharfbuzz0b libffi-dev shared-mime-info fonts-dejavu-core
```

`libharfbuzz0b` is new to the list. The 7D/7E lane left it implicit as a Pango
dependency; HarfBuzz is loaded directly by the renderer (confirmed in the
process map), the owner named it, and naming it stops an image acquiring a
Pango built against a shaper nobody chose.

## 2. What entered the image

### The dependency

`pyproject.toml` gains `weasyprint==70.0` in `[project].dependencies`.

**Pinned exactly**, which is the OD5-03 treatment and deliberate. A renderer is
not a library whose patch releases are invisible: pagination, font fallback and
the page-margin boxes that NA-15's printed checksum rides in have all moved in
a WeasyPrint minor release before, and an export that repaginates between two
installs of "the same" Ponder is a reproducibility defect. 70.0 is the version
that rendered the acceptance PDF measured below.

### The components, with the licence each declares

Full table in `SUBPROCESSORS.md`. Every licence string was **read from the
installed package's own metadata on 2026-12-11**, not recalled: Python
packages through `importlib.metadata` (`License-Expression`, then `License`,
then the trove classifier), system libraries through their conda-forge package
metadata, which carries the upstream project's declared SPDX expression.

**NOASSERTION appears against nothing, because every component declares
something.** Where a package declares only a trove classifier and no SPDX
expression, the register says exactly that rather than promoting it to an
identifier the package does not use.

| | Version | Declared licence |
|---|---|---|
| WeasyPrint | 70.0 | BSD License (trove classifier; no SPDX expression) |
| pydyf | 0.13.0 | BSD License (trove classifier; no SPDX expression) |
| tinyhtml5 | 2.1.0 | MIT License (trove classifier; no SPDX expression) |
| tinycss2 | 1.5.1 | BSD License (trove classifier; no SPDX expression) |
| cssselect2 | 0.10.1 | BSD License (trove classifier; no SPDX expression) |
| fontTools | 4.69.1 | MIT |
| Pyphen | 0.19.0 | **GPL-2.0-or-later OR LGPL-2.1-or-later OR MPL-1.1** |
| Pillow | 13.0.0 | MIT-CMU |
| Pango | 1.58.3 | LGPL-2.1-or-later |
| Cairo | 1.18.6 | LGPL-2.1-only OR MPL-1.1 |
| HarfBuzz | 15.2.0 | MIT |
| GDK-PixBuf | 2.44.8 | LGPL-2.1-or-later |
| GLib | 2.90.2 | LGPL-2.1-or-later |
| fontconfig | 2.18.4 | MIT |
| FreeType | 2.15.0 | **GPL-2.0-only OR FTL** |
| libffi | 3.7.0 | MIT |
| DejaVu core fonts | 2.37 | BSD-3-Clause |
| shared-mime-info | not measured here | **not read; the image build must record it** |

### Two licences flagged for counsel, not decided here

Both are multi-licensed and **somebody has to make the election**. Neither
forces anything on Ponder, and neither blocks the image, but an election made
silently at build time is hard to unwind, and Ponder has chosen no licence of
its own (OD-07, register group A, with counsel).

* **Pyphen** — `GPL-2.0-or-later OR LGPL-2.1-or-later OR MPL-1.1`. Electing LGPL or MPL avoids any reach into Ponder's own code; electing GPL would not. Hyphenation only, arriving as a WeasyPrint dependency.
* **FreeType** — `GPL-2.0-only OR FTL`. The FTL is the option normally elected for distribution in a proprietary or undecided-licence product; it requires crediting FreeType in the documentation.

I have not elected either. They are recorded in `SUBPROCESSORS.md` §3.

### Where it is recorded, and where it is deliberately not

* **`SUBPROCESSORS.md`** — new file, created because the owner named it and it did not exist. It is the register of components that run inside the image. Its scope note says plainly that "subprocessor" is used operationally and **not** in the GDPR Article 28 sense: nothing in the list is a third-party service and nothing sends data off the host. A processor register in the data-protection sense is a separate document for the DPO.
* **`NOTICE`** — gains a comment block pointing at `SUBPROCESSORS.md`, and no component entries. `NOTICE` is generated from `docs/SOURCES.yaml`, which is the **knowledge-source** register (NF-02), and `tests/unit/test_sources_register.py` refuses any name in `NOTICE` that the register does not hold. Adding Pango to a register of AOP-Wiki exports and OECD guidance would be a category error and would have broken that guard. The comment is invisible to the guard, which skips `#` lines.
* **The data dictionary's sibling** — there is none. `docs/DATA_DICTIONARY.md` documents database columns; there is no dependency-level sibling in this repository.

## 3. What changed in `backend/synthesis/pdf.py`

**Detection stays. Expectation is new.** The module now carries
`ENGINE_IS_EXPECTED = True` and every `engine_status()` payload carries
`expected`, so a caller can tell the two states apart:

* **In the image** — `{"available": true, "expected": true, "engine": "weasyprint", "version": "70.0", "cost": …}`. Measured, not asserted: see §4.
* **On a bare checkout** — `available: false`, `expected: true`, plus `reason`, `missing_system_library`, `system_packages`, `cost`, and a new `note` reading that WeasyPrint is a declared dependency of Ponder, that a correctly built image carries it, and that this installation "was not built to specification". A bare developer checkout reaches that path legitimately; a deployment should not.

The two unavailable branches (`ImportError` for a missing wheel, `OSError` for
the Pango/Cairo failure where the wheel imports and the shared library under it
does not) are now one branch. They are the same fault to an operator, and
keeping them separate meant two payloads held identical by hand.

### What the cost note now says

The brief asked this directly. **It changed meaning, and the two underlying
facts did not.** It was a decision aid — what the engine *would* cost, written
while OD7E-06 was open. The decision is taken, so it now states a cost the
image *has* and the obligation that comes with it. It still says the libraries
add roughly 60–90 MB to a slim Debian image and still says they carry CVEs on
their own release cadence, independent of the Python pins — the existing Phase
7D/7E test asserting both halves still passes. What is added:

> The image carries them from OD7E-06. That widens the base image's security
> surface and the widening is now permanent … Rebuilding the image on a
> base-image security update is therefore part of operating Ponder, not an
> occasional task.

HarfBuzz is named in it alongside Pango and Cairo, since it is now explicit in
the package list.

## 4. Tests, and what is measured rather than claimed

Eight tests added to `tests/unit/test_print_and_pdf.py`.

**The engine is installed in this environment, so the in-image assertion is
MEASURED, not declared unmeasured:**

```
weasyprint 70.0
render magic: b'%PDF-'   bytes: 2774
```

* `test_the_pdf_engine_is_a_declared_dependency` — `weasyprint` is in `[project].dependencies`. Parsed with `tomllib`, after the obvious string split proved wrong: the first `]` after `dependencies = [` belongs to `uvicorn[standard]`. That bug made the test fail before it passed, which is its own evidence the test can fail.
* `test_the_engine_pin_is_exact_like_the_other_engine_pin` — the pin uses `==`, and asserts duckdb's OD5-03 exact pin is still there to be consistent with.
* `test_the_engine_is_reported_as_expected_whether_or_not_it_is_present` — `expected` is true on both paths.
* `test_the_system_library_list_and_the_register_agree` — `pdf.SYSTEM_PACKAGES` ⊆ `SUBPROCESSORS.md`. **Mutation-checked**: renaming `libharfbuzz0b` to `libharfbuzzZZZ` in the register turns it red; restoring returns it to green with the file byte-identical.
* `test_the_register_names_a_licence_for_every_component_it_lists` — no blank licence cell.
* `test_the_cost_note_says_the_image_now_carries_the_engine` — the note names OD7E-06 and says the image carries them, and still contains the MB and CVE clauses.
* `test_the_engine_renders_a_pdf_where_it_is_installed` — **ran here**: first bytes are `%PDF-`, length > 500.
* `test_a_real_assessment_page_renders_where_the_engine_is_installed` — the same through `build_aop_page_html`, the actual export path, not a toy document. **Ran here.**

**What is not measured.** No container was built and none could be: there is no
image build in this repository (§1). So the assertion that *the image* carries
the system libraries is unmeasured — what is measured is that an environment
carrying them renders a PDF, which is the same code path the image will take.
The `apt-get` line in §1 is unexecuted.

## 5. The suite

**1623 passed, 59 skipped, 0 failed** — `python -m pytest -q`, Python 3.12.16.

Against the merge figure of **1617 passed, 57 skipped**: +6 passed, +2 skipped.
That accounts exactly, and every test whose status changed is named:

| Test | Before | After | Why |
|---|---|---|---|
| `test_the_engine_status_names_what_is_missing` | passed | **skipped** | Its own guard: "WeasyPrint is installed here; the refusal path is untestable". It was passing because the engine was absent |
| `test_rendering_without_the_engine_refuses_and_names_the_dependency` | passed | **skipped** | Same guard: "WeasyPrint is installed here" |
| 8 new tests | — | 8 passed | §4 |

1617 + 8 new − 2 moved to skipped = 1623. 57 + 2 = 59.

**A consequence worth stating.** The two refusal-path tests and the two render
tests are mutually exclusive by construction: an environment either has the
engine or does not, so one pair always skips. Both halves are covered across
the two environments and **neither half is covered in a single run**. An image
build, when it exists, is the environment where the render pair runs in CI; a
bare developer checkout is where the refusal pair does. Nothing is lost, but
no single CI job proves both.

## 6. Scope

Five files: `pyproject.toml`, `backend/synthesis/pdf.py`, `SUBPROCESSORS.md`
(new), `NOTICE` (a comment block), `tests/unit/test_print_and_pdf.py`. Nothing
under `frontend/` was touched, no other backend module was touched, and
`ponder_backend_merge.patch.txt` is unchanged and not re-emitted.
