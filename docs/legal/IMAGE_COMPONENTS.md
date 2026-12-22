# IMAGE_COMPONENTS.md

Components that enter the Ponder **image** and run inside it, with the licence
each one declares. Created 2026-12-11 for owner decision **OD7E-06**, answered
**A: the server-side PDF engine goes in the image.**

This file is not a licence grant and says nothing about Ponder's own terms,
which remain all rights reserved. It records what a deployed image contains so
that the obligation each component carries can be seen in one place.

Scope note. "Subprocessor" is used here in the operational sense — software
that processes data inside the image — and not in the GDPR Article 28 sense.
No component below is a third-party *service*: nothing here sends data off the
host. If a processor register in the data-protection sense is wanted, that is
a separate document and belongs with the DPO (register group E).

**Provenance of every licence string below.** Read from the installed package's
own metadata on 2026-12-11, not from recollection: Python packages via
`importlib.metadata` (`License-Expression`, falling back to `License`, falling
back to the trove classifier), system libraries via their conda-forge package
metadata, which carries the upstream project's declared SPDX expression. Where
a package declares only a trove classifier and no SPDX expression, that is
stated rather than being resolved into an identifier the package does not use.
No licence here is inferred, and **NOASSERTION** appears against nothing,
because every component does declare something.

---

## 1. The PDF engine and its Python dependencies

Installed by `pip` from the pin in `pyproject.toml` (`weasyprint==70.0`, pinned
exactly for the reason OD5-03 pins duckdb exactly). Versions are those measured
in the environment that rendered the acceptance PDF.

| Component | Version | Declared licence | Role |
|---|---|---|---|
| WeasyPrint | 70.0 | BSD License (trove classifier; no SPDX expression declared) | The renderer. `backend/synthesis/pdf.py` calls it |
| pydyf | 0.13.0 | BSD License (trove classifier; no SPDX expression declared) | PDF writer underneath WeasyPrint |
| tinyhtml5 | 2.1.0 | MIT License (trove classifier; no SPDX expression declared) | HTML5 parser |
| tinycss2 | 1.5.1 | BSD License (trove classifier; no SPDX expression declared) | CSS parser |
| cssselect2 | 0.10.1 | BSD License (trove classifier; no SPDX expression declared) | CSS selector matching |
| fontTools | 4.69.1 | MIT | Font subsetting for embedded fonts |
| Pyphen | 0.19.0 | **GPL-2.0-or-later OR LGPL-2.1-or-later OR MPL-1.1** | Hyphenation. See §3 |
| Pillow | 13.0.0 | MIT-CMU | Raster images in the rendered page |

## 2. System libraries the image must carry

WeasyPrint's wheel is pure Python; its renderer is not. Without these the
wheel imports and then fails at the shared library, which is why
`backend/synthesis/pdf.py` keeps run-time detection. The package names are
Debian-family, and are the same list as `pdf.SYSTEM_PACKAGES`; a test asserts
this table and that tuple agree, so the two cannot drift.

| Component | Version measured | Declared licence | Debian package |
|---|---|---|---|
| Pango | 1.58.3 | LGPL-2.1-or-later | `libpango-1.0-0`, `libpangoft2-1.0-0` |
| Cairo | 1.18.6 | LGPL-2.1-only OR MPL-1.1 | `libcairo2` |
| HarfBuzz | 15.2.0 | MIT | `libharfbuzz0b` |
| GDK-PixBuf | 2.44.8 | LGPL-2.1-or-later | `libgdk-pixbuf-2.0-0` |
| libffi | 3.7.0 | MIT | `libffi-dev` |
| DejaVu core fonts | 2.37 | BSD-3-Clause | `fonts-dejavu-core` |
| shared-mime-info | not measured here | not read; the image build must record it | `shared-mime-info` |

Arriving transitively through the four above, recorded because they are in the
image and carry obligations of their own:

| Component | Version measured | Declared licence | Debian package |
|---|---|---|---|
| GLib | 2.90.2 | LGPL-2.1-or-later | `libglib2.0-0` |
| fontconfig | 2.18.4 | MIT | `libfontconfig1` |
| FreeType | 2.15.0 | **GPL-2.0-only OR FTL** | `libfreetype6` |

## 3. Two licences that need counsel's eye, flagged and not decided

Both offer a non-copyleft option, so neither forces a licence on Ponder. Both
are **dual/multi-licensed, and somebody has to make the election**, which is a
decision for counsel under register group A and OD-07, not for this lane.

* **Pyphen** — `GPL-2.0-or-later OR LGPL-2.1-or-later OR MPL-1.1`. Electing LGPL or MPL avoids any reach into Ponder's own code; electing GPL would not. It arrives as a WeasyPrint dependency and is used for hyphenation only.
* **FreeType** — `GPL-2.0-only OR FTL`. The FTL (FreeType Licence, a BSD-style licence with an attribution requirement) is the option normally elected for distribution in a proprietary or undecided-licence product; it requires crediting FreeType in the documentation.

Nothing here blocks the image. Both are flagged because Ponder has chosen no
licence of its own, and an election made silently at build time is the kind of
thing that is hard to unwind later.

## 4. Where the install step must go

**This repository has no image build.** There is no `Dockerfile`, no
`Containerfile`, no `build:` stanza in `compose.yaml` — whose own header states
the image "is built and published by CI on a version tag and is never built
here" — and `.github/workflows/ci.yml` builds only the frontend. Searching the
tree for `FROM python`, `apt-get install` or `apk add` returns nothing.

So the libraries in §2 are declared here and in `pdf.SYSTEM_PACKAGES`, and have
nowhere yet to be installed. When the image build lands it must carry:

```
apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 \
    libharfbuzz0b libffi-dev shared-mime-info fonts-dejavu-core
```

No Dockerfile was invented for this change: choosing a base image, a build
strategy, a runtime user and an entrypoint is NA-28's design work, it was not
asked for, and inventing it would put a large new surface under a lane that is
rebasing. The list above is the whole of what the PDF decision adds to it.
