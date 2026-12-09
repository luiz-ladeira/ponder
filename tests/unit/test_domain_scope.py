"""Authored-domain scoping for empirical concordance (domain_scope)."""

from backend.assessment.domain_scope import (
    IN_DOMAIN,
    OUT_OF_DOMAIN,
    UNDETERMINED,
    authored_domain,
    classify_record,
    concordance_unit,
    dependent_change_in_both,
    same_arm,
    handbook_empirical_counts,
    species_group,
    tag_records,
)
from backend.models.evaluation import StudyEvidenceRecord
from backend.models.xsd_types import (
    ApplicabilityRecord,
    ConfidenceLevel,
    LifeStageApplicability,
    SexApplicability,
    TaxonomyApplicability,
)


def _fhm_domain() -> ApplicabilityRecord:
    """KER 31's authored applicability: fathead minnow, Female, adult."""
    return ApplicabilityRecord(
        taxonomy=[TaxonomyApplicability(
            evidence=ConfidenceLevel.LOW, taxonomy_id="guid-1",
            taxonomy_name="fathead minnow", taxonomy_source_id="WCS_90988",
            taxonomy_source="WCS",
        )],
        sex=[SexApplicability(evidence=ConfidenceLevel.NOT_SPECIFIED, sex="Female")],
        life_stage=[LifeStageApplicability(
            evidence=ConfidenceLevel.NOT_SPECIFIED,
            life_stage="Adult, reproductively mature",
        )],
    )


def _rec(species, sex=None, up=False, dn=False, pmcid="PMC1", stressor=None,
         up_arm="10 mg/kg, 28 d", dn_arm="10 mg/kg, 28 d"):
    return StudyEvidenceRecord(
        id=pmcid, evaluation_id="e", species=species, sex=sex,
        up_effect=up, dn_effect=dn, pmcid=pmcid, stressor=stressor,
        up_arm=up_arm, dn_arm=dn_arm,
    )


def test_species_group_matches_common_and_scientific_names():
    assert species_group("Pimephales promelas") == "fathead minnow"
    assert species_group("fathead minnow") == "fathead minnow"
    assert species_group("adult female rats") == "rat"
    assert species_group("male C57BL/6 mice") == "mouse"
    assert species_group("tilapia") is None


def test_authored_domain_reads_resolved_taxonomy_names():
    d = authored_domain(_fhm_domain())
    assert d.taxa == ["fathead minnow (WCS_90988)"]
    assert d.taxa_groups == {"fathead minnow"}
    assert d.sexes == {"Female"}
    assert d.life_stages == ["Adult, reproductively mature"]
    assert not d.is_empty
    assert "fathead minnow" in d.summary()


def test_matching_taxon_and_sex_is_in_domain():
    d = authored_domain(_fhm_domain())
    scope, basis = classify_record(_rec("fathead minnow", "female"), d)
    assert scope == IN_DOMAIN
    assert "matches" in basis


def test_mammalian_record_is_out_of_domain_for_a_fish_ker():
    d = authored_domain(_fhm_domain())
    for species in ("mouse", "rat", "human", "dromedary camel"):
        scope, basis = classify_record(_rec(species), d)
        assert scope == OUT_OF_DOMAIN, species
        assert "outside the authored taxa" in basis


def test_sex_outside_authored_applicability_is_out_of_domain():
    d = authored_domain(_fhm_domain())
    scope, basis = classify_record(_rec("Pimephales promelas", "male"), d)
    assert scope == OUT_OF_DOMAIN
    assert "sex Male is outside" in basis


def test_unrecognised_species_is_undetermined_not_guessed():
    d = authored_domain(_fhm_domain())
    scope, basis = classify_record(_rec("tilapia"), d)
    assert scope == UNDETERMINED
    assert "not recognised" in basis


def test_empty_authored_domain_yields_undetermined():
    d = authored_domain(ApplicabilityRecord())
    assert d.is_empty
    scope, basis = classify_record(_rec("mouse"), d)
    assert scope == UNDETERMINED
    assert "no applicability domain" in basis


def test_dependent_change_requires_both_kes():
    # KER 31's two real grounded records: upstream unaffected, downstream affected.
    assert not dependent_change_in_both(_rec("mouse", up=False, dn=True))
    assert not dependent_change_in_both(_rec("mouse", up=True, dn=False))
    assert dependent_change_in_both(_rec("mouse", up=True, dn=True))


def test_dependent_change_requires_the_same_experimental_arm():
    """
    Both events changing in a paper is not concordance unless they changed in the
    same experimental group (audit finding A8). Two measurements from two different
    experiments, or from unlabelled groups, are UNDETERMINED — counted separately,
    not credited and not held against the relationship.
    """
    same = _rec("mouse", up=True, dn=True,
                up_arm="10 mg/kg, 28 d", dn_arm="10 mg/kg, 28 d")
    assert concordance_unit(same) == "both"
    assert dependent_change_in_both(same)

    # A qualified form of the same arm is still the same arm.
    qualified = _rec("mouse", up=True, dn=True,
                     up_arm="10 mg/kg", dn_arm="10 mg/kg, 28 d, males")
    assert concordance_unit(qualified) == "both"

    different = _rec("mouse", up=True, dn=True,
                     up_arm="Experiment 1, 10 mg/kg", dn_arm="Experiment 2, 50 mg/kg")
    assert concordance_unit(different) == "undetermined"
    assert not dependent_change_in_both(different)

    unreported = _rec("mouse", up=True, dn=True, up_arm=None, dn_arm=None)
    assert concordance_unit(unreported) == "undetermined"
    assert not dependent_change_in_both(unreported)
    assert same_arm(unreported) is None

    # One KE unchanged is "no", regardless of the arms.
    assert concordance_unit(_rec("mouse", up=True, dn=False)) == "no"


def test_handbook_counts_separate_scopes():
    d = authored_domain(_fhm_domain())
    recs = [
        _rec("mouse", "female", up=False, dn=True, pmcid="PMC13681431", stressor="BPA"),
        _rec("human", "female", up=False, dn=True, pmcid="PMC13452580", stressor="uremia"),
        _rec("fathead minnow", "female", up=True, dn=True, pmcid="PMCfhm",
             stressor="17beta-trenbolone"),
        _rec("rat", "male", up=True, dn=True, pmcid="PMCrat", stressor="testosterone"),
    ]
    tag_records(recs, d)
    c = handbook_empirical_counts(recs)
    assert c["records_in_domain"] == 1
    assert c["records_out_of_domain"] == 3
    # Only the fathead minnow record shows dependent change in BOTH KEs in-domain.
    assert c["stressors_dependent_change_both_in_domain"] == 1
    assert c["stressors_dependent_change_both_any_scope"] == 2


def test_ker31_real_records_give_zero_in_domain_dependent_change():
    """The two records the real KER 31 run grounded support no in-domain concordance."""
    d = authored_domain(_fhm_domain())
    recs = [
        _rec("mouse", "female", up=False, dn=True, pmcid="PMC13681431"),
        _rec("human", "female", up=False, dn=True, pmcid="PMC13452580"),
    ]
    tag_records(recs, d)
    c = handbook_empirical_counts(recs)
    assert c["records_in_domain"] == 0
    assert c["stressors_dependent_change_both_in_domain"] == 0
    assert c["stressors_dependent_change_both_any_scope"] == 0


def test_tag_records_sets_fields_on_the_records():
    d = authored_domain(_fhm_domain())
    recs = [_rec("mouse"), _rec("fathead minnow", "female")]
    tag_records(recs, d)
    assert recs[0].domain_scope == OUT_OF_DOMAIN
    assert recs[1].domain_scope == IN_DOMAIN
    assert all(r.domain_basis for r in recs)
