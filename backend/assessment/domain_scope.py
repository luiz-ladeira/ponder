"""
Authored-domain scoping for empirical concordance (Handbook §3G-ii).

Ponder deliberately assesses a KER as a REUSABLE MECHANISTIC MODULE: the search
query builder is instructed to discard AOP-specific organ/tissue/species/life-stage
scoping, because the same molecular link recurs across many AOPs. That is a
defensible stance, but it has a consequence for the empirical axis.

Empirical support is a judgement about CONCORDANCE between the two KEs. The
Handbook's descriptors count "studies showing dependent change in BOTH events
following exposure to a specific stressor". A study drawn from outside the KER's
authored applicability domain can inform the mechanism-wide picture, but it cannot
establish — or refute — concordance *within the domain the KER authors declared*.
Scoring an out-of-domain record as a concordance violation conflates "this KER does
not hold here" with "this is not a test of this KER".

This module tags each per-species study record against the authored AOP-Wiki
applicability (taxonomic / sex / life-stage terms), deterministically and without
an LLM call, so the empirical prompt and the report can keep the two populations
visibly apart.

It also exposes the Handbook's own counting unit (``handbook_empirical_counts``):
the number of distinct stressors with a study showing dependent change in BOTH
KEs. That is the quantity the empirical descriptors are written against, and it is
NOT the number of retrieved sources.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.models.evaluation import StudyEvidenceRecord
from backend.models.xsd_types import ApplicabilityRecord, canonical_sex

IN_DOMAIN = "in-domain"
OUT_OF_DOMAIN = "out-of-domain"
UNDETERMINED = "undetermined"


# Common-name ↔ scientific-name synonyms needed to match a free-text species
# string from a paper against an AOP-Wiki taxonomy term. Deliberately small and
# curated: this is a string-matching aid, NOT a taxonomy backbone. Anything not
# listed falls through to token matching and, failing that, to UNDETERMINED
# rather than being guessed.
_SPECIES_SYNONYMS: dict[str, set[str]] = {
    "fathead minnow": {"pimephales promelas", "pimephales", "fathead minnow", "fhm"},
    "zebrafish": {"danio rerio", "danio", "zebrafish", "zebra fish"},
    "japanese medaka": {"oryzias latipes", "medaka", "japanese medaka"},
    "rainbow trout": {"oncorhynchus mykiss", "rainbow trout"},
    "mouse": {"mus musculus", "mouse", "mice", "murine"},
    "rat": {"rattus norvegicus", "rat", "rats"},
    "human": {"homo sapiens", "human", "humans", "man", "men", "women", "patient", "patients"},
    "dromedary camel": {"camelus dromedarius", "dromedary camel", "camel", "camels"},
    "chicken": {"gallus gallus", "chicken", "chickens", "hen", "hens"},
    "frog": {"xenopus laevis", "xenopus", "frog", "frogs"},
}

# Reverse index: every alias → its canonical group key.
_ALIAS_TO_GROUP: dict[str, str] = {
    alias: group for group, aliases in _SPECIES_SYNONYMS.items() for alias in aliases
}


def _norm(s: str | None) -> str:
    return " ".join((s or "").strip().lower().replace("(", " ").replace(")", " ").split())


def species_group(term: str | None) -> str | None:
    """Map a species string onto a curated group key, or None if unrecognised."""
    t = _norm(term)
    if not t:
        return None
    if t in _ALIAS_TO_GROUP:
        return _ALIAS_TO_GROUP[t]
    # Substring pass: paper strings are often qualified ("adult female rats",
    # "male C57BL/6 mice", "Danio rerio larvae").
    for alias, group in _ALIAS_TO_GROUP.items():
        if alias in t or t in alias:
            return group
    return None


@dataclass
class AuthoredDomain:
    """The KER's applicability domain as declared by its AOP-Wiki authors."""
    taxa: list[str] = field(default_factory=list)          # display names
    taxa_groups: set[str] = field(default_factory=set)     # resolved group keys
    sexes: set[str] = field(default_factory=set)           # canonical XSD sex terms
    life_stages: list[str] = field(default_factory=list)
    unresolved_taxa: list[str] = field(default_factory=list)  # GUIDs with no name

    @property
    def is_empty(self) -> bool:
        """True when the authors declared no applicability at all."""
        return not (self.taxa or self.sexes or self.life_stages)

    def summary(self) -> str:
        """One-line human-readable rendering for reports and prompts."""
        if self.is_empty:
            return "not declared by the KER authors"
        bits = []
        if self.taxa:
            bits.append("taxa: " + ", ".join(self.taxa))
        if self.sexes:
            bits.append("sex: " + ", ".join(sorted(self.sexes)))
        if self.life_stages:
            bits.append("life stage: " + ", ".join(self.life_stages))
        return "; ".join(bits)


def authored_domain(applicability: ApplicabilityRecord | None) -> AuthoredDomain:
    """Build the authored domain from an AOP-Wiki ApplicabilityRecord."""
    d = AuthoredDomain()
    if applicability is None:
        return d
    for tx in applicability.taxonomy:
        name = (tx.taxonomy_name or "").strip()
        if not name:
            d.unresolved_taxa.append(tx.taxonomy_id)
            continue
        label = name
        if tx.taxonomy_source_id:
            label = f"{name} ({tx.taxonomy_source_id})"
        d.taxa.append(label)
        g = species_group(name)
        if g:
            d.taxa_groups.add(g)
    for s in applicability.sex:
        c = canonical_sex(s.sex)
        if c:
            d.sexes.add(c)
    for ls in applicability.life_stage:
        if (ls.life_stage or "").strip():
            d.life_stages.append(ls.life_stage.strip())
    return d


def group_label(row: dict) -> str:
    """Render one concordance row's group: species, sex and life stage.

    Concordance is now reported per species + sex + life stage, because a pattern
    that holds in adult males and fails in juveniles is two findings and the
    species-only key loses the one a reader needs. An unreported sex or life stage
    is omitted from the label rather than printed as "unspecified" for every row —
    the Methods not stating it is not a property of the group — but it is never
    replaced with an assumed default.

    Accepts the older species-only rows unchanged, so stored records keep rendering.
    """
    species = str(row.get("species", "") or "").strip()
    bits = []
    for key in ("sex", "life_stage"):
        value = str(row.get(key, "") or "").strip()
        if value and value.lower() not in ("unspecified", "not stated", "unknown",
                                           "not reported", "none"):
            bits.append(value)
    return f"{species} ({', '.join(bits)})" if bits else species


def classify_record(
    rec: StudyEvidenceRecord, domain: AuthoredDomain,
) -> tuple[str, str]:
    """
    Tag one study record against the authored domain.

    Returns ``(scope, basis)``. Conservative by construction: a record is only
    called OUT_OF_DOMAIN when its species is recognised AND the authored taxa are
    recognised AND they disagree. Anything unrecognised is UNDETERMINED, never
    guessed — an unrecognised species must not be silently treated as a
    concordance test of the authored domain, nor silently excluded from it.
    """
    if domain.is_empty:
        return UNDETERMINED, "KER authors declared no applicability domain"

    rec_group = species_group(rec.species)
    if not domain.taxa_groups:
        return UNDETERMINED, (
            "authored taxa could not be resolved to comparable terms "
            f"({', '.join(domain.taxa) or 'none'})"
        )
    if rec_group is None:
        return UNDETERMINED, f"record species {rec.species!r} not recognised"

    if rec_group not in domain.taxa_groups:
        return OUT_OF_DOMAIN, (
            f"{rec.species} is outside the authored taxa ({', '.join(domain.taxa)})"
        )

    # Taxon matches; sex is a secondary discriminator when the authors named one.
    rec_sex = canonical_sex(rec.sex)
    if domain.sexes and rec_sex and rec_sex not in domain.sexes | {"Mixed"}:
        return OUT_OF_DOMAIN, (
            f"{rec.species} matches the authored taxa but sex {rec_sex} is outside "
            f"the authored sex applicability ({', '.join(sorted(domain.sexes))})"
        )
    return IN_DOMAIN, f"{rec.species} matches the authored taxa"


def tag_records(
    records: list[StudyEvidenceRecord], domain: AuthoredDomain,
) -> list[StudyEvidenceRecord]:
    """Annotate records in place with ``domain_scope`` / ``domain_basis``."""
    for rec in records:
        scope, basis = classify_record(rec, domain)
        rec.domain_scope = scope
        rec.domain_basis = basis
    return records


def _norm_arm(arm: str | None) -> str:
    """Normalise an experimental-arm label for comparison (case/space/punctuation)."""
    return " ".join((arm or "").strip().lower().replace(",", " ").replace(";", " ").split())


def same_arm(rec: StudyEvidenceRecord) -> bool | None:
    """
    Were the upstream and downstream measurements taken in the SAME experimental
    arm? True/False when both arms are reported, None when either is missing.
    """
    up, dn = _norm_arm(rec.up_arm), _norm_arm(rec.dn_arm)
    if not up or not dn:
        return None
    if up == dn:
        return True
    # Tolerate one label being a qualified form of the other ("10 mg/kg" vs
    # "10 mg/kg 28 d"): a containment match is the same arm described in more
    # detail, not a different group.
    return up in dn or dn in up


def concordance_unit(rec: StudyEvidenceRecord) -> str:
    """
    Classify this record against the Handbook's counting unit.

    Returns:
      "both"         - dependent change measured in BOTH KEs in the SAME arm
      "undetermined" - both KEs changed, but the arms cannot be matched (one or
                       both unreported, or they differ)
      "no"           - at least one KE did not change

    The Handbook's empirical descriptors count "studies showing dependent change in
    BOTH events following exposure to a specific stressor". Two measurements from
    two different experiments in one paper are not such a study, and a paper that
    does not say which group a measurement came from has not established that they
    are one (audit finding A8). Undetermined records are counted and reported
    separately rather than silently credited.
    """
    if not (rec.up_effect and rec.dn_effect):
        return "no"
    matched = same_arm(rec)
    if matched is True:
        return "both"
    return "undetermined"


def dependent_change_in_both(rec: StudyEvidenceRecord) -> bool:
    """
    Did this study show dependent change in BOTH KEs, in the same experimental arm?

    This is the unit the Handbook's empirical descriptors are written against
    ("Multiple studies showing dependent change in BOTH events following exposure
    to a wide range of specific stressors"). A record where the upstream KE was
    unaffected while the downstream KE changed is NOT such a study, and neither is
    one whose two measurements come from different arms or whose arms are not
    reported — those are ``concordance_unit() == "undetermined"``.
    """
    return concordance_unit(rec) == "both"


def handbook_empirical_counts(records: list[StudyEvidenceRecord]) -> dict[str, int]:
    """
    Count the Handbook's unit, split by authored-domain scope.

    Returns distinct-stressor counts for studies showing dependent change in both
    KEs, plus record totals per scope. These are reported for audit; they do NOT
    set the empirical rating, which stays a reasoned descriptor match.
    """
    def _stressors(rs: list[StudyEvidenceRecord]) -> int:
        return len({(r.stressor or r.pmcid or "").strip().lower()
                    for r in rs if dependent_change_in_both(r)})

    def _stressors_undetermined(rs: list[StudyEvidenceRecord]) -> int:
        return len({(r.stressor or r.pmcid or "").strip().lower()
                    for r in rs if concordance_unit(r) == "undetermined"})

    in_dom = [r for r in records if r.domain_scope == IN_DOMAIN]
    out_dom = [r for r in records if r.domain_scope == OUT_OF_DOMAIN]
    undet = [r for r in records if r.domain_scope not in (IN_DOMAIN, OUT_OF_DOMAIN)]
    return {
        "records_total": len(records),
        "records_in_domain": len(in_dom),
        "records_out_of_domain": len(out_dom),
        "records_undetermined": len(undet),
        "stressors_dependent_change_both_in_domain": _stressors(in_dom),
        "stressors_dependent_change_both_any_scope": _stressors(records),
        # Both KEs changed but the two measurements could not be placed in the same
        # experimental arm (A8). Reported separately: these are neither evidence of
        # concordance nor evidence against it.
        "records_arm_undetermined": sum(
            1 for r in records if concordance_unit(r) == "undetermined"
        ),
        "stressors_arm_undetermined_in_domain": _stressors_undetermined(in_dom),
    }
