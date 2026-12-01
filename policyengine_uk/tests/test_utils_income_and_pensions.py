from types import SimpleNamespace as Node

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils.marginal_rates import marginal_rate_step
from policyengine_uk.utils.pension_credit import employed_earnings_sources
from policyengine_uk.utils.pensions import (
    annual_allowance_for_year,
    annual_allowance_net_income,
    pension_contributions_relief_amount,
    relevant_uk_earnings,
    trading_profits_before_losses,
    workplace_pension_contributions,
)
from policyengine_uk.utils.student_loans import student_loan_income
from policyengine_uk.utils.trading_allowance import trading_allowance_reliefs
from policyengine_uk.utils.uc_income_tax import (
    earnings_tax_reductions,
    uc_income_tax_on_earnings_slice,
)

YEAR = period(2025)
PROPERTY_RELIEF = "property_finance_cost_relief"
ALLOWANCES = "received_allowances_earned_income"
EARNINGS = [
    "taxable_employment_income",
    "taxable_miscellaneous_income",
    "taxable_self_employment_income",
]

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def _simulation(*people):
    return Simulation(
        situation={
            "people": {
                str(index): {name: {2025: value} for name, value in data.items()}
                for index, data in enumerate(people)
            }
        }
    )


class _Person:
    def __init__(self, **values):
        self.values = values
        self.entity = Node(key="person", is_person=True)
        self.entity.get_variable = lambda name: Node(entity=self.entity)

    def __call__(self, name, period, options=None):
        return np.asarray(self.values[name])


def _trading_reliefs(sim):
    # Core leaves enum values encoded while a formula is running.
    sim.tracer.record_calculation_start("trading_allowance_deduction", YEAR)
    try:
        return trading_allowance_reliefs(
            sim.person, YEAR, sim.tax_benefit_system.parameters
        )
    finally:
        sim.tracer.record_calculation_end()


@pytest.mark.parametrize(
    "values, minimum, expected",
    [
        ([], 1_000, []),
        (
            [-2_000_000, -1, 0, 1_000_000, 4_000_000],
            1_000,
            [2_000, 1_000, 1_000, 1_000, 4_000],
        ),
        ([-10, 0, 20], 0, [0.01, 0, 0.02]),
    ],
)
def test_marginal_rate_step_uses_the_larger_of_the_minimum_and_relative_step(
    values, minimum, expected
):
    result = marginal_rate_step(np.array(values, dtype=np.float32), minimum)
    assert result.dtype == np.float64
    np.testing.assert_allclose(result, expected)


def test_pension_credit_combines_employment_and_configured_statutory_pay():
    pay = ["statutory_sick_pay", "statutory_maternity_pay"]
    credit = Node(guarantee_credit=Node(statutory_payments=pay))

    def params(_):
        return Node(gov=Node(dwp=Node(pension_credit=credit)))

    assert employed_earnings_sources(params, YEAR) == ["employment_income", *pay]
    assert pay == ["statutory_sick_pay", "statutory_maternity_pay"]
    pay.clear()
    assert employed_earnings_sources(params, YEAR) == ["employment_income"]


def test_pension_earnings_deduct_expenses_and_keep_brought_forward_losses():
    sim = _simulation({})
    hmrc = sim.tax_benefit_system.parameters(YEAR).gov.hmrc
    person = _Person(
        self_employment_income=[2_000, 300, -100, 0],
        capital_allowances=[200, 400, 0, 0],
        trading_allowance_deduction=[300, 0, 0, 0],
        taxable_employment_income=[10_000, 0, 700, 0],
    )
    np.testing.assert_array_equal(
        trading_profits_before_losses(person, YEAR, hmrc), [1_500, 0, 0, 0]
    )
    np.testing.assert_array_equal(
        relevant_uk_earnings(person, YEAR, hmrc), [11_500, 0, 700, 0]
    )


def test_pension_relief_limits_net_pay_and_relief_at_source_separately():
    hmrc = _simulation({}).tax_benefit_system.parameters(YEAR).gov.hmrc
    result = pension_contributions_relief_amount(
        np.array([4_000, 4_000, 4_000, 4_000, 4_000, 0]),
        np.array([0, 2_000, 4_500, 2_000, 0, 4_500]),
        np.array([4_000, 500, 0, 0, 4_000, 0]),
        np.array([74, 74, 74, 74, 75, 30]),
        hmrc,
    )
    np.testing.assert_array_equal(result, [3_600, 2_500, 4_000, 2_000, 0, 0])


def test_pension_relief_accepts_an_empty_population():
    hmrc = _simulation({}).tax_benefit_system.parameters(YEAR).gov.hmrc
    empty = np.array([])
    assert (
        pension_contributions_relief_amount(empty, empty, empty, empty, hmrc).size == 0
    )


def test_annual_allowance_net_income_restores_reliefs_to_supplied_income():
    sim = _simulation(
        dict(
            adjusted_net_income=8_000,
            gift_aid_grossed_up=500,
            employment_income=12_000,
            employee_pension_contributions=2_000,
            age=40,
        )
    )
    result = annual_allowance_net_income(
        sim.person, YEAR, sim.tax_benefit_system.parameters
    )
    np.testing.assert_allclose(result, [10_500])


def test_annual_allowance_net_income_applies_current_loss_after_net_pay():
    sim = _simulation(
        dict(
            employment_income=10_000,
            employee_pension_contributions=2_000,
            trading_loss=12_000,
            age=40,
        ),
        dict(employment_income=10_000, age=40),
    )
    result = annual_allowance_net_income(
        sim.person, YEAR, sim.tax_benefit_system.parameters
    )
    np.testing.assert_allclose(result, [2_000, 10_000])


def test_annual_allowance_net_income_preserves_net_income_without_net_pay():
    sim = _simulation(dict(employment_income=10_000, trading_loss=2_000, age=40))
    result = annual_allowance_net_income(
        sim.person, YEAR, sim.tax_benefit_system.parameters
    )
    np.testing.assert_allclose(result, [8_000])


def test_annual_allowance_taper_requires_both_limits_and_rounds_down():
    allowance = Node(default=60_000, minimum=10_000, taper=260_000, reduction_rate=0.5)
    adjusted = [-500, 260_000, 260_001, 260_003, 300_000, 500_000, 500_000]
    threshold = [0, 200_001, 200_001, 200_001, 200_001, 200_000, 200_001]
    np.testing.assert_array_equal(
        annual_allowance_for_year(adjusted, threshold, allowance, 2025),
        [60_000, 60_000, 60_000, 59_999, 40_000, 60_000, 10_000],
    )


@pytest.mark.parametrize(
    "year, expected", [(2015, [40_000, 40_000]), (2016, [25_000, 10_000])]
)
def test_annual_allowance_uses_the_rules_for_each_year(year, expected):
    allowance = Node(
        default=40_000, minimum=10_000, taper=150_000, taper_income_range=60_000
    )
    np.testing.assert_array_equal(
        annual_allowance_for_year(
            [180_000, 300_000], [150_000, 151_000], allowance, year
        ),
        expected,
    )
    assert annual_allowance_for_year([], [], allowance, year).size == 0


def test_workplace_pension_contributions_include_full_salary_sacrifice():
    person = _Person(
        employee_pension_contributions=[1_000, 0],
        employer_pension_contributions=[2_000, 0],
        pension_contributions_via_salary_sacrifice_from_pay=[3_000, 0],
        personal_pension_contributions=[4_000, 4_000],
    )
    np.testing.assert_array_equal(
        workplace_pension_contributions(person, YEAR), [6_000, 0]
    )


def test_student_loan_income_removes_only_benefits_in_net_income():
    person = _Person(
        net_income=[32_000, 12_000, 100, -50, 0],
        taxable_employment_income=[30_000, 300, 200, 0, 0],
        benefits_in_kind=[1_000, 1_000, 150, 500, 0],
    )
    np.testing.assert_array_equal(
        student_loan_income(person, YEAR), [31_000, 11_700, 0, 0, 0]
    )
    assert (
        student_loan_income(
            _Person(net_income=[], taxable_employment_income=[], benefits_in_kind=[]),
            YEAR,
        ).size
        == 0
    )


def test_trading_allowance_shares_full_relief_at_the_receipts_boundary():
    sim = _simulation(
        dict(
            self_employment_income=400,
            self_employment_gross_receipts=400,
            miscellaneous_income=600,
            income_not_otherwise_charged=600,
        ),
        dict(
            self_employment_income=400,
            self_employment_gross_receipts=400,
            miscellaneous_income=601,
            income_not_otherwise_charged=601,
        ),
        dict(
            self_employment_income=-100,
            miscellaneous_income=200,
            income_not_otherwise_charged=200,
        ),
        {},
    )
    trade, misc, elects = _trading_reliefs(sim)
    np.testing.assert_array_equal(trade, [400, 400, 0, 0])
    np.testing.assert_array_equal(misc, [600, 600, 200, 0])
    np.testing.assert_array_equal(elects, [False] * 4)


def test_trading_allowance_gives_way_to_a_more_valuable_current_loss():
    sim = _simulation(
        dict(
            self_employment_income=400,
            self_employment_gross_receipts=400,
            miscellaneous_income=600,
            income_not_otherwise_charged=600,
            trading_loss=1_001,
        ),
        dict(
            self_employment_income=400,
            self_employment_gross_receipts=400,
            miscellaneous_income=600,
            income_not_otherwise_charged=600,
            trading_loss=1_000,
        ),
    )
    trade, misc, elects = _trading_reliefs(sim)
    np.testing.assert_array_equal(trade, [0, 400])
    np.testing.assert_array_equal(misc, [0, 600])
    np.testing.assert_array_equal(elects, [False, False])


@pytest.mark.parametrize(
    "names, expected",
    [
        ([PROPERTY_RELIEF, "married_couples_allowance"], [30, 0]),
        ([PROPERTY_RELIEF], [10, 0]),
        (["married_couples_allowance"], [20, 0]),
        ([], [0, 0]),
    ],
)
def test_earnings_tax_reductions_follow_step_six_and_use_only_excess_property_relief(
    names, expected
):
    person = _Person(
        property_finance_cost_relief=[60, 30],
        property_income_tax=[50, 50],
        married_couples_allowance=[20, 0],
    )

    def params(_):
        return Node(gov=Node(hmrc=Node(income_tax=Node(step_6_tax_reductions=names))))

    np.testing.assert_array_equal(
        np.zeros(2) + earnings_tax_reductions(person, YEAR, params), expected
    )


@pytest.mark.parametrize(
    "exclusions, expected",
    [(None, 286), ([], 2_800), ([ALLOWANCES], 286), ([ALLOWANCES, *EARNINGS], 0)],
)
def test_earnings_slice_obeys_the_reformed_exclusions(exclusions, expected):
    sim = _simulation(dict(employment_income=14_000, property_finance_cost_relief=0))
    params = sim.tax_benefit_system.parameters
    if exclusions is not None:
        params.gov.hmrc.income_tax.earned_taxable_income_exclusions.update(
            period=YEAR, value=exclusions
        )
    np.testing.assert_allclose(
        uc_income_tax_on_earnings_slice(sim.person, YEAR, params),
        [expected],
        atol=0.001,
    )


def test_earnings_slice_adds_trade_only_when_requested():
    sim = _simulation(
        dict(
            employment_income=13_000,
            self_employment_income=2_000,
            trading_allowance_deduction=0,
        )
    )
    params = sim.tax_benefit_system.parameters
    np.testing.assert_allclose(
        uc_income_tax_on_earnings_slice(sim.person, YEAR, params), [486], atol=0.001
    )
    np.testing.assert_allclose(
        uc_income_tax_on_earnings_slice(sim.person, YEAR, params, include_trade=False),
        [86],
        atol=0.001,
    )


def test_public_uc_earnings_tax_works_without_configured_exclusions():
    sim = _simulation(dict(employment_income=14_000))
    params = sim.tax_benefit_system.parameters
    params.gov.hmrc.income_tax.earned_taxable_income_exclusions.update(
        period=YEAR, value=[]
    )
    np.testing.assert_allclose(sim.calculate("earned_taxable_income", YEAR), [14_000])
    np.testing.assert_allclose(
        sim.calculate("uc_income_tax_on_earnings", YEAR), [2_800], atol=0.001
    )


def test_empty_step_six_leaves_income_tax_and_the_uc_earnings_slice_unchanged():
    sim = _simulation(dict(employment_income=14_000))
    params = sim.tax_benefit_system.parameters
    params.gov.hmrc.income_tax.step_6_tax_reductions.update(period=YEAR, value=[])
    np.testing.assert_array_equal(sim.calculate("income_tax_reductions", YEAR), [0])
    np.testing.assert_allclose(
        sim.calculate("income_tax_before_winter_fuel_payment_charge", YEAR),
        [286],
        atol=0.001,
    )
    np.testing.assert_allclose(
        sim.calculate("uc_income_tax_on_earnings", YEAR), [286], atol=0.001
    )


@pytest.mark.parametrize(
    "variable, expected",
    [
        ("non_savings_taxable_income", 152_000),
        ("council_tax_reduction_working_age_unearned_income_tax", 0),
        ("earned_income_tax", 53_703),
        ("property_income_tax", 900),
        ("income_tax_pre_charges", 54_603),
        ("income_tax", 54_603),
    ],
)
def test_empty_earnings_exclusions_count_property_income_once(variable, expected):
    sim = _simulation(
        dict(
            age=40,
            employment_income=150_000,
            property_rental_income=2_000,
            property_income=2_000,
            property_finance_costs=0,
            uses_property_allowance=False,
        )
    )
    sim.set_input("country", YEAR, ["ENGLAND"])
    income_tax = sim.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.earned_taxable_income_exclusions.update(period=YEAR, value=[])

    np.testing.assert_allclose(
        sim.calculate(variable, YEAR), [expected], atol=0.01, rtol=0
    )


@pytest.mark.parametrize(
    "earlier", [[], ["other_tax_credits"]], ids=["first", "after-zero"]
)
def test_public_property_finance_cost_relief_with_no_earlier_reductions(earlier):
    sim = _simulation(
        dict(
            age=40,
            employment_income=14_000,
            property_rental_income=2_000,
            property_income=2_000,
            property_finance_costs=500,
            uses_property_allowance=False,
            other_tax_credits=0,
        )
    )
    sim.set_input("country", YEAR, ["ENGLAND"])
    income_tax = sim.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.step_6_tax_reductions.update(
        period=YEAR, value=[*earlier, PROPERTY_RELIEF]
    )

    for variable, expected in {
        "income_tax_pre_charges": 686,
        PROPERTY_RELIEF: 100,
        "income_tax_reductions": 100,
        "uc_income_tax_on_earnings": 286,
        "income_tax_before_winter_fuel_payment_charge": 586,
        "income_tax": 586,
    }.items():
        np.testing.assert_allclose(
            sim.calculate(variable, YEAR),
            [expected],
            atol=0.001,
            rtol=0,
            err_msg=variable,
        )


def test_empty_earnings_exclusions_keep_savings_and_dividends_separate():
    sim = _simulation(
        dict(
            age=40,
            employment_income=150_000,
            savings_interest_income=1_000,
            dividend_income=1_000,
        )
    )
    sim.set_input("country", YEAR, ["ENGLAND"])
    income_tax = sim.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.earned_taxable_income_exclusions.update(period=YEAR, value=[])

    np.testing.assert_allclose(
        sim.calculate("non_savings_taxable_income", YEAR), [150_000]
    )
    np.testing.assert_allclose(
        sim.calculate("income_tax_pre_charges", YEAR), [54_349.75], atol=0.01, rtol=0
    )


@pytest.mark.parametrize(
    "year, reduction, inputs, expected",
    [
        (
            2025,
            "marriage_allowance_tax_reduction",
            dict(
                employment_income=14_000,
                marriage_allowance=1_260,
                marriage_allowance_appropriate_percentage=0.2,
            ),
            252,
        ),
        (
            2027,
            "pension_tax_allowance",
            dict(
                age=70,
                total_income=13_036.40,
                income_tax_pre_charges=93.28,
            ),
            93.28,
        ),
    ],
)
def test_other_calculated_reductions_can_come_first(year, reduction, inputs, expected):
    when = period(year)
    sim = Simulation(
        situation={
            "people": {"p": {name: {year: value} for name, value in inputs.items()}}
        }
    )
    income_tax = sim.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.step_6_tax_reductions.update(period=when, value=[reduction])

    np.testing.assert_allclose(
        sim.calculate("income_tax_reductions", when), [expected], atol=0.001, rtol=0
    )
