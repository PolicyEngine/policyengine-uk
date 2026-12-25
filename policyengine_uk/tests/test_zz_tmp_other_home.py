"""Throwaway: which entries for another home change this one."""

import numpy as np
import pytest

from policyengine_uk.tests.test_severe_disability_premium_lodgers import (
    HOST,
    LODGER,
    OUTPUTS,
    PENSIONER,
    YEAR,
    couple_with_a_patient,
    host_home,
    simulate,
)

PERSON = dict(
    is_resolved_household_head=False,
    is_claimant_or_partner=True,
    is_blind=True,
    receives_severe_disability_premium_qualifying_benefit=False,
    is_child_or_qualifying_young_person_for_child_benefit=False,
    is_liable_for_household_rent=False,
    householder_relationship="CLOSE_RELATIVE",
    householder_rent_agreement_type="COMMERCIAL",
    is_cared_for_by_carer_benefit_recipient=False,
    personal_rent=100,
    is_child_for_child_benefit=False,
    pays_rent_to_householder=False,
)
FAMILY = dict(
    benunit_contains_household_head=True,
    severe_disability_premium=1000,
    severe_disability_premium_before_non_dependant_test=0,
    has_non_dependant_for_severe_disability_premium=False,
    pension_age_severe_disability_premium=0,
    housing_benefit_severe_disability_premium=1000,
    is_couple=False,
    housing_benefit_pension_age_regulations_apply=False,
    liable_for_share_of_household_rent=True,
    benunit_rent=100,
    working_age_benefits_premiums=1000,
    pension_age_benefits_premiums=1000,
    income_support_severe_disability_premium=1000,
    housing_benefit_severe_disability_premium_before_hospital_rules=0,
)
HOMES = [
    host_home(LODGER),
    host_home(LODGER, dict(age=29)),
    host_home(LODGER, host=PENSIONER),
    couple_with_a_patient(LODGER),
]


@pytest.fixture(scope="module")
def alone():
    s = simulate(*HOMES)
    return {
        n: np.asarray(s.calculate(n, YEAR))
        for n in OUTPUTS + ("severe_disability_premium", "benefits_premiums")
    }


@pytest.mark.parametrize("name", [*PERSON, *FAMILY])
def test_entry(name, alone):
    person = {name: PERSON[name]} if name in PERSON else {}
    family = {name: FAMILY[name]} if name in FAMILY else {}
    s = simulate(
        *HOMES, ([([dict(age=50)], {}), ([dict(age=30, **person)], family)], {})
    )
    bad = {}
    for n, v in alone.items():
        a = np.asarray(s.calculate(n, YEAR))[: len(v)]
        if abs(a - v).max() > 0.01:
            bad[n[:34]] = [round(float(x)) for x in a - v]
    assert not bad, f"{name}: {bad}"
