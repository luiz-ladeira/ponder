"""
NO-08: a report shows a label with its linked id, and ends with a Terms appendix.

The rule that makes the appendix worth having: **it lists exactly the terms the
report uses**. Not every term in the vocabulary, which would be a glossary
nobody reads, and not a subset chosen by hand, which goes stale. The appendix is
collected from the rendering itself, so a term rendered is a term listed and a
term listed is a term rendered.

A rendered term is ``label (ID)`` with the id linked to its IRI. The label alone
is ambiguous across ontologies; the id alone is unreadable.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.ontology.curies import UnknownPrefix, to_iri


@dataclass
class TermCollector:
    """Renders terms and remembers exactly which ones were rendered."""

    used: dict[str, dict] = field(default_factory=dict)

    def render(self, *, label: str, curie: str | None = None,
               iri: str | None = None, ontology: str = "",
               free_text: str = "") -> str:
        """``label (CURIE)`` as Markdown, with the id linked to its IRI.

        A value with no term renders as the label alone, marked as unmapped:
        the reader needs to see that it was never resolved, and an invented id
        would hide that.
        """
        if not curie:
            text = (label or free_text or "").strip()
            if text:
                self.used.setdefault(f"free:{text}", {
                    "label": text, "curie": None, "iri": None, "ontology": "",
                    "mapped": False})
            return f"{text} (unmapped)" if text else ""
        resolved = iri or _safe_iri(curie)
        self.used[curie] = {"label": label, "curie": curie, "iri": resolved,
                            "ontology": ontology or curie.split(":")[0],
                            "mapped": True}
        linked = f"[{curie}]({resolved})" if resolved else curie
        return f"{label} ({linked})" if label else linked

    def render_vocabulary(self, *, scheme: str, notation: str, label: str = "") -> str:
        """A Ponder SKOS term: no IRI to link, so the notation is shown plainly."""
        key = f"{scheme}:{notation}"
        self.used[key] = {"label": label or notation, "curie": key, "iri": None,
                          "ontology": f"Ponder {scheme}", "mapped": True}
        return f"{label or notation} (`{notation}`)"

    # ── the appendix ────────────────────────────────────────────────────────
    def terms(self) -> list[dict]:
        return [self.used[key] for key in sorted(self.used)]

    def appendix(self, *, title: str = "Terms") -> str:
        """The appendix, listing exactly the terms rendered above it."""
        if not self.used:
            return f"## {title}\n\nNo controlled term was used in this report.\n"
        lines = [f"## {title}", "",
                 "| term | id | ontology |", "|---|---|---|"]
        for entry in self.terms():
            identifier = entry["curie"] or ""
            if entry["iri"]:
                identifier = f"[{entry['curie']}]({entry['iri']})"
            elif entry["curie"] and entry["curie"].startswith("free:"):
                identifier = "unmapped"
            lines.append(f"| {entry['label']} | {identifier} | "
                         f"{entry['ontology'] or '—'} |")
        lines.append("")
        return "\n".join(lines)


def _safe_iri(curie: str) -> str:
    try:
        return to_iri(curie)
    except (UnknownPrefix, ValueError):
        return ""
