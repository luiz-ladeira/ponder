"""
The benchmark side of Ponder: what may be compared against AOP-Wiki, and what
AOP-Wiki's own assessment says.

This package has **no reverse dependency** on ``backend.assessment``,
``backend.retrieval`` or ``backend.agent`` and must keep none (roadmap S-02):
the benchmark is circular the moment a reference rating can reach a prompt, a
query, a bank-reuse decision or a roll-up. Everything here reads models and
records only.
"""

from .eligibility import (
    INELIGIBLE_CUSTOM_ENDPOINT,
    INELIGIBLE_USER_AOP,
    INELIGIBLE_USER_RELATIONSHIP,
    benchmark_eligibility_report,
    ker_id_is_benchmark_eligible,
    link_ineligibility_reasons,
    link_is_benchmark_eligible,
    lossy_field_manifest,
)

__all__ = [
    "INELIGIBLE_CUSTOM_ENDPOINT",
    "INELIGIBLE_USER_AOP",
    "INELIGIBLE_USER_RELATIONSHIP",
    "benchmark_eligibility_report",
    "ker_id_is_benchmark_eligible",
    "link_ineligibility_reasons",
    "link_is_benchmark_eligible",
    "lossy_field_manifest",
]
