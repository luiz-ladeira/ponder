"""The modularity lint for key event and relationship descriptions (NH-04).

Modularity is the property that makes an AOP reusable: a key event describes
one measurable change at one level of biological organisation, and says
nothing about what caused it, what follows it, or which pathway it is being
used in today. A relationship describes the link between ITS two events and
no others. The Developers\u2019 Handbook states both as authoring rules, and
AOP-Wiki\u2019s own reuse of events across AOPs is what they protect: an event
whose description names the AOP it was written for cannot be used by the next
AOP without being rewritten, and an event that frames itself around a stressor
has stopped being a key event and become a finding about that stressor.

The lint is deliberately a flag and not a refusal. A description can
legitimately name another event \u2014 \u201cdistinct from apoptosis\u201d is a
clarification, not a dependency \u2014 so the author answers the flag. What they
cannot do is ignore it: :func:`unresolved` is read by the Ponder sign-off
(NA-23), which refuses to sign a record that still carries an unanswered flag.

Every rule returns the span it fired on, because a lint that says \u201cthis
mentions another key event\u201d without saying where is a lint nobody acts on.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum


class LintRule(str, Enum):
    NAMES_OTHER_EVENTS = "names_other_events"
    MIE_AO_WORDING = "mie_ao_wording"
    STRESSOR_FRAMING = "stressor_framing"
    THRESHOLD_WORDING = "threshold_wording"
    OUTSIDE_THE_PAIR = "outside_the_pair"


#: What each rule means, in the sentence the author sees. Written as the
#: authoring rule rather than as the regular expression that found it.
RULE_TEXT: dict[LintRule, str] = {
    LintRule.NAMES_OTHER_EVENTS: (
        "This description names another key event, relationship or AOP. A key "
        "event is reused by AOPs that have not been written yet, so it "
        "describes its own change and leaves the ordering to the pathway."),
    LintRule.MIE_AO_WORDING: (
        "This description calls the event a molecular initiating event or an "
        "adverse outcome. Those are roles the event holds IN ONE AOP, not "
        "properties of the event: the same event is an MIE in one pathway and "
        "an intermediate key event in another."),
    LintRule.STRESSOR_FRAMING: (
        "This description is framed around a stressor. A key event is a "
        "measurable biological change, whatever caused it; naming the "
        "chemical here ties the event to one assessment and makes it unusable "
        "in the next."),
    LintRule.THRESHOLD_WORDING: (
        "This description states a threshold, a dose or a cut-off. Those "
        "belong to the evidence for a relationship, not to the definition of "
        "the event, and a number written here is read as a defining property "
        "of the event by everything downstream."),
    LintRule.OUTSIDE_THE_PAIR: (
        "This relationship description refers to a key event outside its own "
        "pair. A relationship is the link between its upstream and downstream "
        "event; a third event mentioned here belongs in the AOP\u2019s own "
        "narrative."),
}

_KE_REFERENCE = re.compile(
    r"\b(?:KE|key[ -]event|KER|key[ -]event[ -]relationship|AOP)\s*[#:]?\s*\d+\b",
    re.IGNORECASE)
_MIE_AO = re.compile(
    r"\b(molecular initiating event|adverse outcome|\bMIE\b|\bAO\b)\b")
_STRESSOR = re.compile(
    r"\b(exposure to|treatment with|administration of|dosed with|"
    r"following exposure|after treatment)\b", re.IGNORECASE)
_THRESHOLD = re.compile(
    r"\b(threshold|cut[- ]?off|NOAEL|LOAEL|BMD\w*|EC\d+|IC\d+|LD\d+|"
    r"\d+(?:\.\d+)?\s*(?:mg/kg|\u00b5M|uM|nM|mM|ppm|mg/L)|"
    r"(?:above|below|exceeds?|greater than|less than)\s+\d)\b",
    re.IGNORECASE)


@dataclass(frozen=True)
class LintFlag:
    rule: LintRule
    quote: str
    message: str
    #: Set when the author has answered the flag. The answer is kept with the
    #: flag rather than deleting it: \u201cthis was raised and justified\u201d is a
    #: different record from \u201cthis was never raised\u201d.
    resolution: str = ""

    @property
    def resolved(self) -> bool:
        return bool(self.resolution.strip())

    def as_dict(self) -> dict:
        return {"rule": self.rule.value, "quote": self.quote,
                "message": self.message, "resolution": self.resolution,
                "resolved": self.resolved}


@dataclass
class LintReport:
    subject: str                      # "ke" | "ker"
    subject_id: str = ""
    flags: list[LintFlag] = field(default_factory=list)

    def unresolved(self) -> list[LintFlag]:
        return [f for f in self.flags if not f.resolved]

    def clean(self) -> bool:
        return not self.unresolved()

    def as_dict(self) -> dict:
        return {"subject": self.subject, "subject_id": self.subject_id,
                "flags": [f.as_dict() for f in self.flags],
                "unresolved": len(self.unresolved())}


def _flag(rule: LintRule, match: re.Match) -> LintFlag:
    return LintFlag(rule=rule, quote=match.group(0), message=RULE_TEXT[rule])


def lint_key_event(description: str, *, title: str = "",
                   subject_id: str = "") -> LintReport:
    """Flag a key event description that is not modular.

    The title is linted with the description, because \u201cDecreased
    testosterone, leading to reduced fertility\u201d is the same defect in the
    field a reader sees first.
    """
    text = f"{title}\n{description}" if title else (description or "")
    report = LintReport(subject="ke", subject_id=subject_id)
    for rule, pattern in ((LintRule.NAMES_OTHER_EVENTS, _KE_REFERENCE),
                          (LintRule.MIE_AO_WORDING, _MIE_AO),
                          (LintRule.STRESSOR_FRAMING, _STRESSOR),
                          (LintRule.THRESHOLD_WORDING, _THRESHOLD)):
        match = pattern.search(text)
        if match:
            report.flags.append(_flag(rule, match))
    return report


def lint_relationship(description: str, *, upstream_title: str = "",
                      downstream_title: str = "",
                      other_event_titles: list[str] | None = None,
                      subject_id: str = "") -> LintReport:
    """Flag a relationship description that reaches outside its own pair.

    ``other_event_titles`` are the events of the AOP this relationship sits
    in, minus its own two. A title match is used rather than a numeric
    reference alone because a user-authored event has no AOP-Wiki number to
    cite and is named in prose instead.
    """
    text = description or ""
    report = LintReport(subject="ker", subject_id=subject_id)
    match = _KE_REFERENCE.search(text)
    if match:
        report.flags.append(_flag(LintRule.OUTSIDE_THE_PAIR, match))
    own = {t.strip().lower() for t in (upstream_title, downstream_title) if t}
    for other in other_event_titles or []:
        name = (other or "").strip()
        if not name or name.lower() in own:
            continue
        found = re.search(re.escape(name), text, re.IGNORECASE)
        if found:
            report.flags.append(_flag(LintRule.OUTSIDE_THE_PAIR, found))
            break
    return report


def flags_from_payload(raw: list[dict] | None) -> list[LintFlag]:
    """Rebuild stored flags, keeping the resolutions the author wrote."""
    out: list[LintFlag] = []
    for item in raw or []:
        try:
            rule = LintRule(item.get("rule", ""))
        except ValueError:
            continue
        out.append(LintFlag(rule=rule, quote=item.get("quote", ""),
                            message=item.get("message", RULE_TEXT[rule]),
                            resolution=item.get("resolution", "")))
    return out


class SignOffBlocked(RuntimeError):
    """Ponder sign-off refused while a modularity flag is unanswered."""


def assert_sign_off_allowed(report: LintReport) -> None:
    """The NH-04 gate. Called by the sign-off path (NA-23), nowhere else.

    NA-23\u2019s ``PonderStatus.sign_off`` is the only writer of a sign-off, so
    the gate belongs immediately before it. Phase 3 built that record; this
    function is the predicate it calls, kept here so the rule and the lint
    that produces it stay in one module.
    """
    open_flags = report.unresolved()
    if not open_flags:
        return
    rules = ", ".join(sorted({f.rule.value for f in open_flags}))
    raise SignOffBlocked(
        f"{len(open_flags)} modularity flag(s) are unanswered ({rules}). "
        f"Answer each one \u2014 a short justification is an answer \u2014 before "
        f"signing this off in Ponder.")


__all__ = ["LintFlag", "LintReport", "LintRule", "RULE_TEXT", "SignOffBlocked",
           "assert_sign_off_allowed", "flags_from_payload", "lint_key_event",
           "lint_relationship"]
