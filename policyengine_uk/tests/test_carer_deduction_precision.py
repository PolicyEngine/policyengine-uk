import numpy as np
import pytest

from policyengine_uk import Simulation


YEAR = 2026
FULL_AWARD = 4_495.40
PENSION_SHARE = "gov.dwp.carers_allowance.pension_contribution_deduction_rate"
CLASS_1 = "ni_class_1_employee"


def carers(pay, country="ENGLAND", reform=None, scenario=None):
    names = [f"person{i}" for i in range(len(pay))]
    return Simulation(
        situation={
            "people": {
                name: {
                    "age": {YEAR: 45},
                    "care_hours": {YEAR: 40},
                    "employment_income": {YEAR: amount},
                }
                for name, amount in zip(names, pay)
            },
            "benunits": {name: {"members": [name]} for name in names},
            "households": {
                name: {"members": [name], "country": {YEAR: country}} for name in names
            },
        },
        reform=reform,
        scenario=scenario,
    )


def assert_earnings_and_award(simulation, earnings, award):
    observed = np.stack(
        [
            simulation.calculate("carers_allowance_earnings", YEAR),
            simulation.calculate("carers_allowance", YEAR),
        ]
    )
    assert observed == pytest.approx(np.stack([earnings, award]), abs=0.001, rel=0)


def test_tiny_supplied_pension_share_counts_as_a_penny():
    simulation = carers([10_608.52] * 3)
    simulation.set_input("pension_contributions", YEAR, [0.00000002, 0.01, 0])
    assert_earnings_and_award(
        simulation, [10_608.51, 10_608.51, 10_608.52], [FULL_AWARD, FULL_AWARD, 0]
    )


def test_decimal_pension_share_preserves_whole_penny_and_real_fraction():
    simulation = carers([10_608.59] * 2, reform={PENSION_SHARE: {"2026": 0.07}})
    simulation.set_input("employee_pension_contributions", YEAR, [1, 1])
    simulation.set_input("personal_pension_contributions", YEAR, [0, 0.00000002])
    assert_earnings_and_award(simulation, [10_608.52, 10_608.51], [0, FULL_AWARD])


def test_tiny_supplied_class_1_fraction_counts_as_a_penny():
    simulation = carers([10_609.72] * 2)
    simulation.set_input(CLASS_1, "2026-01", [1.20, 1.20])
    simulation.set_input(CLASS_1, "2026-02", [0.000000001, 0])
    assert_earnings_and_award(simulation, [10_608.51, 10_608.52], [FULL_AWARD, 0])


def test_twelve_supplied_class_1_months_are_distinct_from_one_year():
    annual = carers([10_609.52])
    monthly = carers([10_609.52])
    annual.set_input(CLASS_1, YEAR, [1])
    for month in range(1, 13):
        period = f"2026-{month:02d}"
        allocation = annual.calculate(CLASS_1, period)
        assert allocation[0] == np.float32(1 / 12)
        monthly.set_input(CLASS_1, period, allocation)

    assert_earnings_and_award(annual, [10_608.52], [0])
    assert_earnings_and_award(monthly, [10_608.51], [FULL_AWARD])


@pytest.mark.parametrize(
    ("limit", "pay"),
    [(204.105, [10_613.71, 10_613.72]), (204.115, [10_614.23, 10_614.24])],
    ids=["half-penny-rounds-down", "half-penny-rounds-up"],
)
def test_scottish_fractional_limit_compares_rounded_weekly_earnings(limit, pay):
    name = "gov.social_security_scotland.carer_support_payment.earnings_limit"
    simulation = carers(pay, "SCOTLAND", {name: {"2026": limit}})
    for stage in ("carer_support_payment_pre_overlap", "carer_support_payment"):
        assert simulation.calculate(stage, YEAR) == pytest.approx(
            [FULL_AWARD, 0], abs=0.001, rel=0
        )


def test_recoverable_adjacent_pence_and_same_storage_control():
    simulation = carers([131_071.98, 131_071.99, 131_072.01, 131_072.02])
    contribution = [120_463.47, 120_463.47, 120_463.50, 120_463.50]
    simulation.set_input("employee_pension_contributions", YEAR, contribution)
    simulation.set_input("personal_pension_contributions", YEAR, contribution)
    simulation.set_input("ni_liable", YEAR, [False] * len(contribution))
    stored_pay = simulation.calculate("employment_income", YEAR)
    assert stored_pay[0] != stored_pay[1]
    assert stored_pay[2] == stored_pay[3] == 131_072.015625
    assert_earnings_and_award(
        simulation, [10_608.51, 10_608.52, 10_608.52, 10_608.52], [FULL_AWARD, 0, 0, 0]
    )


def test_mixed_class_1_estimate_does_not_add_a_penny():
    simulation = carers([12_582.71])
    simulation.set_input("personal_pension_contributions", YEAR, [3_942.26])
    for month in range(1, 7):
        simulation.set_input(CLASS_1, f"2026-{month:02d}", [0])
    assert simulation.calculate(CLASS_1, "2026-07") == pytest.approx(
        [0.085], rel=0, abs=1e-7
    )
    assert_earnings_and_award(simulation, [10_608.52], [0])
