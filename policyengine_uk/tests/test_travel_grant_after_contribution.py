"""SI 2011/1986, regulation 103 and Schedule 4 paragraph 9."""

import pytest

from policyengine_uk.tests.test_grants_for_dependants_income import simulate


@pytest.mark.parametrize("reverse", [False, True])
def test_clinical_placement_after_adult_grant(reverse):
    # £39,796 + 597 × £8.73 = £45,007.81. After the first £596
    # has reduced ADG, the next pound comes off £1,600 - £303.
    families = []
    for income in (45_007.80, 45_007.81, 45_007.82):
        student = dict(
            age=20,
            maintenance_loan_in_higher_education=True,
            maintenance_loan_household_income=income,
            adult_dependants_grant_before_contribution=596,
            travel_grant_clinical_placement=True,
            travel_grant_income_assessed_support=True,
            travel_grant_eligible_expenses=1_600,
            travel_grant_abroad_placement=False,
            travel_grant_receives_means_tested_nhs_bursary=False,
        )
        members = [student, dict(age=50)]
        families.append((members[::-1] if reverse else members, {}, {}))
    sim = simulate(2026, families)
    assert sim.calculate("travel_grant", 2026)[int(reverse) :: 2].tolist() == [
        1_297,
        1_296,
        1_296,
    ]
