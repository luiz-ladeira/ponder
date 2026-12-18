"""
The field lists the extraction prompt and the catalogue must agree on.

One home for them so prompt.py (what the model may return) and methods.py (what the
store accepts) cannot drift apart. This module imports nothing, so both can import it without a
cycle. tests/unit/test_catalogue_units.py keeps the two views in step.

The catalogue is study-agnostic: every field here describes a method, none describes a run of it.
"""

from __future__ import annotations

#: How a performance figure was obtained. Closed: the extractor fills it only when the quoted
#: sentence shows it (a cited reference, a kit insert); otherwise it stays empty.
PERFORMANCE_BASES: tuple[str, ...] = ("determined_here", "cited_from_source", "manufacturer_stated")

#: Whether the method was demonstrated in the taxon of the key event. A person sets it.
DOMAIN_MATCHES: tuple[str, ...] = ("match", "mismatch", "unknown")

#: How a method is validated. A person picks it. Empty means not recorded; unknown is a
#: recorded answer and the two are never merged.
VALIDATION_STATES: tuple[str, ...] = (
    "oecd_tg", "iso_or_cen", "validated_not_tg", "published_method", "single_use", "unknown")

#: Fields an extraction fills from a quoted sentence. Each keeps its own quote.
#: controls is the controls the METHOD requires, never the controls one run used.
QUOTED_FIELDS: tuple[str, ...] = (
    "measurement_principle", "analyte", "sample_matrix", "limit_of_detection",
    "limit_of_quantification", "controls", "test_guideline",
    "lod_unit", "loq_unit", "uloq", "uloq_unit", "dynamic_range", "dynamic_range_unit",
    "readout_unit",
    "lod_basis", "loq_basis", "uloq_basis",
    "saturation_note", "interference_note", "applicability_domain",
    "precision_intra_assay", "precision_inter_assay",
    "tg_number", "demonstrated_taxon",
    # Migration 51. The life stage or period in which the method works, as the source states it.
    "window_of_sensitivity",
)

#: The quoted fields added after migration 47 (migrations 50 and 51 add their columns).
QUOTED_FIELDS_NEW: tuple[str, ...] = QUOTED_FIELDS[14:]

#: New method-level columns a person sets; an extraction never writes them. The last four are
#: migration 51: the Methods2AOP method type and complexity, and the assay term from OBI or BAO.
HUMAN_FIELDS: tuple[str, ...] = (
    "tg_version", "gd_number", "domain_match",
    "method_type", "complexity_level", "assay_term_id", "assay_term_label")

#: Fields whose value must be one of a list (the empty string is always allowed).
CLOSED_VALUES: dict[str, tuple[str, ...]] = {
    "lod_basis": PERFORMANCE_BASES, "loq_basis": PERFORMANCE_BASES,
    "uloq_basis": PERFORMANCE_BASES,
    "domain_match": DOMAIN_MATCHES, "validation_state": VALIDATION_STATES,
}


def closed_ok(field: str, value: str) -> bool:
    """False when field is a closed list and value is neither empty nor on it."""
    allowed = CLOSED_VALUES.get(field)
    return allowed is None or not value or value in allowed
