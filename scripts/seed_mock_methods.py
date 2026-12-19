"""Add, or remove, MOCK rows in the methods catalogue so the Methods tab can be checked by eye.

    python scripts/seed_mock_methods.py apply  --db-dir DIR              # dry run: lists what would be written
    python scripts/seed_mock_methods.py apply  --db-dir DIR --apply      # write
    python scripts/seed_mock_methods.py remove --db-dir DIR              # dry run: counts the mock rows
    python scripts/seed_mock_methods.py remove --db-dir DIR --apply      # delete exactly the mock rows

``DIR`` holds ``assessments.duckdb`` (and its siblings). Stop the server first: DuckDB
allows one writer. Take a backup first (``scripts/backup_set.py``). Nothing is written
without ``--apply``, and both commands are safe to run twice.

The mock content is fictional and says so in every row. It is three key events at
different biological levels (ids 9900001 to 9900003, a range AOP-Wiki does not use),
each with two or three methods, one method reused across two key events. Every mock
row is found again by a marker: ids that start with ``mock-`` (methods, sources, test
systems, evaluation stubs) and the key-event ids above. No AOP-Wiki text is used.

Each key event gets a small key-event evaluation stub placed in a project, because the
catalogue lists a key event only once a project has assessed it, and takes its title
and level from that record. Without ``--project-id`` the stubs go into the reserved
project ``mock-project``, which only a platform administrator sees; with
``--project-id`` they go into that real project and its members see the mock rows too.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

MARK = "mock-"
MOCK_PROJECT = "mock-project"
CURATOR = "mock-curator"
SOURCE_ID = {"guideline": "mock-source-guideline", "paper": "mock-source-dataset"}

#: Key events: (id, title, biological level).
KES = (
    ("9900001", "MOCK: Reduced abundance of a placeholder receptor protein", "Molecular"),
    ("9900002", "MOCK: Loss of viability in a placeholder cell population", "Cellular"),
    ("9900003", "MOCK: Altered structure of a placeholder organ", "Organ"),
)

_NOTE = "MOCK DATA, fictional, for layout review only. "

#: Methods. ``validated`` rows carry a (fictional) test guideline and a curator;
#: ``research`` rows are proposed and unchecked. ``links`` is a list of
#: (ke_id, polarity, relevance, status, direction, proxy).
METHODS = (
    {"id": "mock-method-01", "kind": "assay", "validated": True,
     "title": "MOCK: Receptor ELISA (sandwich format)",
     "description": _NOTE + "Sandwich immunoassay for the placeholder receptor in cell lysate.",
     "lod": "0.4 ng/mL", "loq": "1.2 ng/mL",
     "controls": "Vehicle control, a recombinant standard curve in every plate, a blank well.",
     "validation": "oecd_tg",
     "study_type": "in vitro", "detection": "colorimetric immunoassay", "instrument": "plate reader",
     "endpoint": "Receptor protein concentration in lysate", "guideline": "MOCK-TG-9001 (fictional)",
     "system": ("MOCK human cell line, adherent culture", "Homo sapiens", "monolayer"),
     "links": (("9900001", "supports", "direct", "confirmed", "decreased", False),)},
    {"id": "mock-method-02", "kind": "assay", "validated": False,
     "title": "MOCK: Receptor western blot, semi-quantitative",
     "description": _NOTE + "Immunoblot of the placeholder receptor, normalised to a loading "
     "control band. Research-grade, no guideline.",
     "lod": "About 5 ng of total protein per lane", "loq": "Not set (semi-quantitative)",
     "controls": "Loading control band; a knock-down lysate as negative control.",
     "validation": "single_use",
     "study_type": "in vitro", "detection": "chemiluminescence immunoblot", "instrument": "gel imager",
     "endpoint": "Relative receptor band intensity", "guideline": "",
     "system": ("MOCK rat primary cells", "Rattus norvegicus", "suspension"),
     "links": (("9900001", "supports", "indirect", "proposed", "decreased", True),)},
    {"id": "mock-method-03", "kind": "sequencing", "validated": False,
     "title": "MOCK: Receptor transcript panel by targeted sequencing",
     "description": _NOTE + "Targeted RNA sequencing of the placeholder receptor transcript. "
     "Research-grade.",
     "lod": "2 reads per million", "loq": "10 reads per million",
     "controls": "Spike-in transcripts and a no-template control.",
     "validation": "single_use",
     "study_type": "in vitro", "detection": "targeted RNA sequencing", "instrument": "short-read sequencer",
     "endpoint": "Receptor transcript abundance", "guideline": "",
     "system": ("MOCK human cell line, adherent culture", "Homo sapiens", "monolayer"),
     "links": (("9900001", "null", "indirect", "proposed", "no change", True),)},
    {"id": "mock-method-04", "kind": "assay", "validated": True,
     "title": "MOCK: Resazurin reduction viability assay",
     "description": _NOTE + "Fluorescent readout of metabolic activity as a measure of cell "
     "viability.",
     "lod": "150 cells per well", "loq": "400 cells per well",
     "controls": "Untreated, vehicle and a cytotoxic positive control on every plate.",
     "validation": "oecd_tg",
     "study_type": "in vitro", "detection": "fluorescence", "instrument": "plate reader",
     "endpoint": "Fraction of viable cells relative to vehicle", "guideline": "MOCK-TG-9002 (fictional)",
     "system": ("MOCK human cell line, 96-well plate", "Homo sapiens", "monolayer"),
     "links": (("9900002", "supports", "direct", "confirmed", "decreased", False),
               ("9900003", "supports", "indirect", "proposed", "decreased", True))},
    {"id": "mock-method-05", "kind": "imaging", "validated": False,
     "title": "MOCK: Live and dead staining by high-content imaging",
     "description": _NOTE + "Two-colour live and dead stain read by automated microscopy. "
     "Research-grade.",
     "lod": "50 cells per field", "loq": "120 cells per field",
     "controls": "Vehicle, a permeabilised dead-cell control and an unstained control.",
     "validation": "single_use",
     "study_type": "in vitro", "detection": "automated fluorescence microscopy",
     "instrument": "high-content imager",
     "endpoint": "Count of dead cells per field", "guideline": "",
     "system": ("MOCK mouse cell line, glass-bottom plate", "Mus musculus", "monolayer"),
     "links": (("9900002", "supports", "direct", "proposed", "increased", False),)},
    {"id": "mock-method-06", "kind": "assay", "validated": False,
     "title": "MOCK: Membrane integrity leakage assay",
     "description": _NOTE + "Release of an intracellular enzyme into the medium. Research-grade; "
     "one study found no leakage at the tested exposure.",
     "lod": "3 percent of total enzyme activity", "loq": "8 percent of total enzyme activity",
     "controls": "Medium blank, lysed-cell maximum and vehicle.",
     "validation": "single_use",
     "study_type": "in vitro", "detection": "colorimetric enzyme activity", "instrument": "plate reader",
     "endpoint": "Enzyme activity in the medium", "guideline": "",
     "system": ("MOCK human cell line, 96-well plate", "Homo sapiens", "monolayer"),
     "links": (("9900002", "null", "indirect", "proposed", "no change", True),)},
    {"id": "mock-method-07", "kind": "imaging", "validated": True,
     "title": "MOCK: Histopathology scoring of organ sections",
     "description": _NOTE + "Haematoxylin and eosin sections of the placeholder organ, scored "
     "on a four-point scale by two blinded readers.",
     "lod": "One affected structure per section", "loq": "Not applicable (ordinal score)",
     "controls": "Vehicle-treated animals and a known-injury reference slide.",
     "validation": "oecd_tg",
     "study_type": "in vivo", "detection": "light microscopy of stained sections",
     "instrument": "slide scanner",
     "endpoint": "Ordinal lesion score of the organ", "guideline": "MOCK-TG-9003 (fictional)",
     "system": ("MOCK rat, 28-day repeated exposure", "Rattus norvegicus", "oral gavage"),
     "links": (("9900003", "supports", "direct", "confirmed", "pathological", False),)},
    {"id": "mock-method-08", "kind": "other", "validated": False,
     "title": "MOCK: Serum organ-injury marker panel",
     "description": _NOTE + "Circulating markers of injury to the placeholder organ, measured "
     "in serum. Research-grade.",
     "lod": "0.8 U/L", "loq": "2.5 U/L",
     "controls": "A pooled reference serum and a spiked recovery sample.",
     "validation": "single_use",
     "study_type": "in vivo", "detection": "clinical chemistry analyser", "instrument": "chemistry analyser",
     "endpoint": "Serum marker activity", "guideline": "",
     "system": ("MOCK mouse, 14-day exposure", "Mus musculus", "dietary"),
     "links": (("9900003", "contradicts", "indirect", "proposed", "no change", True),)},
)


#: The newer catalogue fields, for a few methods (fictional values). ``plain`` go through the
#: EMOD writer; ``quoted`` carry a placeholder quote, as an extraction would leave them.
EXTRA = {
    "mock-method-01": {
        "plain": {"lod_unit": "ng/mL", "loq_unit": "ng/mL", "uloq": "200", "uloq_unit": "ng/mL",
                  "readout_unit": "ng/mL", "readout_scale": "ratio", "readout_basis": "absolute",
                  "lod_basis": "determined_here", "loq_basis": "determined_here",
                  "uloq_basis": "manufacturer_stated", "tg_number": "9001", "tg_version": "2020",
                  "method_type": "immunoassay", "complexity_level": "routine",
                  "assay_term_id": "OBI:0000000", "assay_term_label": "MOCK assay term",
                  "extraction_version": 1},
        "quoted": {"saturation_note": "Signal falls again above 500 ng/mL (high-dose hook).",
                   "precision_intra_assay": "Intra-assay CV 6% (n = 12 wells)",
                   "precision_inter_assay": "Inter-assay CV 11% (n = 5 plates)",
                   "interference_note": "Haemolysed samples read high.",
                   "applicability_domain": "Mammalian cell lysate, not whole tissue.",
                   "demonstrated_taxon": "Homo sapiens"},
        "sop": "https://ponder.example.org/mock-sop-receptor-elisa"},
    "mock-method-04": {
        "plain": {"lod_unit": "{cells}/well", "loq_unit": "{cells}/well", "readout_unit": "%",
                  "readout_scale": "ratio", "readout_basis": "relative_to_control",
                  "readout_basis_note": "per cent of vehicle", "lod_basis": "cited_from_source",
                  "tg_number": "9002", "gd_number": "211", "extraction_version": 1},
        "quoted": {"interference_note": "Reducing compounds can convert the dye without cells.",
                   "window_of_sensitivity": "Reliable after 24 h exposure or longer."}},
    "mock-method-07": {
        "plain": {"readout_scale": "ordinal", "readout_basis": "absolute", "extraction_version": 1,
                  "tg_number": "9003"},
        "quoted": {"applicability_domain": "Rodent organ sections; not validated for other taxa.",
                   "demonstrated_taxon": "Rattus norvegicus"}},
}

_SOURCES = (
    {"id": SOURCE_ID["guideline"], "kind": "guideline",
     "title": "MOCK test guideline collection (fictional)", "licence": "CC-BY-4.0",
     "licence_source": "mock", "version": "mock",
     "attribution": "MOCK DATA: a fictional guideline source, not a real publication."},
    {"id": SOURCE_ID["paper"], "kind": "dataset",
     "title": "MOCK research dataset (fictional)", "licence": "CC-BY-4.0",
     "licence_source": "mock", "version": "mock",
     "attribution": "MOCK DATA: a fictional research source, not a real publication."},
)

_MOCK_TABLE_IDS = (
    ("method_ke_link", "method_id"), ("catalogue_method_ref", "method_id"),
    ("catalogue_test_system", "method_id"), ("catalogue_method", "id"),
    ("source_record", "id"), ("catalogue_provenance", "entity_id"),
)


def plan() -> list[str]:
    lines = [f"key event {k} ({lvl}): {t}" for k, t, lvl in KES]
    for meth in METHODS:
        kes = ", ".join(l[0] for l in meth["links"])
        state = "validated" if meth["validated"] else "research-grade"
        lines.append(f"method {meth['id']} [{state}] -> KE {kes}: {meth['title']}")
    return lines


def apply_mock(conn, *, project_id: str = MOCK_PROJECT) -> dict:
    """Write the mock rows through the catalogue's own writers. Idempotent."""
    from backend.catalogue import methods as m
    from backend.catalogue.sources import register_source
    from backend.catalogue.store import add_method

    remove_mock(conn)   # a second run replaces the rows instead of doubling them
    now = datetime.now(timezone.utc)
    for ke_id, title, level in KES:
        payload = {"structure": {"title": title, "biological_organization_level": level}}
        eid = f"{MARK}ke-{ke_id}"
        conn.execute(
            "INSERT INTO ke_evaluations (id, ke_id, version, snapshot_ver, complete, payload, "
            "created_at) VALUES (?,?,?,?,?,?,?)",
            [eid, ke_id, 1, "mock", True, json.dumps(payload), now])
        conn.execute(
            "INSERT OR REPLACE INTO project_items (project_id, item_kind, item_id, added_at, "
            "added_by) VALUES (?,?,?,?,?)", [project_id, "ke_eval", eid, now, CURATOR])
    for src in _SOURCES:
        register_source(conn, src)
    for meth in METHODS:
        src = SOURCE_ID["guideline" if meth["validated"] else "paper"]
        row = add_method(conn, {
            "id": meth["id"], "title": meth["title"], "description": meth["description"],
            "method_kind": meth["kind"], "endpoint": meth["endpoint"],
            "test_system": meth["system"][0],
            "quote": _NOTE + "Placeholder methods paragraph.", "paragraph_id": "mock-p1",
            "source_id": src})
        fields = {"study_type": meth["study_type"], "detection_technology": meth["detection"],
                  "instrument": meth["instrument"],
                  "classification": ("validated by test guideline" if meth["validated"]
                                     else "research-grade"),
                  "limit_of_detection": meth["lod"], "limit_of_quantification": meth["loq"],
                  "controls": meth["controls"], "validation_state": meth["validation"],
                  "endpoint_free_text": meth["endpoint"], "endpoint_is_free_text": True,
                  "test_guideline": meth["guideline"],
                  "authority": "ponder_curated" if meth["validated"] else "ponder_proposed",
                  "_agent": CURATOR}
        extra = EXTRA.get(meth["id"], {})
        fields.update(extra.get("plain", {}))
        if "extraction_version" not in fields:
            fields["extraction_version"] = 1
        m.set_emod_fields(conn, row["id"], fields)
        for name, text in extra.get("quoted", {}).items():
            m.set_quoted_field(conn, row["id"], name, text, quote=_NOTE + text,
                               paragraph_id="mock-p1")
        if extra.get("sop"):
            from backend.catalogue import sop_refs
            sop_refs.set_sop(conn, row["id"], extra["sop"])
        if meth["validated"]:
            conn.execute("UPDATE catalogue_method SET curated_by=?, share_state='approved' "
                         "WHERE id=?", [CURATOR, row["id"]])
        label, taxon, mode = meth["system"]
        m.add_test_system(conn, row["id"], {
            "id": f"{MARK}ts-{meth['id'][len(MARK):]}", "label": label,
            "taxon_text": taxon, "taxon_label": taxon, "culture_mode": mode})
        m.add_method_ref(conn, row["id"], src,
                         role="test_guideline" if meth["validated"] else "data_source",
                         locator="mock section 1")
        for ke_id, polarity, relevance, status, direction, proxy in meth["links"]:
            m.record_observation(
                conn, row["id"], ke_id, polarity=polarity, direction=direction,
                relevance=relevance, proxy_for_effect=proxy, source_id=src,
                quote=_NOTE, paragraph_id="mock-p1", linked_by=CURATOR)
            if status == "confirmed":
                m.confirm_observation(conn, row["id"], ke_id, confirmer_id=CURATOR)
    return counts(conn)


def remove_mock(conn) -> dict:
    """Delete exactly the rows apply_mock wrote, found by the ``mock-`` marker."""
    ke_ids = [k for k, _t, _l in KES]
    marks = ",".join("?" for _ in ke_ids)
    for table, col in _MOCK_TABLE_IDS:
        if _has(conn, table):
            conn.execute(f"DELETE FROM {table} WHERE {col} LIKE '{MARK}%'")
    if _has(conn, "method_ke_link"):
        conn.execute(f"DELETE FROM method_ke_link WHERE ke_id IN ({marks})", ke_ids)
    if _has(conn, "ke_evaluations"):
        conn.execute(f"DELETE FROM project_items WHERE item_kind='ke_eval' "
                     f"AND item_id LIKE '{MARK}%'")
        conn.execute(f"DELETE FROM ke_evaluations WHERE id LIKE '{MARK}%'")
    return counts(conn)


def _has(conn, table: str) -> bool:
    return bool(conn.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_name=?", [table]).fetchone())


def counts(conn) -> dict:
    """How many mock rows each table holds."""
    out = {}
    for table, col in _MOCK_TABLE_IDS + (("ke_evaluations", "id"), ("project_items", "item_id")):
        out[table] = (conn.execute(
            f"SELECT COUNT(*) FROM {table} WHERE {col} LIKE '{MARK}%'").fetchone()[0]
            if _has(conn, table) else 0)
    out["links_to_mock_kes"] = (conn.execute(
        "SELECT COUNT(*) FROM method_ke_link WHERE ke_id IN (?,?,?)",
        [k for k, _t, _l in KES]).fetchone()[0] if _has(conn, "method_ke_link") else 0)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("apply", "remove"))
    ap.add_argument("--db-dir", required=True,
                    help="directory holding assessments.duckdb")
    ap.add_argument("--project-id", default=MOCK_PROJECT,
                    help="project that holds the key-event stubs (default: the reserved "
                         "mock project, seen by a platform administrator only)")
    ap.add_argument("--apply", action="store_true",
                    help="write the changes (the default is a dry run)")
    args = ap.parse_args(argv)
    path = Path(args.db_dir) / "assessments.duckdb"
    if not path.exists():
        print(f"No database at {path}")
        return 2
    if not args.apply:
        print("DRY RUN (nothing written)")
        if args.command == "apply":
            print("\n".join(plan()))
        else:
            import duckdb
            conn = duckdb.connect(str(path), read_only=True)
            try:
                print(json.dumps(counts(conn), indent=2))
            finally:
                conn.close()
        return 0
    from backend.store.db import CausalityStore
    store = CausalityStore(str(path))
    try:
        result = (apply_mock(store.conn, project_id=args.project_id)
                  if args.command == "apply" else remove_mock(store.conn))
    finally:
        store.close()
    print("APPLIED" if args.command == "apply" else "REMOVED")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
