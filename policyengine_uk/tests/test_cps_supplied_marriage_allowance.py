import pytest
from policyengine_core import periods

from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
    EXPANDED,
    changes,
    couple,
    households,
)
from policyengine_uk.utils.income_tax_allocation import _inputs
from policyengine_uk.utils.income_tax_reductions import (
    tax_left_after_earlier_reductions,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026


def covered_and_uncovered(first=30_000, second=0):
    return Simulation(
        situation=households(
            couple(YEAR, first, second, child_age=4),
            couple(YEAR, first, second, child_age=5),
        ),
        reform=changes(EXPANDED),
    )


def test_supplied_statutory_reduction_does_not_stack_in_either_step_6_total():
    simulation = covered_and_uncovered()
    simulation.set_input("marriage_allowance_tax_reduction", YEAR, [252, 0, 0] * 2)

    # Covered: (30,000 - 2 x 12,570) x 20% = 972.
    # Uncovered: (30,000 - 12,570) x 20% - 252 = 3,234.
    for variable in ("income_tax", "uc_income_tax_on_earnings"):
        assert simulation.calculate(variable, YEAR) == pytest.approx(
            [972, 0, 0, 3_234, 0, 0]
        )


def test_supplied_statutory_reduction_does_not_cap_later_step_6_reliefs():
    simulation = covered_and_uncovered()
    simulation.set_input("marriage_allowance_tax_reduction", YEAR, [252, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.step_6_tax_reductions.update(
        period=str(YEAR),
        value=["marriage_allowance_tax_reduction", "property_finance_cost_relief"],
    )
    period = periods.period(YEAR)
    tax_left = tax_left_after_earlier_reductions(
        simulation.populations["person"],
        period,
        simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        "property_finance_cost_relief",
    )
    assert tax_left == pytest.approx([972, 0, 0, 3_234, 0, 0])


@pytest.mark.parametrize("supply_amount", [False, True])
def test_supplied_statutory_election_only_counts_for_uncovered_spouses(supply_amount):
    simulation = covered_and_uncovered(second=12_000)
    simulation.set_input(
        "makes_marriage_allowance_election", YEAR, [False, True, False] * 2
    )
    transferable = 1_500 if supply_amount else 1_260
    if supply_amount:
        simulation.set_input(
            "marriage_allowance_transferable_amount", YEAR, [0, transferable, 0] * 2
        )

    # CPS transfer is 12,570 - 12,000 = 570, leaving the donor tax-free
    # and the recipient paying (30,000 - 12,570 - 570) x 20% = 3,372.
    # The supplied statutory election only cuts the uncovered donor's
    # allowance and saves their spouse 20% of the statutory amount.
    assert simulation.calculate(
        "marriage_allowance_relinquished", YEAR
    ) == pytest.approx([0, 0, 0, 0, transferable, 0])
    assert simulation.calculate("marriage_allowance", YEAR) == pytest.approx(
        [0, 0, 0, transferable, 0, 0]
    )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [3_372, 0, 0, 3_486 - transferable * 0.2, (transferable - 570) * 0.2, 0]
    )


def test_supplied_statutory_relinquishment_only_cuts_uncovered_allowances():
    simulation = covered_and_uncovered(second=12_000)
    simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * 6)
    simulation.set_input("marriage_allowance_relinquished", YEAR, [0, 1_260, 0] * 2)

    # The uncovered donor's £11,310 allowance leaves £690 at 20%.
    assert simulation.calculate("personal_allowance", YEAR) == pytest.approx(
        [12_570, 12_570, 12_570, 12_570, 11_310, 12_570]
    )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [3_372, 0, 0, 3_486, 138, 0]
    )


@pytest.mark.parametrize(
    "name", ["marriage_allowance", "marriage_allowance_if_income_conditions_met"]
)
def test_supplied_statutory_receipt_only_reduces_uncovered_tax(name):
    simulation = covered_and_uncovered()
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * 6)

    if name != "marriage_allowance":
        assert simulation.calculate("marriage_allowance", YEAR) == pytest.approx(
            [0, 0, 0, 1_260, 0, 0]
        )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [972, 0, 0, 3_234, 0, 0]
    )


@pytest.mark.parametrize(
    "name", ["marriage_allowance", "marriage_allowance_if_income_conditions_met"]
)
def test_supplied_receipt_does_not_stack_through_earned_income_exclusions(name):
    simulation = covered_and_uncovered()
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    simulation.set_input("makes_marriage_allowance_election", YEAR, [False] * 6)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    exclusions = income_tax.earned_taxable_income_exclusions
    exclusions.update(period=str(YEAR), value=[*exclusions(str(YEAR)), name])

    # The custom exclusion rules still include the £1,260 for the
    # uncovered recipient, whose supplied receipt also saves £252 at Step 6.
    for variable in ("income_tax", "uc_income_tax_on_earnings"):
        assert simulation.calculate(variable, YEAR) == pytest.approx(
            [972, 0, 0, 2_982, 0, 0]
        )
    if name == "marriage_allowance_if_income_conditions_met":
        period = periods.period(YEAR)
        inputs = _inputs(
            simulation.populations["person"],
            period,
            simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        )
        assert inputs["earned_exclusions"] == pytest.approx([0, 0, 0, 1_260, 0, 0])


def test_supplied_statutory_limit_is_masked_in_both_step_6_sums_and_subtotal():
    simulation = covered_and_uncovered()
    name = "marriage_allowance_tax_reduction_limit"
    simulation.set_input(name, YEAR, [252, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.step_6_tax_reductions.update(
        period=str(YEAR), value=[name, "property_finance_cost_relief"]
    )
    for variable in ("income_tax", "uc_income_tax_on_earnings"):
        assert simulation.calculate(variable, YEAR) == pytest.approx(
            [972, 0, 0, 3_234, 0, 0]
        )
    period = periods.period(YEAR)
    tax_left = tax_left_after_earlier_reductions(
        simulation.populations["person"],
        period,
        simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        "property_finance_cost_relief",
    )
    assert tax_left == pytest.approx([972, 0, 0, 3_234, 0, 0])


@pytest.mark.parametrize(
    "list_name,variable,expected",
    [
        (
            "adjusted_net_income_components",
            "net_income_before_trade_loss_relief",
            [30_000, 0, 0, 31_260, 0, 0],
        ),
        ("step_5_tax_components", "income_tax_pre_charges", [972, 0, 0, 4_746, 0, 0]),
        ("step_7_additional_tax", "income_tax_charges", [0, 0, 0, 1_260, 0, 0]),
    ],
)
def test_supplied_statutory_amount_is_masked_in_other_tax_lists(
    list_name, variable, expected
):
    simulation = covered_and_uncovered()
    name = "marriage_allowance_if_income_conditions_met"
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    listed = getattr(income_tax, list_name)
    listed.update(period=str(YEAR), value=[*listed(str(YEAR)), name])
    assert simulation.calculate(variable, YEAR) == pytest.approx(expected)


def test_cps_refuses_recursive_unsupplied_statutory_entry_in_allocation():
    simulation = covered_and_uncovered()
    name = "marriage_allowance_tax_reduction_limit"
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    exclusions = income_tax.earned_taxable_income_exclusions
    exclusions.update(period=str(YEAR), value=[*exclusions(str(YEAR)), name])
    period = periods.period(YEAR)
    with pytest.raises(ValueError, match=f"requires a supplied {name}"):
        _inputs(
            simulation.populations["person"],
            period,
            simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
        )


def test_supplied_statutory_amount_is_masked_in_trading_deductions():
    simulation = covered_and_uncovered(first=0)
    simulation.set_input("self_employment_income", YEAR, [30_000, 0, 0] * 2)
    name = "marriage_allowance_if_income_conditions_met"
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.bases.taxable_self_employment_income_deductions.update(
        period=str(YEAR), value=[name]
    )
    for variable in ("taxable_self_employment_income", "total_income_charged_to_tax"):
        assert simulation.calculate(variable, YEAR) == pytest.approx(
            [30_000, 0, 0, 28_740, 0, 0]
        )


def test_supplied_statutory_amount_is_masked_in_winter_fuel_charge_exemption():
    simulation = covered_and_uncovered(first=40_000)
    simulation.set_input("winter_fuel_payment", YEAR, [200, 0, 0] * 2)
    name = "marriage_allowance_if_income_conditions_met"
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    income_tax.charges.winter_fuel_payment.relevant_benefits.update(
        period=str(YEAR), value=[name]
    )
    assert simulation.calculate("winter_fuel_payment_charge", YEAR) == pytest.approx(
        [200, 0, 0, 0, 0, 0]
    )


def test_supplied_statutory_amount_is_masked_in_pension_relief():
    simulation = covered_and_uncovered()
    name = "marriage_allowance_if_income_conditions_met"
    simulation.set_input(name, YEAR, [1_260, 0, 0] * 2)
    pensions = simulation.tax_benefit_system.parameters.gov.hmrc.pensions
    listed = pensions.pensions_programs
    listed.update(period=str(YEAR), value=[*listed(str(YEAR)), name])
    assert simulation.calculate("pension_contributions_relief", YEAR) == pytest.approx(
        [0, 0, 0, 1_260, 0, 0]
    )


def test_supplied_statutory_amounts_do_not_enter_cps_allowance_allocation():
    simulation = covered_and_uncovered(second=12_000)
    simulation.set_input(
        "marriage_allowance_transferable_amount", YEAR, [0, 1_260, 0] * 2
    )
    simulation.set_input("marriage_allowance_reduction_at_stake", YEAR, [252, 0, 0] * 2)

    period = periods.period(YEAR)
    inputs = _inputs(
        simulation.populations["person"],
        period,
        simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax,
    )
    assert inputs["marriage_allowance_reduction"] == pytest.approx([0, 0, 0, 252, 0, 0])
    assert inputs["marriage_allowance_candidate"].tolist() == [
        False,
        False,
        False,
        True,
        False,
        False,
    ]


def test_statutory_counterfactuals_mask_supplied_transferable_amounts(monkeypatch):
    simulation = covered_and_uncovered(second=12_000)
    simulation.set_input("uses_property_allowance", YEAR, [False] * 6)
    simulation.set_input(
        "marriage_allowance_transferable_amount", YEAR, [0, 1_260, 0] * 2
    )
    relinquished = "marriage_allowance_relinquished"
    conditional_receipt = "marriage_allowance_if_income_conditions_met"
    expected = {
        ("marriage_allowance_relinquishing", relinquished): [0, 0, 0, 0, 1_260, 0],
        # The counterfactual's non-spouse entries do not enter the election.
        ("marriage_allowance_receiving", conditional_receipt): [
            0,
            0,
            0,
            1_260,
            0,
            1_260,
        ],
    }
    seen = set()
    set_input = type(simulation).set_input

    def inspect_stored_amount(self, variable_name, period, value):
        set_input(self, variable_name, period, value)
        key = (self.branch_name, variable_name)
        if getattr(self, "parent_branch", None) is simulation and key in expected:
            assert self.get_array(variable_name, period).tolist() == expected[key]
            seen.add(key)

    monkeypatch.setattr(type(simulation), "set_input", inspect_stored_amount)
    assert simulation.calculate("makes_marriage_allowance_election", YEAR).tolist() == [
        False,
        False,
        False,
        False,
        True,
        False,
    ]
    assert seen == set(expected)


def test_cps_off_receiving_counterfactual_keeps_the_childs_tax(monkeypatch):
    situation = couple(YEAR, 30_000, child_age=17)
    situation["people"]["child"]["employment_income"] = {YEAR: 20_000}
    simulation = Simulation(situation=situation)
    simulation.set_input("uses_property_allowance", YEAR, [False] * 3)
    calculate = type(simulation).calculate
    receiving_tax = []

    def inspect_tax(self, variable_name=None, period=None, *args, **kwargs):
        value = calculate(self, variable_name, period, *args, **kwargs)
        if (
            getattr(self, "parent_branch", None) is simulation
            and self.branch_name == "marriage_allowance_receiving"
            and variable_name == "income_tax_before_winter_fuel_payment_charge"
        ):
            receiving_tax.append(value[2])
        return value

    monkeypatch.setattr(type(simulation), "calculate", inspect_tax)
    assert simulation.calculate("makes_marriage_allowance_election", YEAR).tolist() == [
        False,
        True,
        False,
    ]
    assert receiving_tax == pytest.approx([982])
    assert simulation.calculate("income_tax", YEAR) == pytest.approx([3_234, 0, 1_486])


@pytest.mark.parametrize(
    "name,amount",
    [("marriage_allowance", 1_260), ("marriage_allowance_tax_reduction", 252)],
)
@pytest.mark.parametrize("all_zero", [False, True])
def test_cps_off_supplied_statutory_awards_apply_to_the_whole_array(
    name, amount, all_zero
):
    simulation = Simulation(
        situation=households(
            couple(YEAR, 30_000, child_age=None),
            couple(YEAR, 30_000, child_age=None),
        )
    )
    simulation.set_input(name, YEAR, [0 if all_zero else amount, 0, 0, 0])
    assert (
        simulation.calculate("makes_marriage_allowance_election", YEAR).tolist()
        == [False] * 4
    )
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [3_486 if all_zero else 3_234, 0, 3_486, 0]
    )


def test_cps_off_supplied_elections_apply_to_the_whole_array():
    simulation = Simulation(
        situation=households(
            couple(YEAR, 30_000, child_age=None),
            couple(YEAR, 30_000, child_age=None),
        )
    )
    simulation.set_input(
        "makes_marriage_allowance_election", YEAR, [False, True, False, False]
    )
    assert simulation.calculate("marriage_allowance", YEAR).tolist() == [1_260, 0, 0, 0]
    assert simulation.calculate("income_tax", YEAR) == pytest.approx(
        [3_234, 0, 3_486, 0]
    )
