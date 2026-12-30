"""SSI 2018/370 regulations 9 and 10 and schedules 2 to 4."""

import pytest

from policyengine_uk.tests.test_best_start_grant_early_years import (
    ADULT,
    ON_UC,
    grants,
    simulate,
)

CARER = {**ADULT, "is_foster_parent": True}
LOOKED_AFTER = {"is_looked_after_by_local_authority": True}


def test_council_maintained_children():
    children = [{**LOOKED_AFTER, "age": age} for age in (0, 2, 5)]
    assert grants(2019, [([CARER, *children], ON_UC)])[0] == pytest.approx(0, abs=0.01)


def test_foster_sibling_does_not_reduce_the_first_baby_rate():
    families = [
        ([CARER, {"age": 0}, {**LOOKED_AFTER, "age": 8}], ON_UC),
        ([CARER, {"age": 2}, {**LOOKED_AFTER, "age": 0}], ON_UC),
        ([CARER, {"age": 0}, {"age": 8}], ON_UC),
    ]
    assert grants(2019, families) == pytest.approx([600, 250, 300], abs=0.01)


@pytest.mark.parametrize("region", ["SCOTLAND", "LONDON"])
def test_adoption_and_kinship(region):
    kinship = {
        **LOOKED_AFTER,
        "scottish_council_tax_reduction_child_placement": "APPROVED_KINSHIP_CARER",
    }
    families = [
        ([ADULT, {"age": 2, **kinship}], ON_UC),
        ([ADULT, {"age": 5, "child_limit_adoption_exception": True}], ON_UC),
        ([ADULT, {"age": 0, "is_placed_for_adoption": True}], ON_UC),
    ]
    expected = [250, 250, 600] if region == "SCOTLAND" else [0, 0, 0]
    assert grants(2019, families, region=region) == pytest.approx(expected, abs=0.01)


def test_january_birth_either_side_of_the_claim_cutoff():
    # SI 2018/1138 art 4 saves the 1 December claim. A claim after
    # 10 December brings no Sure Start award, so no receipt is entered.
    baby = {"age": -1, "date_of_birth": 20190110}
    families = [
        ([{**ADULT, "ssmg_reported": 500}, baby], ON_UC),
        ([ADULT, baby], ON_UC),
    ]
    sim = simulate(2018, families, together=True)
    assert sim.calculate("ssmg", 2018) == pytest.approx([500, 0, 0, 0], abs=0.01)
    assert sim.calculate("best_start_grant", 2018) == pytest.approx([0, 600], abs=0.01)


def test_award_recognises_only_one_of_two_looked_after_children():
    child = {**LOOKED_AFTER, "age": 2}
    dependant = {**child, "best_start_responsible_for_looked_after_child": True}
    families = [
        ([ADULT, dependant, child], ON_UC),
        ([ADULT, child], ON_UC),
        ([ADULT, dependant, {"age": 0}], ON_UC),
    ]
    # Only the recognised child brings £250 and reduces the baby rate to £300.
    assert grants(2019, families, together=True) == pytest.approx(
        [250, 0, 550], abs=0.01
    )


def test_saved_claim_covers_the_pregnancy_but_not_a_separate_birth():
    mother = {**ADULT, "ssmg_reported": 500}
    early = {"age": 0, "date_of_birth": 20180410}
    later = {"age": -1, "date_of_birth": 20190320}
    families = [
        ([{**mother, "best_start_pregnancy_weeks": 24}], ON_UC),
        ([mother, early, later], ON_UC),
    ]
    # Schedule 2 para 6 gives the later baby the subsequent rate.
    assert grants(2018, families) == pytest.approx([0, 300], abs=0.01)


def test_foster_baby_does_not_displace_a_prenatal_claim():
    pregnant = {**CARER, "best_start_pregnancy_weeks": 24}
    twins = {**ON_UC, "best_start_expected_babies": 2}
    family = ([pregnant, {**LOOKED_AFTER, "age": 0}], twins)
    # Schedule 2 para 6 gives £600 + £300 plus the £300 multiple supplement.
    assert grants(2019, [family])[0] == pytest.approx(1200.0000, abs=0.01)


def test_recognition_and_foster_siblings_in_2026():
    recognised = {**LOOKED_AFTER, "best_start_responsible_for_looked_after_child": True}
    baby = {"age": 0}
    twin = {**baby, "child_limit_multiple_birth_exception": True}
    older = {**LOOKED_AFTER, "age": 8}
    families = [
        ([CARER, {**LOOKED_AFTER, "age": 2}], ON_UC),
        ([CARER, {**recognised, "age": 2}], ON_UC),
        ([CARER, {**recognised, "age": 8}, baby], ON_UC),
        ([CARER, older, baby], ON_UC),
        ([CARER, older, baby, twin], ON_UC),
    ]
    # A recognised sibling counts. With only foster siblings, twins bring
    # the first rate and two subsequent rates (£796.65 + 2 × £398.35).
    assert grants(2026, families) == pytest.approx(
        [0.0000, 331.9500, 398.3500, 796.6500, 1593.3500], abs=0.001
    )
