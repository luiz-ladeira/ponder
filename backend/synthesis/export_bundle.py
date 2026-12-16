"""
NA-13, NA-22 and NH-25: what travels beside the content of an export.

Four artefacts, built from the same facts so they cannot disagree:

``PROVENANCE.txt``
    NA-13. Where every value in the bundle came from: the AOP-Wiki source, its
    release, the snapshot checksum, when it was retrieved, the Ponder version
    that wrote the file, and the run that produced the drafted text. The same
    fields are rendered into the Markdown report and the HTML page, so a reader
    of any one surface sees them.

``README.md``
    NA-22. What the bundle is, what it is not, and the steps to submit it. The
    Phase 4 lane drafted the text as ``docs/exports/PROPOSAL_README_TEMPLATE.md``
    and wired it to nothing; this module is the wiring, and the text here is
    that draft with the placeholders filled from the record.

``origins.csv``
    NA-22. One row per field: field, origin, detail, AOP-Wiki release, retrieval
    time. Produced from the same :class:`OriginMap` the XML carries, so the CSV
    and the ``field-origins`` block are two renderings of one object.

``prov.jsonld``
    NH-25. A PROV-O graph: every rendered artefact is an entity that
    ``wasDerivedFrom`` the snapshot entity and ``wasGeneratedBy`` the run
    activity. Its acceptance clause is a closure property, checked by
    :func:`prov_dangling_references`.

Nothing here contacts AOP-Wiki, and nothing calls a model.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import zipfile
from datetime import UTC, datetime
from typing import Any

log = logging.getLogger(__name__)

#: NA-13's five provenance fields, in the order every surface prints them.
PROVENANCE_FIELDS: tuple[str, ...] = (
    "source", "release", "checksum", "retrieved_at", "platform_version",
)

NOT_RECORDED = "not recorded"
LEGACY_CHECKSUM_NOTE = "snapshot checksum not recorded"


# ── the facts ─────────────────────────────────────────────────────────────────

def _app_version() -> str:
    try:
        from backend.app_info import APP_VERSION
        return APP_VERSION
    except Exception:  # noqa: BLE001
        return NOT_RECORDED


def _snapshot_version(record) -> str:
    return (getattr(record, "aop_wiki_snapshot_version", "")
            or getattr(record, "snapshot_version", "") or "")


def _snapshot_meta() -> dict[str, Any]:
    try:
        from backend.api.settings_mgr import _read_snapshot_meta
        return _read_snapshot_meta() or {}
    except Exception:  # noqa: BLE001
        return {}


def provenance_facts(record) -> dict[str, str]:
    """The provenance block for one record, as plain strings.

    Phase 3's ``SourceRef`` is the authority once it is merged; it is read
    through ``backend.sources.source_ref.source_ref_of`` when present. Until
    then the same five fields are assembled from the snapshot meta sidecar and
    the record's own snapshot version, and a field nobody recorded says so
    rather than being left blank.
    """
    ref = None
    try:  # pragma: no cover - exercised once Phase 3 is merged
        from backend.sources.source_ref import source_ref_of
        ref = (source_ref_of(record)
               or source_ref_of(getattr(record, "ker_structure", None)))
    except Exception:  # noqa: BLE001
        ref = getattr(record, "source_ref", None)

    version = _snapshot_version(record)
    meta = _snapshot_meta()
    if ref is not None:
        source = getattr(getattr(ref, "source", None), "value", "") or "AOP-Wiki"
        release = getattr(ref, "release_date", "") or NOT_RECORDED
        checksum = getattr(ref, "sha256", "") or ""
        retrieved = getattr(ref, "retrieved_at", None)
        retrieved = retrieved.isoformat() if retrieved else NOT_RECORDED
        platform = getattr(ref, "platform_version", "") or _app_version()
    else:
        source = "AOP-Wiki XML snapshot" if version else NOT_RECORDED
        release = meta.get("release") or NOT_RECORDED
        checksum = meta.get("sha256") or ""
        retrieved = meta.get("downloaded_at") or NOT_RECORDED
        platform = _app_version()
    if checksum and checksum[:12] != version[:12] and version:
        # The sidecar describes a different file from the one this record was
        # read from. Saying so is the point of recording both.
        checksum = ""
    return {
        "source": source,
        "release": release,
        "checksum": checksum or f"{LEGACY_CHECKSUM_NOTE} (content id {version or NOT_RECORDED})",
        "retrieved_at": retrieved,
        "platform_version": platform,
        "wiki_status": _wiki_status(record),
        "ponder_status": _ponder_status(record),
        "content_id": version or NOT_RECORDED,
    }


def _wiki_status(record) -> str:
    status = getattr(record, "status", None) or {}
    if not isinstance(status, dict) or not any(status.values()):
        return "AOP-Wiki development status not recorded in this snapshot"
    parts = [f"{k.replace('_', ' ')}: {v}" for k, v in sorted(status.items()) if v]
    return "; ".join(parts)


def _ponder_status(record) -> str:
    """What Ponder itself says about the content. Never an AOP-KB claim."""
    fp = getattr(record, "run_fingerprint", None)
    if fp is None:
        return ("AI-drafted in Ponder, not expert reviewed; the run that produced "
                "it was not fingerprinted")
    return ("AI-drafted in Ponder, not expert reviewed; produced by "
            f"{fp.llm_provider or NOT_RECORDED} under Ponder "
            f"{fp.code_version or _app_version()}")


def run_facts(record) -> dict[str, str]:
    fp = getattr(record, "run_fingerprint", None)
    if fp is None:
        return {"run": NOT_RECORDED}
    models = dict(getattr(fp, "models", None) or {})
    return {
        "run": fp.recorded_at.isoformat() if fp.recorded_at else NOT_RECORDED,
        "provider": fp.llm_provider or NOT_RECORDED,
        "extraction_model": models.get("extraction") or NOT_RECORDED,
        "verdict_model": models.get("verdict") or NOT_RECORDED,
        "code_version": fp.code_version or _app_version(),
        "commit": fp.git_commit or NOT_RECORDED,
        "corpus_hash": fp.corpus_hash or NOT_RECORDED,
        "prompt_bundle_sha": fp.prompt_bundle_sha or NOT_RECORDED,
    }


def run_fingerprint_id(record) -> str:
    """A stable identifier for the run behind this record.

    Content-derived, so two records from the same run share it and NH-25's
    ``wasGeneratedBy`` resolves to one activity.
    """
    facts = run_facts(record)
    blob = json.dumps(facts, sort_keys=True).encode()
    return "run:" + hashlib.sha256(blob).hexdigest()[:16]


# ── NA-13: the same block on every surface ────────────────────────────────────

def provenance_lines(record) -> list[tuple[str, str]]:
    f = provenance_facts(record)
    r = run_facts(record)
    return [
        ("Source", f["source"]),
        ("AOP-Wiki release", f["release"]),
        ("Snapshot checksum", f["checksum"]),
        ("Retrieved at", f["retrieved_at"]),
        ("Ponder version", f["platform_version"]),
        ("AOP-Wiki status", f["wiki_status"]),
        ("Ponder status", f["ponder_status"]),
        ("Run", r.get("run", NOT_RECORDED)),
        ("LLM provider", r.get("provider", NOT_RECORDED)),
    ]


def provenance_text(record, *, title: str = "") -> str:
    """``PROVENANCE.txt`` (NA-13)."""
    head = title or _title_of(record)
    width = max(len(k) for k, _ in provenance_lines(record)) + 2
    body = "\n".join(f"{k + ':':<{width}}{v}" for k, v in provenance_lines(record))
    return (
        f"PROVENANCE — {head}\n"
        f"{'=' * (13 + len(head))}\n\n"
        f"{_policy_text('EXPORT_IS_A_PROPOSAL')}\n\n"
        f"{_policy_text('INDEPENDENCE_STATEMENT')}\n\n"
        f"{body}\n\n"
        "Every field of this export carries an origin. Read origins.csv, or the\n"
        "field-origins block inside the XML, before relying on any value.\n"
        f"\nWritten {datetime.now(UTC).isoformat(timespec='seconds')}.\n"
    )


def provenance_md(record) -> str:
    rows = "\n".join(f"| {k} | {v} |" for k, v in provenance_lines(record))
    return ("\n## Provenance\n\n"
            f"{_policy_text('EXPORT_IS_A_PROPOSAL')}\n\n"
            "| Field | Value |\n|---|---|\n" + rows + "\n")


def provenance_html(record) -> str:
    from html import escape
    rows = "".join(f"<tr><th scope=\"row\">{escape(k)}</th><td>{escape(v)}</td></tr>"
                   for k, v in provenance_lines(record))
    return ('<div class="ponder-note ponder-provenance"><strong>Provenance.</strong> '
            f"{escape(_policy_text('EXPORT_IS_A_PROPOSAL'))}"
            '<table class="table table-bordered thead-light ponder-runconfig">'
            f"<tbody>{rows}</tbody></table></div>")


def provenance_element(record):
    """The same block as an XML element (NA-13: MD, HTML *and* XML).

    Unqualified, so it sits inside ``vendor-specific``'s ``xs:any`` without
    making the document invalid.
    """
    from lxml import etree

    el = etree.Element("provenance")
    for label, value in provenance_lines(record):
        row = etree.SubElement(el, "fact")
        row.set("label", label)
        row.text = value
    return el


def _policy_text(name: str) -> str:
    try:  # pragma: no cover - Phase 3's constants once merged
        from backend.synthesis import policy_text
        return getattr(policy_text, name)
    except Exception:  # noqa: BLE001
        return _FALLBACK_POLICY[name]


_FALLBACK_POLICY = {
    "INDEPENDENCE_STATEMENT": (
        "Ponder is an independent third-party tool, not part of AOP-Wiki or the "
        "AOP-KB. AI-generated or AI-assisted content here has no authoritative "
        "status unless it goes through expert review in the AOP-KB process."),
    "EXPORT_IS_A_PROPOSAL": (
        "This export is a proposal for a human to submit through AOP-Wiki's own "
        "author interface. Ponder does not write to AOP-Wiki."),
}


def _title_of(record) -> str:
    if getattr(record, "aop_id", None):
        return f"AOP {record.aop_id}"
    if getattr(record, "ker_id", None):
        return f"Relationship {record.ker_id}"
    if getattr(record, "ke_id", None):
        return f"Key event {record.ke_id}"
    return "Ponder export"


# ── NA-22: the README inside every ZIP ────────────────────────────────────────

def proposal_readme(record, *, contents: dict[str, str] | None = None) -> str:
    """``README.md`` (NA-22), with the bundle's own file list filled in."""
    f = provenance_facts(record)
    rows = "\n".join(f"| `{path}` | {what} |"
                     for path, what in (contents or {}).items())
    return f"""# Submission proposal — {_title_of(record)}

**This is a proposal for a person to review and submit. It is not a submission,
and it is not an AOP-Wiki page.** Ponder has no write access to AOP-Wiki and
never contacts it to deposit anything.

{_policy_text('INDEPENDENCE_STATEMENT')}

## What is in the bundle

| Path | What it holds |
|---|---|
{rows}

## How these files are named

The ZIP you downloaded, and the renditions inside it whose names carry a
version and a date, follow one grammar:

    ponder_<subject>_<kind>_v<version>_<stamp>.<ext>

`<stamp>` is when the assessment last changed, not when you downloaded it, so
downloading this bundle again without re-assessing gives you a file with the
same name, and re-assessing gives you a different one. The fixed names —
`proposal.htm`, `AOP-Wiki.htm`, `README.md`, `PROVENANCE.txt`, `origins.csv`,
`prov.jsonld`, `fields.csv` and the `AOP-Wiki_files/` assets — do **not** follow
the grammar and will not change: a script that reads one of them out of the ZIP
keeps working. The convention in full is in `docs/EXPORTS.md`.

## Where each value came from

| Field | Value |
|---|---|
| Source | {f['source']} |
| AOP-Wiki release | {f['release']} |
| Snapshot checksum | {f['checksum']} |
| Retrieved at | {f['retrieved_at']} |
| Ponder version | {f['platform_version']} |
| AOP-Wiki status | {f['wiki_status']} |
| Ponder status | {f['ponder_status']} |

Every field carries an origin. A field read from AOP-Wiki names the snapshot
release it was read from and keeps its CC BY-SA 4.0 licence and its attribution.
A field drafted by the language model names the run. A field edited by a person
names that person. Read `origins.csv` before relying on any value.

Three fields are deliberately empty, because inventing them would misattribute
the work: `authors`, `point-of-contact` and `wiki-license`. Complete them
yourself before submitting.

## Submitting this proposal

1. Read the whole proposal and check every statement against the source it
   cites. The assessment was drafted by a language model and can be wrong.
2. Complete `authors`, `point-of-contact` and `wiki-license`.
3. Sign in to AOP-Wiki and create or edit the entry through the wiki's own
   author interface, at https://aopwiki.org.
4. Transfer the content yourself. There is no import path from this bundle into
   AOP-Wiki, and this bundle is not a file AOP-Wiki accepts.
5. Follow AOP-Wiki's own guidance on authorship, status and review. Ponder's
   internal states, such as "checked in Ponder", carry no meaning there.

## Licence

Content derived from AOP-Wiki stays under CC BY-SA 4.0, is attributed to
AOP-Wiki, carries a link to the licence (https://creativecommons.org/licenses/by-sa/4.0/)
and carries the list of changes in `origins.csv`. Exports of Key Events and Key
Event Relationships are CC BY-SA 4.0. The licence of user-authored content is
stated in the file itself.

Ponder, the software, is all rights reserved and is not distributed with this
bundle.
"""


# ── NH-25: the PROV-O sidecar ─────────────────────────────────────────────────

PROV_CONTEXT = {
    "prov": "http://www.w3.org/ns/prov#",
    "dcterms": "http://purl.org/dc/terms/",
    "ponder": "urn:ponder:",
    "wasDerivedFrom": {"@id": "prov:wasDerivedFrom", "@type": "@id"},
    "wasGeneratedBy": {"@id": "prov:wasGeneratedBy", "@type": "@id"},
    "wasAttributedTo": {"@id": "prov:wasAttributedTo", "@type": "@id"},
    "used": {"@id": "prov:used", "@type": "@id"},
    "generatedAtTime": {"@id": "prov:generatedAtTime", "@type": "xsd:dateTime"},
    "title": "dcterms:title",
}


def snapshot_entity_id(record) -> str:
    f = provenance_facts(record)
    return f"urn:ponder:snapshot:{f['content_id']}"


def build_prov_jsonld(record, *, artefacts: dict[str, bytes | str] | None = None) -> dict:
    """A PROV-O graph for one export (NH-25).

    Every artefact in the bundle is an ``prov:Entity`` that
    ``wasDerivedFrom`` the snapshot entity and ``wasGeneratedBy`` the run
    activity, and both of those are defined in the same graph. The clause is a
    closure property, so :func:`prov_dangling_references` is the test.
    """
    f = provenance_facts(record)
    run_id = run_fingerprint_id(record)
    snap_id = snapshot_entity_id(record)
    graph: list[dict] = [
        {
            "@id": snap_id,
            "@type": ["prov:Entity", "prov:Collection"],
            "title": f["source"],
            "ponder:release": f["release"],
            "ponder:sha256": f["checksum"],
            "ponder:retrievedAt": f["retrieved_at"],
            "ponder:note": "AOP-Wiki snapshot. Not written to by Ponder.",
        },
        {
            "@id": run_id,
            "@type": "prov:Activity",
            "title": "Ponder assessment run",
            "used": snap_id,
            **{f"ponder:{k}": v for k, v in run_facts(record).items()},
        },
        {
            "@id": f"urn:ponder:software:ponder@{f['platform_version']}",
            "@type": ["prov:Agent", "prov:SoftwareAgent"],
            "title": "Ponder",
            "ponder:note": _policy_text("INDEPENDENCE_STATEMENT"),
        },
    ]
    record_id = f"urn:ponder:record:{getattr(record, 'id', 'unknown')}"
    graph.append({
        "@id": record_id,
        "@type": "prov:Entity",
        "title": _title_of(record),
        "wasDerivedFrom": snap_id,
        "wasGeneratedBy": run_id,
        "wasAttributedTo": f"urn:ponder:software:ponder@{f['platform_version']}",
    })
    for name, content in (artefacts or {}).items():
        data = content.encode() if isinstance(content, str) else content
        graph.append({
            "@id": f"{record_id}/{name}",
            "@type": "prov:Entity",
            "title": name,
            "ponder:sha256": hashlib.sha256(data).hexdigest(),
            "ponder:bytes": len(data),
            "wasDerivedFrom": record_id,
            "wasGeneratedBy": run_id,
            "wasAttributedTo": f"urn:ponder:software:ponder@{f['platform_version']}",
        })
    return {"@context": PROV_CONTEXT, "@graph": graph}


def prov_dangling_references(doc: dict) -> list[str]:
    """Every ``wasDerivedFrom`` / ``wasGeneratedBy`` target the graph omits.

    NH-25's acceptance clause, as a function: the list must be empty, and a
    ``wasGeneratedBy`` must resolve to an ``prov:Activity``, not merely to some
    node that happens to share the identifier.
    """
    nodes = {n["@id"]: n for n in doc.get("@graph", [])}
    bad: list[str] = []
    for node in doc.get("@graph", []):
        for key, want in (("wasDerivedFrom", "prov:Entity"),
                          ("wasGeneratedBy", "prov:Activity"),
                          ("wasAttributedTo", "prov:Agent")):
            target = node.get(key)
            if target is None:
                continue
            resolved = nodes.get(target)
            if resolved is None:
                bad.append(f"{node['@id']} {key} -> {target} (not in graph)")
                continue
            types = resolved.get("@type")
            types = types if isinstance(types, list) else [types]
            if want not in types:
                bad.append(f"{node['@id']} {key} -> {target} is {types}, not {want}")
    return sorted(bad)


# ── the bundle ────────────────────────────────────────────────────────────────

def attach_bundle_files(bundle: dict[str, Any], record, *,
                        origins_csv: str = "", xml_name: str = "",
                        descriptions: dict[str, str] | None = None) -> dict[str, Any]:
    """Add README.md, PROVENANCE.txt, origins.csv and prov.jsonld to a bundle.

    One function, called by both ZIP builders, so NA-22's "every ZIP contains
    the README" cannot be true of one export and false of the other.

    UX-11: the four names this function adds are fixed and stay fixed. They are
    the entries a script is likeliest to have hardcoded, and the export naming
    grammar in :mod:`backend.synthesis.export_names` deliberately governs only
    the names that leave Ponder and the renditions that already carried a
    version-dependent stem. ``docs/EXPORTS.md`` says which is which, so the next
    person does not have to infer it from this docstring.
    """
    contents = dict(descriptions or {})
    for path in bundle:
        contents.setdefault(path, "Part of the rendered proposal.")
    if origins_csv:
        bundle["origins.csv"] = origins_csv
        contents["origins.csv"] = ("One row per field: where its value came from, "
                                   "the AOP-Wiki release and the retrieval time.")
    if xml_name:
        contents.setdefault(xml_name, "The same content in AOP-Wiki XML.")
    contents["PROVENANCE.txt"] = "Source, release, checksum, retrieval time, run."
    contents["prov.jsonld"] = "The same provenance as a W3C PROV-O graph."
    contents["README.md"] = "This file: what the bundle is and how to submit it."

    bundle["PROVENANCE.txt"] = provenance_text(record)
    bundle["README.md"] = proposal_readme(record, contents=contents)
    bundle["prov.jsonld"] = json.dumps(
        build_prov_jsonld(record, artefacts={
            k: v for k, v in bundle.items() if k != "prov.jsonld"}),
        indent=2)
    return bundle


def zip_bytes(bundle: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path, content in bundle.items():
            z.writestr(path, content)
    return buf.getvalue()


__all__ = [
    "LEGACY_CHECKSUM_NOTE", "NOT_RECORDED", "PROVENANCE_FIELDS", "PROV_CONTEXT",
    "attach_bundle_files", "build_prov_jsonld", "proposal_readme",
    "prov_dangling_references", "provenance_facts", "provenance_html",
    "provenance_element", "provenance_lines", "provenance_md",
    "provenance_text", "run_facts",
    "run_fingerprint_id", "snapshot_entity_id", "zip_bytes",
]
