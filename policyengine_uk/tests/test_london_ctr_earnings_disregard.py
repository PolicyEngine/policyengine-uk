"""Schedule 7 earnings disregards in the three London working-age schemes."""

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings, strategies as st

from policyengine_uk import Simulation

YEAR = 2026
COUNCILS = ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES")
DISREGARD = "council_tax_reduction_working_age_earnings_disregard"


@pytest.fixture(scope="module")
def households():
    people, benunits, homes = {}, {}, {}
    for i, council in enumerate(COUNCILS):
        worker = f"worker{i}"
        people[worker] = {
            "age": {YEAR: 40},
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
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": homes}
    )


def test_london_tax_deduction_with_and_without_a_trade(households):
    claim = households.clone(clone_tax_benefit_system=False)
    age = claim.calculate("age", YEAR)
    claim.set_input("employment_income", YEAR, (age == 40) * 15_000)
    # Only the Kingston employee has a partner, who trades.
    claim.set_input("self_employment_income", YEAR, (age == 38) * 1_300)
    pensions = claim.calculate("private_pension_income", YEAR)
    claim.set_input("private_pension_income", YEAR, pensions + (age == 38) * 15_340)
    legacy = claim.clone(clone_tax_benefit_system=False)
    legacy.set_input("local_authority", YEAR, ["MAIDSTONE"] * len(COUNCILS))
    westminster = claim.clone(clone_tax_benefit_system=False)
    westminster.set_input("local_authority", YEAR, ["WESTMINSTER"] * len(COUNCILS))

    deduction = "council_tax_reduction_tax_deduction"
    actual = claim.calculate(deduction, YEAR)
    legacy_deduction = legacy.calculate(deduction, YEAR)
    # Para 52(3) preserves tax and Class 1 on pay in all three families.
    # Para 62 replaces 20% x 1,300 = 260 tax on the partner's trade
    # with nil. The pension alone uses the full personal allowance.
    np.testing.assert_array_equal(actual[:2], legacy_deduction[:2])
    assert actual[2] == pytest.approx(legacy_deduction[2] - 260, abs=0.01)
    # Westminster mirrors the default scheme's paras 52, 61 and 62. Nobody
    # here has the blind person's or marriage reliefs, which para 62 of the
    # default scheme leaves out, so the four councils deduct the same.
    np.testing.assert_array_equal(westminster.calculate(deduction, YEAR), actual)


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
@example(pay=11_000, hours=16, pension_percent=0)
@example(pay=11_000, hours=30, pension_percent=0)
def test_earnings_disregard_never_reduces_support(
    households, pay, hours, pension_percent
):
    claim = households.clone(clone_tax_benefit_system=False)
    workers = claim.calculate("age", YEAR) == 40
    claim.set_input("employment_income", YEAR, workers * pay)
    claim.set_input("weekly_hours", YEAR, workers * hours)
    claim.set_input(
        "employee_pension_contributions", YEAR, workers * pay * pension_percent / 100
    )
    control = claim.clone(clone_tax_benefit_system=False)
    control.set_input(DISREGARD, YEAR, np.zeros(len(COUNCILS)))

    disregard = claim.calculate(DISREGARD, YEAR)
    net = claim.calculate("council_tax_reduction_working_age_earned_income", YEAR)
    # Schedule 7 paras 5, 8, 11 and 18. Only Newham's lone parent
    # qualifies at 16 hours. All three workers qualify at 30 hours.
    ordinary = 52 * np.array([5, 25, 10])
    extra = 52 * 17.10
    qualifies = (hours >= np.array([30, 16, 30])) & (
        np.round(net.astype(float), 2) >= ordinary + extra
    )
    expected = np.minimum(net, ordinary + qualifies * extra)
    np.testing.assert_allclose(disregard, expected, atol=0.01, rtol=0)
    assert np.all((disregard >= 0) & (disregard <= net))

    income = "council_tax_reduction_applicable_income"
    before = control.calculate(income, YEAR)
    after = claim.calculate(income, YEAR)
    assert np.all(after <= before)
    # Each household has enough other income to stay above the income floor.
    np.testing.assert_allclose(before - after, disregard, atol=0.01, rtol=0)
    award = "simulated_council_tax_reduction_benunit"
    assert np.all(claim.calculate(award, YEAR) >= control.calculate(award, YEAR))
