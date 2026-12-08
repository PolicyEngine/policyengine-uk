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


def test_supplied_receipt_does_not_stack_through_earned_income_exclusions():
    simulation = covered_and_uncovered()
    simulation.set_input("marriage_allowance", YEAR, [1_260, 0, 0] * 2)
    income_tax = simulation.tax_benefit_system.parameters.gov.hmrc.income_tax
    exclusions = income_tax.earned_taxable_income_exclusions
    exclusions.update(
        period=str(YEAR), value=[*exclusions(str(YEAR)), "marriage_allowance"]
    )

    # The custom exclusion rules still include the £1,260 for the
    # uncovered recipient, whose supplied receipt also saves £252 at Step 6.
    for variable in ("income_tax", "uc_income_tax_on_earnings"):
        assert simulation.calculate(variable, YEAR) == pytest.approx(
            [972, 0, 0, 2_982, 0, 0]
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
        ("marriage_allowance_receiving", conditional_receipt): [0, 0, 0, 1_260, 0, 0],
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
