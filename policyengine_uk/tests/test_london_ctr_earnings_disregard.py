"""Schedule 7 earnings disregards in the three London working-age schemes."""

import numpy as np
from hypothesis import HealthCheck, example, given, settings, strategies as st

from policyengine_uk import Simulation

YEAR = 2026
COUNCILS = ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES")
DISREGARD = "council_tax_reduction_working_age_earnings_disregard"


def households(pay, hours, pension):
    people, benunits, homes = {}, {}, {}
    for i, council in enumerate(COUNCILS):
        worker = f"worker{i}"
        people[worker] = {
            "age": {YEAR: 40},
            "employment_income": {YEAR: pay},
            "weekly_hours": {YEAR: hours},
            "employee_pension_contributions": {YEAR: pension},
            "private_pension_income": {YEAR: 5_000},
        }
        members = [worker]
        if council != "MERTON":
            other = f"other{i}"
            people[other] = {"age": {YEAR: 5 if council == "NEWHAM" else 38}}
            members.append(other)
        benunits[council] = {
            "members": members,
            "would_claim_uc": {YEAR: False},
            "would_claim_council_tax_reduction": {YEAR: True},
        }
        homes[council] = {
            "members": members,
            "region": {YEAR: "LONDON"},
            "local_authority": {YEAR: council},
            "council_tax": {YEAR: 3_000},
        }
    return {"people": people, "benunits": benunits, "households": homes}


@settings(
    max_examples=8,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(
    pay=st.integers(0, 30_000),
    hours=st.sampled_from([0, 15, 16, 29, 30, 40]),
    pension_percent=st.integers(0, 30),
)
@example(pay=100, hours=1, pension_percent=20)
def test_earnings_disregard_never_reduces_support(pay, hours, pension_percent):
    pension = pay * pension_percent / 100
    claim = Simulation(situation=households(pay, hours, pension))
    control = Simulation(situation=households(pay, hours, pension))
    control.set_input(DISREGARD, YEAR, np.zeros(len(COUNCILS)))

    disregard = claim.calculate(DISREGARD, YEAR)
    net = claim.calculate("council_tax_reduction_net_earnings", YEAR)
    assert np.all((disregard >= 0) & (disregard <= net))

    income = "council_tax_reduction_applicable_income"
    before = control.calculate(income, YEAR)
    after = claim.calculate(income, YEAR)
    assert np.all(after <= before)
    # Each household has enough other income to stay above the income floor.
    np.testing.assert_allclose(before - after, disregard, atol=0.01, rtol=0)
    award = "simulated_council_tax_reduction_benunit"
    assert np.all(claim.calculate(award, YEAR) >= control.calculate(award, YEAR))
