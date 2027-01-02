"""Only the home with excluded income needs the two pensioner tax prices."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_council_tax_reduction_tax_relief_branches import (
    TAX,
    VARIABLE,
    YEAR,
    situation,
)
from policyengine_uk.utils import household_subset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("wages", [0, 600])
@pytest.mark.parametrize("rate", [None, 0.21])
def test_only_one_home_reprices_tax(monkeypatch, wages, rate):
    case = {
        "state_pension": 13_036,
        "employment_income": wages,
        "savings_interest_income": 600,
    }
    reform = (
        None
        if rate is None
        else {"gov.hmrc.income_tax.rates.uk[0].rate": {str(YEAR): rate}}
    )
    sim = Simulation(situation=situation([case] + [{"age": 40}] * 20), reform=reform)
    # The £600 of interest is within the savings allowance. Supply the nil
    # legacy deduction so it cannot pre-price the comparison for everyone.
    sim.set_input(
        "legacy_means_test_uncounted_income_tax_without_earnings", YEAR, [0] * 21
    )
    sim.calculate(TAX, YEAR)
    formulas = sim.tax_benefit_system.variables[TAX].formulas
    [(start, original)] = formulas.items()
    prices = []
    copies = []
    restrict = household_subset._restrict

    def priced(person, period, parameters):
        prices.append(person.count)
        return original(person, period, parameters)

    def restricted(branch, positions, count):
        if branch.branch_name.startswith("council_tax_reduction_other_tax"):
            copies.append(branch.branch_name)
        return restrict(branch, positions, count)

    monkeypatch.setitem(formulas, start, priced)
    monkeypatch.setattr(household_subset, "_restrict", restricted)
    sim.calculate(VARIABLE, YEAR)
    if wages:
        sim.calculate("council_tax_reduction_tax_with_held_reliefs", YEAR)
    # Pension Credit prices wages once for everyone. The assessment without
    # earnings and the price with reliefs held each run once for this home.
    assert sorted(prices) == [1, 1] + ([21] if wages else [])
    # One comparison and one restricted copy of each current-law baseline.
    assert copies == ["council_tax_reduction_other_tax"] * len(
        household_subset._with_baselines(sim)
    )
