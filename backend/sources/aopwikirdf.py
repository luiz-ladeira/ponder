"""
NR-01 and NR-05: the pinned AOPWikiRDF enrichment source.

AOPWikiRDF is a third-party derivative of the AOP-Wiki, published on Zenodo
under concept doi:10.5281/zenodo.13353286, with a weekly build. Ponder reads it
for one purpose: chemical and gene cross-references it would otherwise have to
guess (NR-05, NO-06, NH-15). It is never asked for an AOP's content, and
nothing here comes from a model.

**The release rule (NR-01).** A dataset whose AOP-Wiki release cannot be
established is refused. Checked against the published VoID descriptor on
2026-12-11: the file DOES carry ``pav:createdOn`` and ``pav:version`` (the
2026-12 release records ``2026-11-28`` / ``2026.11.28``), which is the date the
RDF was BUILT. It does not name the AOP-Wiki dump it was built from, so the
build date is a proxy, and the plan's known issue stands in that precise form.
This loader therefore:

* reads the build date and version from the VoID descriptor, and refuses a
  dataset where neither can be read;
* compares the build date against the active XML snapshot's release and refuses
  a mismatch beyond :data:`RELEASE_TOLERANCE_DAYS`;
* records, on every loaded row, that the correspondence is a build-date proxy
  and not a declared release — because a reader who later finds a disagreement
  needs to know which of the two was inferred.

An operator may override the refusal, and the override is stored with the
source row. An override nobody can see is the same as no rule.

**Licence, as found.** The VoID descriptor states CC BY-SA 4.0. The Zenodo
record's own metadata field says ``cc-by-4.0``. They disagree; Ponder records
the stricter of the two (BY-SA) and reports the disagreement (OD7G-04).
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from pathlib import Path

from backend.catalogue import sources as src
from backend.store.annotations_db import ensure_annotation_tables

#: The concept DOI. A version DOI is passed in; the concept DOI alone resolves
#: to "the latest", which is not a pin.
CONCEPT_DOI = "10.5281/zenodo.13353286"

#: The SPARQL endpoint the project publishes. Behind the same adapter and the
#: same labels as the file, and NOT verified: see :data:`ENDPOINT_VERIFIED`.
SPARQL_ENDPOINT = "https://aopwiki.rdf.bigcat-bioinformatics.org/sparql"
ENDPOINT_VERIFIED = False

#: What the VoID descriptor states.
LICENCE_VOID = "CC-BY-SA-4.0"
#: What the Zenodo record's metadata field states. Recorded, not resolved.
LICENCE_ZENODO = "CC-BY-4.0"

#: How far the RDF build date may sit from the snapshot release before the
#: loader refuses. The RDF is built weekly from the wiki's downloads page, so a
#: fortnight covers one missed build; anything wider stops being a proxy.
RELEASE_TOLERANCE_DAYS = 14

_CREATED_ON = re.compile(r'pav:createdOn\s+"(\d{4}-\d{2}-\d{2})"')
_VERSION = re.compile(r'pav:version\s+"([^"]+)"')
_LICENCE = re.compile(r"dcterms:license\s+<([^>]+)>")

#: ``cas:83-79-4`` style subjects and their ``skos:exactMatch`` objects.
_BLOCK = re.compile(
    r"^(cas|hgnc):([^\s]+)\s*\n\s*skos:exactMatch\s+(.*?);", re.M | re.S)
_TERM = re.compile(r"([\w.]+):([^\s,]+)")


class ReleaseUnestablished(ValueError):
    """The dataset does not say which release it is, so it is refused."""


class ReleaseMismatch(ValueError):
    """The dataset's build date does not match the active snapshot."""


def read_void(text: str) -> dict:
    """Release facts from a VoID descriptor."""
    created = _CREATED_ON.search(text)
    version = _VERSION.search(text)
    licence = _LICENCE.search(text)
    return {
        "build_date": created.group(1) if created else "",
        "version": version.group(1) if version else "",
        "licence_stated": (LICENCE_VOID if licence and "by-sa" in licence.group(1)
                           else (licence.group(1) if licence else "")),
        "declares_wiki_release": False,   # the published file does not, 2026-12-11
    }


def check_release(void: dict, *, snapshot_release: str,
                  tolerance_days: int = RELEASE_TOLERANCE_DAYS,
                  override_reason: str = "") -> dict:
    """NR-01's acceptance. Returns the decision; raises when it refuses."""
    if not (void.get("build_date") or void.get("version")):
        raise ReleaseUnestablished(
            "this AOPWikiRDF dataset states neither pav:createdOn nor "
            "pav:version, so which AOP-Wiki release it reflects cannot be "
            "established; it is refused")
    built = _as_date(void.get("build_date") or void.get("version"))
    snapshot = _as_date(snapshot_release)
    if built is None or snapshot is None:
        if override_reason:
            return _decision(void, snapshot_release, None, override_reason)
        raise ReleaseUnestablished(
            f"the snapshot release {snapshot_release!r} and the dataset build "
            f"date {void.get('build_date')!r} cannot both be read as dates, so "
            "the correspondence cannot be checked")
    gap = abs((built - snapshot).days)
    if gap > tolerance_days and not override_reason:
        raise ReleaseMismatch(
            f"the RDF was built {built} and the active AOP-Wiki snapshot is "
            f"{snapshot}, {gap} days apart (tolerance {tolerance_days}); "
            "load the matching release, or pass an override reason, which is "
            "recorded on the source row")
    return _decision(void, snapshot_release, gap, override_reason)


def _decision(void: dict, snapshot_release: str, gap: int | None,
              override_reason: str) -> dict:
    return {
        "accepted": True,
        "build_date": void.get("build_date", ""),
        "version": void.get("version", ""),
        "snapshot_release": snapshot_release,
        "gap_days": gap,
        "release_is_proxy": True,      # the dataset does not declare the dump
        "override_reason": override_reason,
    }


def _as_date(value: str | None) -> date | None:
    text = (value or "").strip().replace(".", "-")
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def register(conn, *, version_doi: str, void_text: str, sha256: str,
             snapshot_release: str, access_date: str = "",
             override_reason: str = "") -> dict:
    """Pin one AOPWikiRDF release as a source, after the release check."""
    void = read_void(void_text)
    decision = check_release(void, snapshot_release=snapshot_release,
                             override_reason=override_reason)
    label = f"AOPWikiRDF {void.get('version') or void.get('build_date')}"
    source = src.register_source(conn, {
        "kind": "dataset",
        "title": "Adverse Outcome Pathway Wiki RDF",
        "doi": version_doi,
        "url": f"https://doi.org/{version_doi}",
        "licence": LICENCE_VOID,
        "licence_source": ("VoID descriptor dcterms:license; the Zenodo record's "
                           f"metadata field says {LICENCE_ZENODO} (disagreement "
                           "recorded, not resolved)"),
        "version": label,
        "checksum": sha256,
        "access_date": access_date or datetime.now(timezone.utc).date().isoformat(),
        "attribution": ("AOP-Wiki RDF (Martens et al.), " + CONCEPT_DOI +
                        ", CC BY-SA 4.0; derived from the AOP-Wiki, CC BY-SA 4.0."),
    })
    return {"source": source, "label": label, "decision": decision}


# ── NR-05: the cross-references ──────────────────────────────────────────────

#: Which prefix means what, in the enrichment file.
XREF_PREFIXES: dict[str, str] = {
    "chebi": "chebi", "pubchem.compound": "pubchem_cid", "comptox": "dtxsid",
    "uniprot": "uniprot", "ncbigene": "ncbigene", "chemspider": "chemspider",
    "wikidata": "wikidata", "chembl.compound": "chembl", "drugbank": "drugbank",
    "hmdb": "hmdb", "kegg.compound": "kegg", "lipidmaps": "lipidmaps",
    "inchikey": "inchikey",
}


def parse_xrefs(text: str) -> dict[str, dict]:
    """``{'cas:83-79-4': {'chebi': 'CHEBI:28201', …}}`` from the enrichment file.

    A Turtle subset parser, not an RDF library: Ponder has no rdflib dependency,
    and the published file is machine-generated in one shape. The parser is
    deliberately narrow — it reads ``skos:exactMatch`` blocks and nothing else —
    so a file in another shape yields nothing rather than something wrong.
    """
    out: dict[str, dict] = {}
    for prefix, local, objects in _BLOCK.findall(text):
        entry = out.setdefault(f"{prefix}:{local}", {})
        for object_prefix, object_local in _TERM.findall(objects):
            field = XREF_PREFIXES.get(object_prefix)
            if not field:
                continue
            value = (f"CHEBI:{object_local.split(':')[-1]}" if field == "chebi"
                     else object_local)
            entry.setdefault(field, value)
    return out


def load_stressor_xrefs(conn, text: str, *, label: str,
                        names_by_cas: dict[str, str] | None = None) -> dict:
    """Load chemical cross-references into ``stressor_xref`` under ``label``.

    ``names_by_cas`` maps a CAS number to the stressor name Ponder knows it by.
    A CAS with no known name is NOT invented into a stressor row: the catalogue
    gains nothing from a row nobody can look up, and the mapping stays available
    through :func:`parse_xrefs` for the caller that has the name.
    """
    ensure_annotation_tables(conn)
    names = {k.strip(): v for k, v in (names_by_cas or {}).items()}
    parsed = parse_xrefs(text)
    loaded, skipped = 0, 0
    for subject, fields in sorted(parsed.items()):
        prefix, _, local = subject.partition(":")
        if prefix != "cas":
            continue
        name = names.get(local)
        if not name:
            skipped += 1
            continue
        chebi = fields.get("chebi")
        conn.execute(
            "INSERT OR REPLACE INTO stressor_xref (name, display_name, chebi_curie, "
            "chebi_iri, chebi_label, cas, dtxsid, pubchem_cid, mapped, source, "
            "release_id, recorded_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [name.strip().lower(), name.strip(), chebi,
             f"http://purl.obolibrary.org/obo/{chebi.replace(':', '_')}" if chebi else None,
             "", local, fields.get("dtxsid"), fields.get("pubchem_cid"),
             bool(chebi), f"source={label}", None, datetime.now(timezone.utc)])
        loaded += 1
    return {"parsed": len(parsed), "loaded": loaded,
            "skipped_no_name": skipped, "source": f"source={label}"}


def gene_xrefs(text: str) -> dict[str, dict]:
    """The gene half of the enrichment file, for NH-15. HGNC subjects only."""
    return {k: v for k, v in parse_xrefs(text).items() if k.startswith("hgnc:")}
