"""
NF-06: the catalogue as JSON-LD, CSV and an RO-Crate.

Three formats, one graph. The JSON-LD is the record; the CSV is the same rows
flattened for a spreadsheet (OD-13 A: "CSV for tables"); the RO-Crate is the
package that carries both with the licence and the provenance attached, so the
export can be deposited somewhere and still explain itself.

Two rules run through all three:

* **Nothing is exported above its authority.** Rows pass through
  ``backend.catalogue.authority.filter_exportable`` first, so a model-drafted
  row nobody confirmed does not leave the instance (NM-10, NM-06).
* **The licence travels with the content.** A crate with no licence is refused
  at the point of writing, and wiki-derived content carries the BY-SA block
  (NF-08).
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path

from backend.catalogue import authority as auth
from backend.catalogue import field_lists
from backend.catalogue import methods as m
from backend.catalogue import sources as src
from backend.catalogue import units
from backend.catalogue import visibility as vis
from backend.export import attribution as attrib
from backend.export import identifiers_org as idorg
from backend.export import jsonld, shapes

RO_CRATE_CONTEXT = "https://w3id.org/ro/crate/1.1/context"
RO_CRATE_SPEC = "https://w3id.org/ro/crate/1.1"

#: The CSV columns, in the order a reader meets them.
CSV_COLUMNS: tuple[str, ...] = (
    "method_public_id", "method_title", "study_type", "detection_technology",
    "instrument", "endpoint", "test_guideline", "key_event", "key_event_iri",
    "relation", "polarity", "direction", "relevance", "proxy_for_effect",
    "endpoint_relationship", "status", "authority", "source_pmcid", "source_doi", "quote",
)


def _method_node(row: dict) -> dict:
    local_id = row.get("public_id") or row.get("id")
    return {
        "id": f"urn:ponder:method:{local_id}",
        "type": "ponder:Method",
        "identifier": local_id,
        "title": row.get("title") or "",
        "description": row.get("description") or "",
        "detectionTechnology": row.get("detection_technology") or "",
        "endpoint": (row.get("endpoint_free_text") or row.get("endpoint") or ""),
        "testSystem": row.get("test_system") or "",
        "authority": row.get("authority"),
        "quote": row.get("quote") or "",
    }


def _observation_node(row: dict, ke_iri: str) -> dict:
    local_id = row.get("public_id") or row.get("id")
    return {
        "id": f"urn:ponder:observation:{local_id}:{row.get('ke_id') or ''}",
        "type": "ponder:Observation",
        "measures": ke_iri,
        "polarity": row.get("polarity"),
        "relevance": row.get("relevance"),
        "authority": row.get("authority"),
        "wasDerivedFrom": f"urn:ponder:method:{local_id}",
    }


def graph_for_key_event(conn, ke_id: str, *, floor: str = "ponder_proposed",
                        viewer=None) -> list[dict]:
    """The JSON-LD nodes for one key event and the methods ``viewer`` may see that measure it."""
    ke_iri = idorg.iri_for("key_event", ke_id) or f"urn:ponder:key_event:{ke_id}"
    rows = auth.filter_exportable(m.methods_for_ke(conn, ke_id, viewer=viewer), floor=floor)
    graph: list[dict] = [{
        "id": ke_iri,
        "type": "aopo:KeyEvent",
        "identifier": str(ke_id),
        "title": f"Key event {ke_id}",
        "source": "https://identifiers.org/aop.events/" + str(ke_id)
        if idorg.wiki_number(ke_id) else f"urn:ponder:key_event:{ke_id}",
    }]
    for row in rows:
        row = dict(row, ke_id=ke_id)
        graph.append(_method_node(row))
        graph.append(_observation_node(row, ke_iri))
    return graph


def jsonld_export(conn, ke_ids: list[str], *, licence: str, attribution: str = "",
                  floor: str = "ponder_proposed", source: str = "", viewer=None) -> dict:
    graph: list[dict] = []
    for ke_id in ke_ids:
        graph.extend(graph_for_key_event(conn, ke_id, floor=floor, viewer=viewer))
    return jsonld.document(graph, licence=licence, attribution=attribution,
                           generated_at=datetime.now(timezone.utc).isoformat(),
                           source=source)


def csv_export(conn, ke_ids: list[str], *, floor: str = "ponder_proposed", viewer=None) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(CSV_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for ke_id in ke_ids:
        for row in auth.filter_exportable(m.methods_for_ke(conn, ke_id, viewer=viewer), floor=floor):
            writer.writerow({
                "method_public_id": row.get("public_id"),
                "method_title": row.get("title"),
                "study_type": row.get("study_type"),
                "detection_technology": row.get("detection_technology"),
                "instrument": row.get("instrument"),
                "endpoint": row.get("endpoint_free_text") or row.get("endpoint"),
                "test_guideline": row.get("test_guideline"),
                "key_event": ke_id,
                "key_event_iri": idorg.iri_for("key_event", ke_id) or "",
                "relation": row.get("relation"),
                "polarity": row.get("polarity"),
                "direction": row.get("link_direction"),
                "relevance": row.get("relevance"),
                "proxy_for_effect": row.get("proxy_for_effect"),
                "endpoint_relationship": m.endpoint_relationship(
                    row.get("relevance"), row.get("proxy_for_effect")),
                "status": row.get("status"),
                "authority": row.get("authority"),
                "source_pmcid": row.get("source_pmcid"),
                "source_doi": row.get("source_doi"),
                "quote": (row.get("quote") or "").replace("\n", " "),
            })
    return buffer.getvalue()


def write_ro_crate(conn, directory: Path, ke_ids: list[str], *,
                   wiki_derived: bool = False, wiki_release: str = "",
                   ponder_version: str = "0.3.0", floor: str = "ponder_proposed",
                   viewer=None) -> Path:
    """Write an RO-Crate 1.1 directory. Returns the crate root.

    The crate holds the JSON-LD graph, the CSV table, the source register and
    the SHACL shapes the graph validates against. The shapes travel with the
    data on purpose: a reader who wants to check the export should not have to
    find Ponder first.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    block = attrib.attribution_block(
        wiki_derived=wiki_derived, wiki_release=wiki_release,
        ponder_version=ponder_version)

    graph_doc = jsonld_export(conn, ke_ids, licence=block["licence"],
                              attribution=block["attribution"], floor=floor, viewer=viewer)
    (directory / "catalogue.jsonld").write_text(
        json.dumps(graph_doc, indent=1), encoding="utf-8")
    (directory / "catalogue.csv").write_text(
        csv_export(conn, ke_ids, floor=floor, viewer=viewer), encoding="utf-8")
    (directory / "sources.csv").write_text(_sources_csv(conn), encoding="utf-8")
    (directory / "shapes.ttl").write_text(shapes.turtle(), encoding="utf-8")

    parts = ["catalogue.jsonld", "catalogue.csv", "sources.csv", "shapes.ttl"]
    metadata = _crate_metadata(parts, block, ponder_version)
    (directory / "ro-crate-metadata.json").write_text(
        json.dumps(metadata, indent=1), encoding="utf-8")
    return directory


def _sources_csv(conn) -> str:
    rows = src.all_sources(conn)
    buffer = io.StringIO()
    columns = ("public_id", "kind", "title", "pmcid", "doi", "url", "licence",
               "licence_source", "access_date", "checksum", "version", "attribution")
    writer = csv.DictWriter(buffer, fieldnames=list(columns), lineterminator="\n",
                            extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def _crate_metadata(parts: list[str], block: dict, ponder_version: str) -> dict:
    now = datetime.now(timezone.utc).date().isoformat()
    entities = [
        {"@id": "ro-crate-metadata.json", "@type": "CreativeWork",
         "conformsTo": {"@id": RO_CRATE_SPEC}, "about": {"@id": "./"}},
        {"@id": "./", "@type": "Dataset",
         "name": "Ponder KE-to-methods catalogue export",
         "description": ("Methods linked to key events, with the observation "
                         "semantics, the authority of each row and the sources "
                         "each rests on."),
         "datePublished": now,
         "license": {"@id": block["licence_url"] or "https://ponder.example.org/licence"},
         "creator": {"@id": "https://ponder.example.org/#ponder"},
         "hasPart": [{"@id": part} for part in parts]},
        {"@id": "https://ponder.example.org/#ponder", "@type": "SoftwareApplication",
         "name": "Ponder", "version": ponder_version},
        {"@id": block["licence_url"] or "https://ponder.example.org/licence",
         "@type": "CreativeWork", "name": block["licence"],
         "description": block["attribution"]},
    ]
    for part in parts:
        entities.append({"@id": part, "@type": "File", "name": part,
                         "encodingFormat": _format_of(part)})
    return {"@context": RO_CRATE_CONTEXT, "@graph": entities}


def _format_of(name: str) -> str:
    return {"jsonld": "application/ld+json", "csv": "text/csv",
            "ttl": "text/turtle"}.get(name.rsplit(".", 1)[-1], "application/octet-stream")


# ── validation ───────────────────────────────────────────────────────────────

def validate_ro_crate(directory: Path) -> list[str]:
    """Check an RO-Crate against the parts of the 1.1 specification Ponder uses.

    This is NOT the reference validator: ``ro-crate-validator`` and
    ``rocrate-py`` are not Ponder dependencies, and adding one is OD7G-03. What
    it checks is what the specification calls the minimum: the metadata
    descriptor, its ``conformsTo``, the root data entity, the required root
    properties, and that every ``hasPart`` entry exists both as an entity and
    as a file on disk. Violations are returned; an empty list is a pass.
    """
    directory = Path(directory)
    problems: list[str] = []
    metadata_path = directory / "ro-crate-metadata.json"
    if not metadata_path.exists():
        return ["ro-crate-metadata.json is missing; without it this is not a crate"]
    data = json.loads(metadata_path.read_text(encoding="utf-8"))
    if RO_CRATE_SPEC not in json.dumps(data.get("@context")) + json.dumps(data):
        problems.append("the crate does not reference the RO-Crate 1.1 specification")
    graph = {entity.get("@id"): entity for entity in data.get("@graph", [])}
    descriptor = graph.get("ro-crate-metadata.json")
    if descriptor is None:
        problems.append("no metadata descriptor entity with @id ro-crate-metadata.json")
    else:
        if descriptor.get("@type") != "CreativeWork":
            problems.append("the metadata descriptor is not a CreativeWork")
        if (descriptor.get("conformsTo") or {}).get("@id") != RO_CRATE_SPEC:
            problems.append("the descriptor does not conformTo RO-Crate 1.1")
        if (descriptor.get("about") or {}).get("@id") != "./":
            problems.append("the descriptor is not about the root dataset")
    root = graph.get("./")
    if root is None:
        problems.append("no root data entity with @id ./")
        return problems
    if root.get("@type") != "Dataset":
        problems.append("the root data entity is not a Dataset")
    for required in ("name", "description", "datePublished", "license"):
        if not root.get(required):
            problems.append(f"the root data entity has no {required}")
    for part in root.get("hasPart", []):
        part_id = part.get("@id")
        if part_id not in graph:
            problems.append(f"hasPart {part_id} has no entity in the graph")
        if not (directory / part_id).exists():
            problems.append(f"hasPart {part_id} is not in the crate directory")
    return problems


# ── a project's export (catalogue phase 5) ───────────────────────────────────
#
# An export is a release surface, so a quote is cut by the licence of its paper
# for every reader, member or not. Draft rows stay out unless the caller may see
# them and asks. A row built from the Methods2AOP seed carries its credit.

#: The unit columns travel as three cells each: the stored unit (a UCUM code, or the free text),
#: its UO term, and whether it is free text. The scale and basis follow.
PERFORMANCE_COLUMNS: tuple[str, ...] = (
    "uloq", "dynamic_range", "readout_scale", "readout_basis", "readout_basis_note",
    *field_lists.QUOTED_FIELDS_NEW, *field_lists.HUMAN_FIELDS,
    *(c for f in units.UNIT_FIELDS for c in (f, units.uo_of(f), units.flag_of(f))),
)

PROJECT_COLUMNS: tuple[str, ...] = (
    "method_public_id", "method_title", "study_type", "method_kind", "detection_technology",
    "endpoint", "test_system", "test_guideline", "measurement_principle", "analyte",
    "sample_matrix", "limit_of_detection", "limit_of_quantification", *PERFORMANCE_COLUMNS,
    "controls", "validation_state", "origin", "key_event", "key_event_title", "key_event_level", "relation",
    "polarity", "relevance", "endpoint_relationship", "link_status", "authority",
    "source_pmcid", "source_doi",
    "source_licence", "quote", "attribution",
)


def _cut(conn, method_id: str, text: str) -> tuple[str, str]:
    from backend.catalogue import scope
    from backend.export.source_licence import as_licence, quote_for_release
    from backend.retrieval.licence import classify
    licence = scope.source_licence_of(conn, method_id)
    return licence, quote_for_release(text, as_licence(classify(licence)))


def project_rows(conn, ke_scope: dict[str, dict], *, include_drafts: bool = False,
                 viewer=None) -> list[dict]:
    """One row per method and assessed key event it is linked to, ready to write out.

    Only methods ``viewer`` may see. The row never carries who typed a user entry."""
    from backend.catalogue import seed_methods2aop as seed
    floor = "ponder_llm_proposed" if include_drafts else "ponder_proposed"
    credit = seed.attribution_lines()
    out: list[dict] = []
    for (method_id,) in conn.execute(
            "SELECT id FROM catalogue_method WHERE share_state<>'rejected' "
            "ORDER BY public_id").fetchall():
        if not vis.visible(conn, method_id, viewer):
            continue
        kept = auth.filter_exportable([m.read_method(conn, method_id)], floor=floor)
        if not kept:
            continue
        row = kept[0]
        for ke_id, relation, polarity, relevance, proxy, status in conn.execute(
                "SELECT ke_id, relation, polarity, relevance, proxy_for_effect, status "
                "FROM method_ke_link "
                "WHERE method_id=? AND status<>'rejected' ORDER BY ke_id", [method_id]).fetchall():
            if ke_id not in ke_scope:
                continue
            licence, quote = _cut(conn, method_id, row.get("quote") or "")
            out.append({
                "method_public_id": row["public_id"], "method_title": row["title"],
                "study_type": row.get("study_type"), "method_kind": row.get("method_kind"),
                "detection_technology": row.get("detection_technology"),
                "endpoint": row.get("endpoint_free_text") or row.get("endpoint"),
                "test_system": row.get("test_system"), "test_guideline": row.get("test_guideline"),
                "measurement_principle": row.get("measurement_principle"),
                "analyte": row.get("analyte"), "sample_matrix": row.get("sample_matrix"),
                "limit_of_detection": row.get("limit_of_detection"),
                "limit_of_quantification": row.get("limit_of_quantification"),
                **{k: row.get(k) for k in PERFORMANCE_COLUMNS},
                "controls": row.get("controls"), "validation_state": row.get("validation_state"),
                "origin": row.get("origin"),
                "key_event": ke_id, "key_event_title": ke_scope[ke_id]["title"],
                "key_event_level": ke_scope[ke_id]["level"], "relation": relation,
                "polarity": polarity, "relevance": relevance,
                "endpoint_relationship": m.endpoint_relationship(relevance, proxy),
                "link_status": status,
                "authority": row["authority"], "source_pmcid": row.get("source_pmcid"),
                "source_doi": row.get("source_doi"), "source_licence": licence,
                "quote": quote.replace("\n", " "),
                "attribution": (f"{credit['credit']} {credit['adaptation']}"
                                if row.get("seed_key") else ""),
                "field_quotes": {k: dict(v, quote=_cut(conn, method_id, v["quote"])[1])
                                 for k, v in m.field_quotes_of(conn, method_id).items()},
            })
    return out


def project_csv(rows: list[dict]) -> str:
    """The rows as CSV. A cell that starts with = + - or @ is neutralised for spreadsheets."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(PROJECT_COLUMNS), extrasaction="ignore",
                            lineterminator="\r\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: _safe(row.get(k)) for k in PROJECT_COLUMNS})
    return buffer.getvalue()


def _safe(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def project_emod(conn, rows: list[dict]) -> dict:
    """The same rows under EMOD's names: Assay (``catalogue_assay``) and Observation.

    Authority is the effective one and the quote is the cut one, as in the other formats.
    """
    authority = {r["method_public_id"]: r["authority"] for r in rows}
    cursor = conn.execute("SELECT * FROM catalogue_assay")
    names = [c[0] for c in cursor.description]
    performance = {r["method_public_id"]: {k: r.get(k) for k in PERFORMANCE_COLUMNS
                                           + ("limit_of_detection", "limit_of_quantification")}
                   for r in rows}
    assays = [dict(zip(names, v), authority=authority[v[names.index("external_assay_id_ponder")]],
                   **performance[v[names.index("external_assay_id_ponder")]])
              for v in cursor.fetchall() if v[names.index("external_assay_id_ponder")] in authority]
    observations = [{
        "assay": r["method_public_id"], "event_id": r["key_event"], "relation": r["relation"],
        "polarity": r["polarity"], "relevance": r["relevance"],
        "endpoint_relationship": r["endpoint_relationship"], "status": r["link_status"],
        "authority": r["authority"], "quote": r["quote"], "source_pmcid": r["source_pmcid"],
    } for r in rows]
    return {"assays": assays, "observations": observations}
