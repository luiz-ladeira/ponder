"""One vocabulary module and generator (NO-01, NO-02).

``terms``     the controlled vocabularies, stated once
``generate``  emits the Python enums, the TypeScript types and the prompt lists
``generated`` the emitted files, committed and checked for staleness by a test
"""

from .terms import (
    CONFIDENCE_CROSSWALK, SCHEMES, Concept, Scheme, as_confidence, notations,
    prompt_enum_list, scheme,
)

__all__ = ["CONFIDENCE_CROSSWALK", "Concept", "SCHEMES", "Scheme",
           "as_confidence", "notations", "prompt_enum_list", "scheme"]
