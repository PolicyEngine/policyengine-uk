"""How often one simulation of many households works a formula out again (#4060)."""

import collections

import numpy as np
import pytest

from policyengine_uk import Simulation, simulation as module

INCOMES = {
    "employment_income": 31_000.37,
    "self_employment_income": 9_400.19,
    "private_pension_income": 7_300.73,
    "property_income": 5_200.41,
    "savings_interest_income": 640.09,
    "dividend_income": 9_000.55,
    "personal_pension_contributions": 1_200.27,
}
OUTPUTS = (
    "personal_allowance",
    "meets_marriage_allowance_income_conditions",
    "child_benefit_charge_income",
    "income_tax",
    "household_net_income",
)
TAX_FORMULAS = (
    "personal_allowance",
    "received_allowances_savings_income",
    "received_allowances_dividend_income",
    "meets_marriage_allowance_income_conditions",
    "child_benefit_charge_income",
)


def household(number):
    """Each number leaves out another set of the seven amounts."""
    given = [
        amount for place, amount in enumerate(INCOMES) if (number + 1) >> place & 1
    ]
    return {"age": 45, **{name: INCOMES[name] + number for name in given}}


def simulate(people, year):
    names = [f"person_{number}" for number in range(len(people))]
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in zip(names, people)
            },
            "benunits": {f"family_{name}": {"members": [name]} for name in names},
            "households": {
                f"home_{name}": {"members": [name], "region": {year: "LONDON"}}
                for name in names
            },
        }
    )


def test_different_incomes_do_not_multiply_the_tax_calculations(monkeypatch):
    again = collections.Counter()
    separate = module.separate_households

    def counted(simulation, variable, period, first, answers, run, needed=None):
        def once_more():
            again[variable.name] += 1
            return run()

        return separate(simulation, variable, period, first, answers, once_more, needed)

    monkeypatch.setattr(module, "separate_households", counted)
    together = simulate([household(number) for number in range(30)], 2015)
    for name in OUTPUTS:
        together.calculate(name, 2015)
    # Each of the thirty sets of entries used to run these formulas again.
    assert {name: again[name] for name in TAX_FORMULAS if again[name] > 2} == {}


@pytest.mark.parametrize("year", [2015, 2026])
def test_each_household_gets_what_it_gets_alone(year):
    people = [household(number) for number in (0, 5, 32, 95, 126)]
    together = simulate(people, year)
    for place, person in enumerate(people):
        alone = simulate([person], year)
        for name in OUTPUTS:
            np.testing.assert_array_equal(
                together.calculate(name, year)[place], alone.calculate(name, year)[0]
            )
