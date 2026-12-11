"""Under a structural reform, the couple still makes the election that leaves
them the least income tax.

The reference supplies each choice (no election, or either spouse electing)
in a simulation of its own and keeps the one with the least tax, so it
depends on nothing the election's branches hold. Each reform comes from the
independent review of PolicyEngine/policyengine-uk#1963 at e75fe0e693:

1. A charge on what a counterfactual with earnings set to nil leaves as net
   income. Each branch's counterfactual must work net income out again from
   nil earnings, not keep the net income the branch holds (fdaa44a9b5 kept it,
   charged the spouse giving up the allowance on £9,000 of income nobody has,
   and made no election).
2. A pension charge worked out from the amount given up. The election must
   not need that charge before its branches set the amount (e75fe0e693 held
   it and the calculation went round in a circle).
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs_zeroed,
)

TAX_YEAR = 2026
CHOICES = ([False, False], [True, False], [False, True])


class income_tax_charges(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR

    def formula(person, period, parameters):
        gives_up = person("marriage_allowance_relinquished", period) > 0
        if not gives_up.any():
            return np.zeros(person.count)
        income = person_variable_with_inputs_zeroed(
            person.simulation, period, ["employment_income"], "net_income"
        )
        return 0.03 * income * gives_up


class ChargeOnACounterfactual(Reform):
    def apply(self):
        self.update_variable(income_tax_charges)


class pension_annual_allowance_chargeable_amount(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR

    def formula(person, period, parameters):
        return 2 * person("marriage_allowance_relinquished", period)


class PensionChargeOnTheAmountGivenUp(Reform):
    def apply(self):
        self.update_variable(pension_annual_allowance_chargeable_amount)


def couple(ages, earnings, reform, election=None):
    people = {}
    for i, (age, income) in enumerate(zip(ages, earnings)):
        person = {"age": {TAX_YEAR: age}, "employment_income": {TAX_YEAR: income}}
        if election is not None:
            person["makes_marriage_allowance_election"] = {TAX_YEAR: election[i]}
        people[f"spouse_{i}"] = person
    names = list(people)
    return Simulation(
        situation={
            "people": people,
            "benunits": {"couple": {"members": names, "is_married": {TAX_YEAR: True}}},
            "households": {"home": {"members": names, "region": {TAX_YEAR: "LONDON"}}},
        },
        reform=reform,
    )


@pytest.mark.parametrize(
    "reform, ages",
    [(ChargeOnACounterfactual, [70, 70]), (PensionChargeOnTheAmountGivenUp, [40, 38])],
)
def test_the_couple_makes_the_least_tax_election(reform, ages):
    earnings = [30_000, 9_000]
    totals = {
        tuple(choice): couple(ages, earnings, reform, choice)
        .calculate("income_tax", TAX_YEAR)
        .sum()
        for choice in CHOICES
    }
    least = min(totals, key=totals.get)
    # One choice is strictly cheapest, so the test sees a wrong one.
    assert sorted(totals.values())[0] < sorted(totals.values())[1]
    simulation = couple(ages, earnings, reform)
    election = simulation.calculate("makes_marriage_allowance_election", TAX_YEAR)
    assert tuple(bool(x) for x in election) == least
    assert simulation.calculate("income_tax", TAX_YEAR).sum() == totals[least]
