"""Structural validation of an assembled AOP (NH-03).

The rules are the Developers\u2019 Handbook\u2019s own, and each is a property of
the PATHWAY rather than of any one event or relationship \u2014 which is why they
cannot be checked at the point an element is authored and need a pass over the
finished structure.

Every rule below answers one sentence of the task, and each is reported with
the elements it fired on so a reader can act on it:

``path``
    Every key event lies on a path from a molecular initiating event to an
    adverse outcome. An event that nothing reaches, or that reaches nothing,
    is not part of this pathway as assembled, whatever it is part of
    elsewhere.
``divergence`` / ``convergence``
    A branch is a legitimate AOP shape, but only from a shared MIE and only
    onto a shared AO. Two MIEs whose branches never meet are two AOPs sharing
    a page, and the Handbook treats them as such.
``cycle``
    An AOP is acyclic. A loop makes \u201cupstream\u201d undefined, and every
    rollup, every ordering and every export walks the structure as if it were
    not.
``level``
    One biological level of organisation per key event (the XSD allows one),
    and an adverse outcome at organ level or above \u2014 an AO defined at the
    molecular level is a key event that has been labelled as an outcome.
``ker_title``
    A relationship is titled \u201cX leads to Y\u201d, naming its own two events.
``short_name`` / ``title_template``
    AOP-Wiki\u2019s length limits, and the AOP title template.

A violation is a finding with a severity, not an exception: the point of the
pass is to list everything wrong at once, and raising on the first one makes
an author fix a structure one message at a time.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum

from backend.models.aop import (
    AopEvaluationRecord,
    AopKerLink,
    KeyEventRole,
)
from backend.models.xsd_types import BiologicalOrganizationLevel

#: AOP-Wiki's own limits. Named constants so a change is one edit and the
#: message quotes the number it enforced.
KE_SHORT_NAME_LIMIT = 80
AOP_SHORT_NAME_LIMIT = 120

#: Levels at or above organ, for the adverse-outcome rule. The ladder's order
#: is the XSD enumeration's order, which is the biological one.
_LADDER: tuple[str, ...] = tuple(lvl.value for lvl in BiologicalOrganizationLevel)
ORGAN_OR_HIGHER: tuple[str, ...] = _LADDER[_LADDER.index("Organ"):]

#: ``X leads to Y`` \u2014 AOP-Wiki's relationship title form.
_LEADS_TO = re.compile(r"^\s*(?P<up>.+?)\s+leads\s+to\s+(?P<dn>.+?)\s*$",
                       re.IGNORECASE)


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Violation:
    rule: str
    severity: Severity
    message: str
    elements: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return {"rule": self.rule, "severity": self.severity.value,
                "message": self.message, "elements": list(self.elements)}


@dataclass
class StructureReport:
    violations: list[Violation] = field(default_factory=list)

    def errors(self) -> list[Violation]:
        return [v for v in self.violations if v.severity is Severity.ERROR]

    def valid(self) -> bool:
        return not self.errors()

    def rules_fired(self) -> set[str]:
        return {v.rule for v in self.violations}

    def as_dict(self) -> dict:
        return {"valid": self.valid(),
                "violations": [v.as_dict() for v in self.violations],
                "n_errors": len(self.errors())}


def _edges(record: AopEvaluationRecord) -> list[tuple[str, str, AopKerLink]]:
    return [(link.upstream_ke_id, link.downstream_ke_id, link)
            for link in record.ker_links
            if link.upstream_ke_id and link.downstream_ke_id]


def _roles(record: AopEvaluationRecord) -> dict[str, KeyEventRole]:
    return {ke.id: ke.role for ke in record.key_events}


def _reachable(start: set[str], adjacency: dict[str, set[str]]) -> set[str]:
    seen: set[str] = set()
    stack = list(start)
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(adjacency.get(node, set()) - seen)
    return seen


def _has_cycle(nodes: set[str], forward: dict[str, set[str]]) -> list[str]:
    """Depth-first search returning one cycle's nodes, or an empty list."""
    colour: dict[str, int] = defaultdict(int)       # 0 unseen, 1 open, 2 closed
    stack: list[str] = []

    def walk(node: str) -> list[str]:
        colour[node] = 1
        stack.append(node)
        for nxt in sorted(forward.get(node, ())):
            if colour[nxt] == 1:
                return stack[stack.index(nxt):] + [nxt]
            if colour[nxt] == 0:
                found = walk(nxt)
                if found:
                    return found
        colour[node] = 2
        stack.pop()
        return []

    for node in sorted(nodes):
        if colour[node] == 0:
            found = walk(node)
            if found:
                return found
    return []


def validate_structure(record: AopEvaluationRecord) -> StructureReport:
    """Every structural rule, over one assembled AOP."""
    report = StructureReport()
    roles = _roles(record)
    edges = _edges(record)
    nodes = set(roles) | {n for e in edges for n in e[:2]}
    forward: dict[str, set[str]] = defaultdict(set)
    backward: dict[str, set[str]] = defaultdict(set)
    for up, dn, _link in edges:
        forward[up].add(dn)
        backward[dn].add(up)

    mies = {ke_id for ke_id, role in roles.items() if role is KeyEventRole.MIE}
    aos = {ke_id for ke_id, role in roles.items() if role is KeyEventRole.AO}

    # ── MIE and AO present at all ────────────────────────────────────────
    if not mies:
        report.violations.append(Violation(
            "path", Severity.ERROR,
            "This AOP declares no molecular initiating event, so no key event "
            "can be shown to lie on a path from one."))
    if not aos:
        report.violations.append(Violation(
            "path", Severity.ERROR,
            "This AOP declares no adverse outcome, so no key event can be "
            "shown to lie on a path to one."))

    # ── cycles, before any path walk ─────────────────────────────────────
    cycle = _has_cycle(nodes, forward)
    if cycle:
        report.violations.append(Violation(
            "cycle", Severity.ERROR,
            "The relationships form a loop (" + " \u2192 ".join(cycle) + "). An "
            "AOP is acyclic: with a loop, \u201cupstream\u201d has no meaning and "
            "every ordering and export walks the structure as though it did.",
            tuple(cycle)))

    # ── every KE on a solid MIE \u2192 AO path ─────────────────────────────
    if mies and aos and not cycle:
        from_mie = _reachable(mies, forward)
        to_ao = _reachable(aos, backward)
        on_path = from_mie & to_ao
        stranded = sorted(nodes - on_path)
        if stranded:
            report.violations.append(Violation(
                "path", Severity.ERROR,
                f"{len(stranded)} key event(s) do not lie on a path from a "
                f"molecular initiating event to an adverse outcome: "
                f"{', '.join(stranded)}. An event nothing reaches, or that "
                f"reaches nothing, is not part of this pathway as assembled.",
                tuple(stranded)))

    # ── divergence only from a common MIE, convergence onto a common AO ──
    if len(mies) > 1 and not cycle:
        reach = {mie: _reachable({mie}, forward) for mie in sorted(mies)}
        shared = set.intersection(*reach.values()) if reach else set()
        if not shared:
            report.violations.append(Violation(
                "divergence", Severity.ERROR,
                "This AOP has " + str(len(mies)) + " molecular initiating "
                "events whose branches never meet. Divergence is allowed from "
                "a shared initiating event; two branches that share nothing "
                "are two AOPs on one page.",
                tuple(sorted(mies))))
    if len(aos) > 1 and not cycle:
        reach = {ao: _reachable({ao}, backward) for ao in sorted(aos)}
        shared = set.intersection(*reach.values()) if reach else set()
        if not shared:
            report.violations.append(Violation(
                "convergence", Severity.ERROR,
                "This AOP has " + str(len(aos)) + " adverse outcomes with no "
                "common upstream key event. Convergence is allowed onto a "
                "shared outcome; outcomes that share no ancestor belong to "
                "different pathways.",
                tuple(sorted(aos))))

    # ── one level per key event; an AO at organ level or above ───────────
    for ke in record.key_events:
        if not ke.level:
            report.violations.append(Violation(
                "level", Severity.ERROR,
                f"Key event {ke.id} ({ke.title}) states no level of "
                f"biological organisation. Every key event carries exactly "
                f"one; without it the relationship's level span cannot be "
                f"read and the pathway cannot be laid out.",
                (ke.id,)))
        elif ke.role is KeyEventRole.AO and ke.level not in ORGAN_OR_HIGHER:
            report.violations.append(Violation(
                "level", Severity.ERROR,
                f"The adverse outcome {ke.id} ({ke.title}) is declared at the "
                f"{ke.level} level. An adverse outcome is at organ level or "
                f"above \u2014 one defined lower is a key event that has been "
                f"labelled as an outcome.",
                (ke.id,)))
        if len(ke.short_name or "") > KE_SHORT_NAME_LIMIT:
            report.violations.append(Violation(
                "short_name", Severity.ERROR,
                f"The short name of key event {ke.id} is "
                f"{len(ke.short_name)} characters; AOP-Wiki allows "
                f"{KE_SHORT_NAME_LIMIT}.",
                (ke.id,)))

    # ── relationship titles ──────────────────────────────────────────────
    for link in record.ker_links:
        up, dn = record.link_endpoints(link)
        title = (link.title or "").strip()
        if not title:
            report.violations.append(Violation(
                "ker_title", Severity.WARNING,
                f"Relationship {link.ker_id} has no title. AOP-Wiki titles a "
                f"relationship \u201cX leads to Y\u201d, which is what makes a "
                f"list of relationships readable on its own.",
                (link.ker_id,)))
            continue
        match = _LEADS_TO.match(title)
        if not match:
            report.violations.append(Violation(
                "ker_title", Severity.ERROR,
                f"Relationship {link.ker_id} is titled \u201c{title}\u201d. The "
                f"form is \u201cX leads to Y\u201d, naming the upstream event "
                f"then the downstream one.",
                (link.ker_id,)))
            continue
        if up and dn:
            named = (match.group("up").strip().lower(),
                     match.group("dn").strip().lower())
            expected = (up.title.strip().lower(), dn.title.strip().lower())
            if named != expected:
                report.violations.append(Violation(
                    "ker_title", Severity.WARNING,
                    f"Relationship {link.ker_id} is titled \u201c{title}\u201d but "
                    f"links \u201c{up.title}\u201d to \u201c{dn.title}\u201d. The "
                    f"title names the pair, so a mismatch is read as a "
                    f"different relationship.",
                    (link.ker_id,)))

    # ── the AOP title template ───────────────────────────────────────────
    report.violations.extend(_title_violations(record, mies, aos))
    return report


def _title_violations(record: AopEvaluationRecord, mies: set[str],
                      aos: set[str]) -> list[Violation]:
    """AOP-Wiki's title template: the initiating event leading to the outcome.

    Checked as a template and not as a string match: authors write
    \u201cleading to\u201d, \u201cleads to\u201d and \u201cresulting in\u201d, and a rule
    that only accepted one of them would be a rule about punctuation.
    """
    out: list[Violation] = []
    title = (record.title or "").strip()
    if not title:
        out.append(Violation("title_template", Severity.ERROR,
                             "This AOP has no title."))
        return out
    if len(record.short_name or "") > AOP_SHORT_NAME_LIMIT:
        out.append(Violation(
            "short_name", Severity.ERROR,
            f"The AOP short name is {len(record.short_name)} characters; "
            f"AOP-Wiki allows {AOP_SHORT_NAME_LIMIT}."))
    joiner = re.search(r"\b(leading to|leads to|resulting in|results in)\b",
                       title, re.IGNORECASE)
    if not joiner:
        out.append(Violation(
            "title_template", Severity.WARNING,
            f"The title \u201c{title}\u201d does not follow AOP-Wiki\u2019s "
            f"template, which names the initiating event and the adverse "
            f"outcome: \u201c<initiating event> leading to <adverse outcome>\u201d."))
    return out


def readiness_blockers(record: AopEvaluationRecord) -> list[str]:
    """Why this AOP cannot be exported yet, in the reader's words.

    Export readiness is a narrower question than structural validity: an AOP
    with a title that does not follow the template exports perfectly well, and
    one whose relationships are half assessed exports a document whose weight
    of evidence sections are empty.
    """
    blockers: list[str] = []
    if not record.key_events:
        blockers.append("It has no key events.")
    if not record.ker_links:
        blockers.append("It has no relationships.")
    pending = [link.ker_id for link in record.ker_links if not link.is_assessed()]
    if pending:
        blockers.append(
            f"{len(pending)} relationship(s) are not assessed "
            f"({', '.join(pending[:5])}{'\u2026' if len(pending) > 5 else ''}).")
    report = validate_structure(record)
    for violation in report.errors():
        if violation.rule in ("path", "cycle", "level", "divergence",
                              "convergence"):
            blockers.append(violation.message)
    return blockers


__all__ = ["AOP_SHORT_NAME_LIMIT", "KE_SHORT_NAME_LIMIT", "ORGAN_OR_HIGHER",
           "Severity", "StructureReport", "Violation", "readiness_blockers",
           "validate_structure"]
