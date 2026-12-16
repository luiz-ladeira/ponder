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

The comparison is the point, so it happens BEFORE anything in the repository is
touched. Until 2026-12-14 this script converted straight into
``docs/data/methods2aop/`` and only then compared the result with
``MANIFEST.json``, printing "DERIVED FILES DIFFER" after it had already
overwritten the committed, digest-pinned data — the one message you most want
to see before the files change, printed after. It now converts into a temporary
directory, checks both the upstream workbook's sha256 and the three derived
digests against ``MANIFEST.json``, and copies over the committed files only when
both agree. ``--allow-new-upstream`` is how you deliberately take a new version
of the record: it replaces the files on a mismatch and prints the digests to
paste into ``MANIFEST.json``, which this script does not rewrite (the manifest
also carries hand-written fields — creators, attribution, accessed — that no
converter can derive).

Usage::

    python scripts/convert_methods2aop_seed.py Methods2AOP_SUPPLEMENTAL_v2.xlsx
    python scripts/convert_methods2aop_seed.py NEW.xlsx --allow-new-upstream

Exit status is 0 when the derived files match the manifest (or were replaced
under ``--allow-new-upstream``) and 1 on any mismatch that stopped the write,
so ``make seed-refresh`` fails loudly rather than silently re-pinning.

Only the standard library is used: a .xlsx is a zip of XML.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

OUT_DIR = Path(__file__).resolve().parents[1] / "docs" / "data" / "methods2aop"

MANIFEST_PATH = OUT_DIR / "MANIFEST.json"

#: The three files this script produces, in the order the manifest lists them.
DERIVED = ("fields.tsv", "examples.tsv", "ontology_sources.tsv")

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
    for name in DERIVED:
        data = (out_dir / name).read_bytes()
        digests[name] = {"bytes": len(data),
                         "sha256": hashlib.sha256(data).hexdigest()}
    return {"sheets": names, "derived_files": digests,
            "upstream_sha256": hashlib.sha256(xlsx.read_bytes()).hexdigest()}


def main(argv: list[str]) -> int:
    """Convert into a temporary directory, compare, and only then replace.

    The order matters more than it looks. A mismatch here means one of two
    things: the workbook is not the pinned one, or the conversion no longer
    reproduces the committed TSVs. Either way the committed files are the
    evidence you need to diagnose it, so they are not overwritten until the
    comparison has passed.
    """
    flags = {a for a in argv[1:] if a.startswith("--")}
    positional = [a for a in argv[1:] if not a.startswith("--")]
    if len(positional) != 1 or flags - {"--allow-new-upstream"}:
        print(__doc__)
        return 2
    xlsx, allow_new = Path(positional[0]), "--allow-new-upstream" in flags

    manifest = (json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
                if MANIFEST_PATH.exists() else {})

    with tempfile.TemporaryDirectory(prefix="m2a-convert-") as tmp:
        staging = Path(tmp)
        result = convert(xlsx, staging)
        print(json.dumps(result, indent=1))

        problems = []
        want_upstream = (manifest.get("upstream_file") or {}).get("sha256")
        if want_upstream and want_upstream != result["upstream_sha256"]:
            # Computed since the first version of this script and never
            # compared with anything, which made the pinned upstream sha256 a
            # decoration rather than a check.
            problems.append(
                f"UPSTREAM WORKBOOK DIFFERS from MANIFEST.json\n"
                f"  manifest: {want_upstream}\n"
                f"  this one: {result['upstream_sha256']}")
        if manifest.get("derived_files") not in (None, result["derived_files"]):
            problems.append("DERIVED FILES DIFFER from MANIFEST.json")

        if problems:
            print("\n".join(problems))
            if not allow_new:
                print(f"Nothing written. {OUT_DIR} is unchanged. Re-run with "
                      f"--allow-new-upstream if this workbook really is a new "
                      f"version of the record.")
                return 1
            print("--allow-new-upstream given: replacing the derived files. "
                  "Update MANIFEST.json by hand with the digests printed above "
                  "(upstream_file.sha256, upstream_file.bytes, derived_files) "
                  "and record the new version DOI and accessed date.")

        OUT_DIR.mkdir(parents=True, exist_ok=True)
        for name in DERIVED:
            shutil.copyfile(staging / name, OUT_DIR / name)
        print(f"wrote {', '.join(DERIVED)} to {OUT_DIR}")

        if not problems:
            print("derived files match MANIFEST.json"
                  if manifest.get("derived_files")
                  else "no derived_files in MANIFEST.json to compare against")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
