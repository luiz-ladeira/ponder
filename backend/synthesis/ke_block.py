"""
The "Key events of this relationship" block of a KER page and report.

Two kinds of content sit side by side and are labelled apart:

* what AOP-Wiki holds for each key event, ingested and NOT assessed by Ponder
  (policy wording from ``assessment.ke_topics`` and ``KeFieldValue.label``);
* what this run read from the retrieved papers: the measurability call and the
  measurement items (``KeEndContent``), and the references of the statements
  attributed to that end.

The two human-only fields (regulatory significance, method validation status)
are named and left for the author. Presentation only: nothing here rates or
writes anything.
"""

from __future__ import annotations

import html as _html

from backend.assessment.citations import short_citation
from backend.assessment.ke_topics import FIELD_POLICY, FieldPolicy
from backend.assessment.modularity_lint import lint_key_event
from backend.export.source_licence import for_source_paper, quote_for_release
from backend.models.ke import KeFieldValue

#: (label, KeyEventStructure attribute, ke_topics field key) for AOP-Wiki values.
_WIKI_FIELDS = (
    ("Short name", "short_name", "short_name"),
    ("Level of biological organisation", "level", "biological_organization_level"),
    ("Organ term", "organ", "organ_term"),
    ("Cell term", "cell", "cell_term"),
    ("Components (action, process, object)", "components", "key_event_components"),
    ("Stressors", "stressors", "stressors"),
    ("Description", "description", "description"),
    ("How it is measured or detected", "measurement_methodology", "how_it_is_measured"),
    ("Associated tests", "associated_tests", "how_it_is_measured"),
    ("Evidence supporting taxonomic applicability",
     "evidence_supporting_taxonomic_applicability", "applicability_evidence_call"),
    ("References", "references", "references"),
)

#: Fields Ponder must not draft (policy HUMAN_ONLY), named rather than hidden.
HUMAN_ONLY_FIELDS = (
    ("Regulatory significance of the AO (applies where this event is an adverse outcome)",
     "regulatory_significance"),
    ("Regulatory standing and OECD test-guideline status of the measurement methods",
     "method_validation_status"),
)
HUMAN_ONLY_TEXT = "For the author to complete. Ponder does not draft this field."


def provenance_label(field: str, snapshot: str) -> str:
    """How an ingested AOP-Wiki value is labelled, from the field's policy."""
    policy = FIELD_POLICY[field]
    if policy is FieldPolicy.STRUCTURED_LOOKUP:
        how = KeFieldValue(field=field, policy=policy).label()
    elif policy is FieldPolicy.HUMAN_ONLY:
        how = KeFieldValue(field=field, policy=policy,
                           authored_by="the AOP-Wiki authors").label()
    else:
        how = "ingested text"
    return f"From AOP-Wiki, snapshot {snapshot}: {how}; not assessed by Ponder"


def _wiki_value(ke, attr: str) -> str:
    if attr == "level":
        lvl = ke.biological_organization_level
        return getattr(lvl, "value", "") if lvl else ""
    if attr in ("organ", "cell"):
        term = ke.organ_term if attr == "organ" else ke.cell_term
        return term.name if term else ""
    if attr == "components":
        return "; ".join(
            ", ".join(p for p in (c.get("action"), c.get("process"), c.get("object")) if p)
            for c in ke.components)
    if attr == "stressors":
        return "; ".join(s.get("name") or s.get("id", "") for s in ke.stressors)
    return str(getattr(ke, attr, "") or "")


def _aops_containing(ke) -> list[dict]:
    """AOPs that include the key event, with its role. Empty without a snapshot."""
    if getattr(ke, "origin", "aop-wiki") == "custom":
        return []
    from backend.sources.aopwiki.snapshot import get_active_snapshot
    snap = get_active_snapshot()
    try:
        return snap.aops_containing_ke(ke.aop_wiki_id or ke.id) if snap else []
    except Exception:  # noqa: BLE001 — a structural lookup never fails a page
        return []


def _attributed_references(record, side: str) -> list[str]:
    meta = {m["pmcid"]: m for m in (record.articles_metadata or [])}
    pmcids = sorted({s.span.pmcid for s in record.statements if s.ke_end == side})
    return [f"{short_citation(meta.get(p), p)} [{p}]" for p in pmcids]


def _releasable_measurements(content, articles_metadata) -> list[dict]:
    """Measurement items with each quote cut to what its paper's licence allows.

    The block is printed in the report and the KER page, which leave Ponder, so
    the stored quote is never used as is (``quote_for_release``).
    """
    out = []
    for m in (content.measurements if content else []):
        paper = for_source_paper(m.get("pmcid"), articles_metadata)
        out.append({**m, "quote": quote_for_release(m.get("quote"), paper.licence),
                    "licence": paper.label})
    return out


def ke_block_data(record, snapshot: str) -> list[dict]:
    """One dict per end, in a shape both the HTML and Markdown renderers read."""
    blocks = []
    for side, ke in (("upstream", record.upstream_ke), ("downstream", record.downstream_ke)):
        wiki = [(label, _wiki_value(ke, attr), provenance_label(key, snapshot))
                for label, attr, key in _WIKI_FIELDS]
        lint = lint_key_event(ke.description or "", title=ke.title)
        blocks.append({
            "side": side,
            "title": ke.title,
            "wiki": [row for row in wiki if row[1]],
            "aops": _aops_containing(ke),
            "content": (record.ke_content or {}).get(side),
            "measurements": _releasable_measurements(
                (record.ke_content or {}).get(side), record.articles_metadata),
            "lint": [f"{f.message} (\"{f.quote}\")" for f in lint.flags],
            "references": _attributed_references(record, side),
        })
    return blocks


def _measurability_text(content) -> str:
    if content is None:
        return "Not read in this run."
    if content.no_evidence:
        return ("No measurement of this event was found in the retrieved full text. "
                "That is not a Low call. " + content.methods).strip()
    return f"{content.measurability_call or 'No overall call'}. {content.narrative}".strip()


def ke_block_md(blocks: list[dict]) -> list[str]:
    """The block as Markdown lines (report.py)."""
    lines = ["## Key events of this relationship", "",
             "> AOP-Wiki values are ingested and not assessed by Ponder. The measurability "
             "call and measurement items are AI-drafted from the retrieved papers, are not a "
             "rating of the event, and cannot be overridden.", ""]
    for b in blocks:
        lines += [f"### {b['side'].capitalize()} event: {b['title']}", ""]
        for label, value, prov in b["wiki"]:
            lines += [f"- **{label}** ({prov}): {value}"]
        if b["aops"]:
            lines += ["- **AOPs including this key event:** " + "; ".join(
                f"AOP {a['aop_id']} ({a['role']}): {a['title']}" for a in b["aops"])]
        if b["lint"]:
            lines += ["- **Modularity check on the description:** " + " | ".join(b["lint"])]
        c = b["content"]
        lines += ["", f"**Measurability in the groups reported (Handbook 2I, AI-drafted):** "
                      f"{_measurability_text(c)}"]
        if c and c.uncertainties:
            lines += [f"**Uncertainties:** {c.uncertainties}"]
        for g in (c.groups if c else []):
            lines += [f"- {g.get('dimension')}: {g.get('term')} ({g.get('evidence') or 'no call'})"]
        if b["measurements"]:
            lines += ["", "**Measurement items named in the papers (quotes verified):**"]
            lines += [f"- {m['assay']} / {m['endpoint']} / {m['test_system']} "
                      f"[{m['pmcid']}] ({m['licence']}): \"{m['quote']}\""
                      for m in b["measurements"]]
        if b["references"]:
            lines += ["", "**Papers with statements about this event alone:** "
                      + "; ".join(b["references"])]
        lines += ["", *[f"- **{label}:** {HUMAN_ONLY_TEXT}" for label, _ in HUMAN_ONLY_FIELDS], ""]
    return lines


def ke_block_html(blocks: list[dict]) -> str:
    """The block as HTML (aopwiki_page.py). Every value is escaped here."""
    esc = _html.escape
    out = ['<p class="text-muted"><small>AOP-Wiki values are ingested and not assessed by '
           'Ponder. The measurability call and measurement items are AI-drafted from the '
           'retrieved papers, are not a rating of the event, and cannot be overridden.'
           '</small></p>']
    for b in blocks:
        out.append(f'<h5>{esc(b["side"].capitalize())} event: {esc(b["title"])}</h5><dl>')
        for label, value, prov in b["wiki"]:
            out.append(f'<dt>{esc(label)}</dt><dd>{esc(value)}<br>'
                       f'<small class="text-muted">{esc(prov)}</small></dd>')
        if b["aops"]:
            out.append("<dt>AOPs including this key event</dt><dd>" + "; ".join(
                f'<a href="{esc(a["url"])}" target="_blank" rel="noopener">AOP '
                f'{esc(a["aop_id"])}</a> ({esc(a["role"])}): {esc(a["title"])}'
                for a in b["aops"]) + "</dd>")
        if b["lint"]:
            out.append("<dt>Modularity check on the description</dt><dd>"
                       + esc(" | ".join(b["lint"])) + "</dd>")
        c = b["content"]
        out.append("<dt>Measurability in the groups reported (Handbook 2I, AI-drafted)</dt>"
                   f"<dd>{esc(_measurability_text(c))}")
        if c and c.uncertainties:
            out.append(f"<br><strong>Uncertainties:</strong> {esc(c.uncertainties)}")
        if c and c.groups:
            out.append("<ul>" + "".join(
                f'<li>{esc(g.get("dimension"))}: {esc(g.get("term"))} '
                f'({esc(g.get("evidence") or "no call")})</li>' for g in c.groups) + "</ul>")
        out.append("</dd>")
        if b["measurements"]:
            out.append("<dt>Measurement items named in the papers (quotes verified)</dt><dd><ul>"
                       + "".join(f'<li>{esc(m["assay"])} / {esc(m["endpoint"])} / '
                                 f'{esc(m["test_system"])} [{esc(m["pmcid"])}] '
                                 f'({esc(m["licence"])}): '
                                 f'&ldquo;{esc(m["quote"])}&rdquo;</li>' for m in b["measurements"])
                       + "</ul></dd>")
        if b["references"]:
            out.append("<dt>Papers with statements about this event alone</dt><dd>"
                       + esc("; ".join(b["references"])) + "</dd>")
        out += [f"<dt>{esc(label)}</dt><dd>{esc(HUMAN_ONLY_TEXT)}</dd>"
                for label, _ in HUMAN_ONLY_FIELDS]
        out.append("</dl>")
    return "".join(out)
