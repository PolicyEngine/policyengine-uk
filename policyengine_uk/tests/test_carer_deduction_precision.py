import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import GBP, MONTH, Person, Variable


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


YEAR = 2026
FULL_AWARD = 4_495.40
PENSION_SHARE = "gov.dwp.carers_allowance.pension_contribution_deduction_rate"
CLASS_1 = "ni_class_1_employee"
PRIMARY = "ni_class_1_employee_primary"
ADDITIONAL = "ni_class_1_employee_additional"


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


@pytest.mark.parametrize("same_month", [False, True], ids=["two-months", "one-month"])
def test_supplied_class_1_component_fraction_survives(same_month):
    simulation = carers([10_609.72] * 2)
    simulation.set_input(PRIMARY, "2026-01", [1.20, 1.20])
    # £1.20 plus any positive fraction deducts £1.21 once for the year.
    fraction_name, month = (ADDITIONAL, "01") if same_month else (PRIMARY, "02")
    simulation.set_input(fraction_name, f"2026-{month}", [0.000000001, 0])
    assert_earnings_and_award(simulation, [10_608.51, 10_608.52], [FULL_AWARD, 0])


@pytest.mark.parametrize("name", [CLASS_1, PRIMARY])
def test_mixed_class_1_estimate_preserves_supplied_fraction(name):
    # PAYE £2.55, pension £1,971.13, six estimated 8.5p months, and the
    # supplied fraction. The 51p estimate gets no extra penny by itself.
    simulation = carers([12_582.71] * 2)
    simulation.set_input("personal_pension_contributions", YEAR, [3_942.26] * 2)
    for month in range(2, 7):
        simulation.set_input(CLASS_1, f"2026-{month:02d}", [0, 0])
    simulation.set_input(name, "2026-01", [0.000000001, 0])
    assert_earnings_and_award(simulation, [10_608.51, 10_608.52], [FULL_AWARD, 0])


@pytest.mark.parametrize(("rate", "pay"), [(0.5, 10_609.02), (0.25, 10_608.77)])
def test_pension_fraction_survives_larger_programme(rate, pay):
    simulation = carers([pay, pay], reform={PENSION_SHARE: {"2026": rate}})
    simulation.set_input("employee_pension_contributions", YEAR, [1, 1])
    # This distinct programme is smaller than one float64 step at £1.
    simulation.set_input("personal_pension_contributions", YEAR, [1e-18, 0])
    assert_earnings_and_award(simulation, [10_608.51, 10_608.52], [FULL_AWARD, 0])


def test_monthly_class_1_combined_override_and_liability():
    simulation = carers([10_609.72] * 3)
    simulation.set_input("ni_liable", YEAR, [True, False, True])
    simulation.set_input(PRIMARY, "2026-01", [1.20, 1.20, 1.20])
    simulation.set_input(ADDITIONAL, "2026-01", [1e-9, 1e-9, 0])
    simulation.set_input(CLASS_1, "2026-02", [1.20, 1.20, 1.20])
    simulation.set_input(PRIMARY, "2026-02", [2, 2, 2])
    assert_earnings_and_award(
        simulation, [10_607.31, 10_608.52, 10_607.32], [FULL_AWARD, 0, FULL_AWARD]
    )


def test_reformed_class_1_estimate_stays_below_the_penny_boundary():
    # Six estimated months are 637.5p × the decimal rate, or about
    # 50.99999995p. Adding about 0.00000001p still deducts only 51p.
    rate = "gov.hmrc.national_insurance.class_1.employee_scale[1].rate"
    simulation = carers([12_582.71], reform={rate: {"2026": 0.07999999992156863}})
    simulation.set_input("personal_pension_contributions", YEAR, [3_942.26])
    simulation.set_input(CLASS_1, "2026-01", [1e-10])
    for month in range(2, 7):
        simulation.set_input(CLASS_1, f"2026-{month:02d}", [0])
    assert_earnings_and_award(simulation, [10_608.52], [0])


def test_mixed_class_1_estimate_with_monthly_liability():
    class MonthlyLiability(Reform):
        def apply(self):
            class ni_liable(Variable):
                label = "Liability for National Insurance"
                entity = Person
                value_type = bool
                definition_period = MONTH

                def formula(person, period, parameters):
                    return person("over_16", period)

            self.replace_variable(ni_liable)

    simulation = carers([12_582.71, 12_582.71], reform=MonthlyLiability)
    simulation.set_input("personal_pension_contributions", YEAR, [3_942.26] * 2)
    for month in range(1, 7):
        simulation.set_input(
            CLASS_1, f"2026-{month:02d}", [1e-9 if month == 1 else 0, 0]
        )
    # Monthly liability doesn't change the monthly primary estimates.
    # Six 8.5p months are 51p. Only the supplied fraction adds a penny.
    assert_earnings_and_award(simulation, [10_608.51, 10_608.52], [FULL_AWARD, 0])


def test_mixed_class_1_estimate_with_monthly_ni_income():
    class MonthlyNIIncome(Reform):
        def apply(self):
            class ni_class_1_income(Variable):
                label = "Earnings subject to Class 1 National Insurance"
                entity = Person
                value_type = float
                definition_period = MONTH
                unit = GBP

                def formula(person, period, parameters):
                    return person("employment_income", period)

            self.replace_variable(ni_class_1_income)

    simulation = carers([12_582.71], reform=MonthlyNIIncome)
    simulation.set_input("personal_pension_contributions", YEAR, [3_942.26])
    for month in range(1, 7):
        simulation.set_input(CLASS_1, f"2026-{month:02d}", [0])
    # The reform changes the calculation period without changing the pay.
    # Six 8.5p estimates still deduct 51p, leaving earnings a penny over.
    assert_earnings_and_award(simulation, [10_608.52], [0])


@pytest.mark.parametrize(
    ("rate", "extra_penny", "fraction_adds_penny"),
    [
        (0.079999999, False, False),
        (0.08, False, True),
        (0.080000001, True, True),
        (0.080000002, True, True),
    ],
    ids=["below", "equal", "just-above", "above"],
)
def test_mixed_class_1_uses_the_decimal_estimate(
    rate, extra_penny, fraction_adds_penny
):
    # The six estimated months contribute 637.5p times the rate. PAYE
    # deducts £2.55. The pension deductions are £1,971.13 and £1,971.12
    # on the first two rows, putting both at £10,608.52 when the estimate
    # deducts 51p. The third row adds a separate fraction of a penny.
    name = "gov.hmrc.national_insurance.class_1.employee_scale[1].rate"
    simulation = carers(
        [12_582.71, 12_582.71, 12_582.71, 12_600], reform={name: {"2026": rate}}
    )
    simulation.set_input(
        "personal_pension_contributions", YEAR, [3_942.26, 3_942.24, 3_942.26, 3_942.26]
    )
    simulation.set_input(CLASS_1, "2026-01", [0, 0.01, 1e-9, 0])
    for month in range(2, 7):
        simulation.set_input(CLASS_1, f"2026-{month:02d}", [0] * 4)
    qualifies = [extra_penny, extra_penny, fraction_adds_penny]
    assert_earnings_and_award(
        simulation,
        [10_608.51 if row else 10_608.52 for row in qualifies] + [10_621.66],
        [FULL_AWARD if row else 0 for row in qualifies] + [0],
    )


@pytest.mark.parametrize(
    ("rate", "extra_penny"),
    [
        (0.0799999995, False),
        (0.08, False),
        (0.0800000005, True),
        (0.08000000000000002, True),
    ],
    ids=["below", "equal", "just-above", "near-float64-resolution"],
)
def test_all_calculated_class_1_uses_the_decimal_estimate(rate, extra_penny):
    # All twelve months contribute 1,275p times the rate. Deducting exactly
    # 102p, £2.55 PAYE and half of £3,941.24 leaves £10,608.52.
    name = "gov.hmrc.national_insurance.class_1.employee_scale[1].rate"
    simulation = carers([12_582.71, 12_600, 12_582.71], reform={name: {"2026": rate}})
    simulation.set_input("personal_pension_contributions", YEAR, [3_941.24] * 3)
    simulation.set_input("ni_liable", YEAR, [True, True, False])
    assert_earnings_and_award(
        simulation,
        [10_608.51 if extra_penny else 10_608.52, 10_620.97, 10_609.54],
        [FULL_AWARD if extra_penny else 0, 0, 0],
    )
