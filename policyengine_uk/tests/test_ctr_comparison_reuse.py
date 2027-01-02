"""Only a changed relief calls for a further tax calculation beside pay."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_council_tax_reduction_tax_relief_branches import (
    DEDUCTION,
    TAX,
    VARIABLE,
    YEAR,
    situation,
)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_pay_ceiling_only_reprices_the_home_with_a_changed_relief(monkeypatch):
    # Interest and wages remove the first pensioner's Pension Tax Allowance.
    # The others are above the taper even on their pensions alone.
    case = {"savings_interest_income": 600, "employment_income": 600}
    sim = Simulation(
        situation=situation(
            [{**case, "state_pension": 13_036}]
            + [{**case, "state_pension": 18_000}] * 20
        )
    )
    sim.calculate(VARIABLE, YEAR)
    formulas = sim.tax_benefit_system.variables[TAX].formulas
    [(start, original)] = formulas.items()
    prices = []

    def priced(person, period, parameters):
        prices.append(person.count)
        return original(person, period, parameters)

    monkeypatch.setitem(formulas, start, priced)
    sim.calculate(DEDUCTION, YEAR)
    # Compare free reliefs for all, then restore pay only for the first.
    assert prices == [21, 1]
