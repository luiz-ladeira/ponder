"""
Measurement uncertainty of a method, assembled from the quoted catalogue fields (plan 4.6).

Nothing is written or inferred here. Each line repeats a field the row already holds, and an
empty field reads "not reported". The text carries no rating.
"""

from __future__ import annotations

#: (label, field, unit field or None), in the order the plan lists them.
UNCERTAINTY_FIELDS: tuple[tuple[str, str, str | None], ...] = (
    ("Limit of detection", "limit_of_detection", "lod_unit"),
    ("Limit of quantification", "limit_of_quantification", "loq_unit"),
    ("Interference", "interference_note", None),
    ("Saturation", "saturation_note", None),
    ("Precision within assay", "precision_intra_assay", None),
    ("Precision between assays", "precision_inter_assay", None),
    ("Window of sensitivity", "window_of_sensitivity", None),
    ("Applicability domain", "applicability_domain", None),
    ("Demonstrated taxon", "demonstrated_taxon", None),
)


def measurement_uncertainty(method: dict) -> str:
    """One line per field of ``UNCERTAINTY_FIELDS``, quoted from ``method`` or "not reported"."""
    lines = []
    for label, field, unit in UNCERTAINTY_FIELDS:
        value = (method.get(field) or "").strip()
        if value and unit:
            value = f"{value} {(method.get(unit) or '').strip()}".strip()
        lines.append(f"{label}: {value or 'not reported'}")
    return "\n".join(lines)
