# Method-reporting frameworks the catalogue should speak to (NM-09)

*Written 2026-12-11, data-steward lane. P3 in the plan; this is the reference
pass, not the mapping. The OHT 201 mapping itself is v2.*

## OHT 201, "Intermediate effects"

What it is, from the OECD's own description of the Harmonised Templates: the
OHTs are standard data formats for reporting information on chemicals, usable
as specifications for data entry screens in systems such as IUCLID, and
template No. 201 covers non-apical observations, that is intermediate effects
at molecular, subcellular, cell, tissue or organ level.

Why it matters to this catalogue: OHT 201 reports the same triangle 7F does,
stressor to method to effect, and an AOP key event corresponds to an OHT 201
intermediate effect. Its Effect Identification section carries *Process* and
*Object* fields drawn from restricted ontology picklists, which is the same
decomposition AOP-Wiki uses for a key event's biological events and the same
one Ponder stores in `ke_component` (NO-03).

What is known about the shape of the form, from published work that populated
it: of about 70 fields, a recent in-vitro screening effort mapped 58, and the
*Object* field was the harder of the two to align, with only a part of their
assay endpoints matching existing picklist terms.

**What this means for the catalogue.** The mapping from `catalogue_method` plus
`method_ke_link` onto OHT 201 is mostly available already:

| OHT 201 area | Ponder column |
|---|---|
| Effect identification: Process | `ke_component.process_curie` (NO-03) |
| Effect identification: Object | `ke_component.object_curie` (NO-03) |
| Method / assay description | `catalogue_method.title`, `.description`, `.detection_technology`, `.instrument` |
| Test system | `catalogue_test_system.*` |
| Stressor | `stressor_xref` (NO-06) |
| Guideline | `catalogue_method.test_guideline` |
| Endpoint | `catalogue_method.endpoint_curie` / `.endpoint_free_text` |

**What is missing before a mapping can be written.** The picklists. OHT 201's
*Process* and *Object* fields take OECD picklist terms, not arbitrary ontology
CURIEs, and Ponder has no copy of those picklists. Until a pinned copy exists,
a mapping would be a guess about which of Ponder's terms are admissible, and
NO-09's rule — an id that cannot be resolved is refused — applies to this
exactly as it applies to a model's answer.

**Not fetched here.** The OHT 201 template files (.doc, .xsd) and the picklists
live on the OECD site, which is not reachable from the sandbox this lane ran
in. Everything above comes from published descriptions, not from the template
itself, and is marked unverified in `docs/SOURCES.yaml` terms: *summary*, not
*full*.

## CAMERA

**Not identified.** The plan names "CAMERA and OHT references" without
expanding the acronym, and no authoritative source reachable from this sandbox
identified a CAMERA framework in the AOP or method-reporting context. Rather
than record a guess in a document that later readers would treat as a
reference, this lane leaves it open: see decision **OD7F-04**. The owner knows
which CAMERA the plan means; one sentence from him turns this section into a
reference pass like the one above.
