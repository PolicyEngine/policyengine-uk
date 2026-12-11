"""Under a structural reform, the couple still makes the election that leaves
them the least income tax, whatever the simulation worked out first.

The reference supplies each choice (no election, or either spouse electing)
in a simulation of its own and keeps the one with the least tax, so it
depends on nothing the election's branches hold. The reforms and states come
from the independent reviews of PolicyEngine/policyengine-uk#1963 at
e75fe0e693 and fbd111b21e:

1. A charge on what a counterfactual with earnings set to nil leaves as net
   income. Each branch's counterfactual must work net income out again from
   nil earnings, not keep the net income the branch holds (fdaa44a9b5 kept
   it, charged the spouse giving up the allowance on £9,000 of income nobody
   has, and made no election). The same holds after the simulation has
   worked out the amount given up under a supplied election that is then
   deleted, and for a landlord whose property allowance route the
   simulation weighs first (fbd111b21e kept some held values in both).
2. The take-up draw made through a counterfactual, and a charge on the gap
   between adjusted net income and net income in counterfactuals with
   earnings set to nil, which is nil for this couple. Net income and
   adjusted net income must come out of the same counterfactual (fbd111b21e
   kept one and worked out the other, and charged a gap nobody has).
3. A pension charge worked out from the amount given up. The election must
   not need that charge before its branches set the amount (e75fe0e693 held
   it and the calculation went round in a circle).
"""

import numpy as np
import pytest
from policyengine_core.periods import period as as_period
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs_zeroed,
)

TAX_YEAR = 2026
ELECTION = "makes_marriage_allowance_election"
RELINQUISHED = "marriage_allowance_relinquished"
CHOICES = ([False, False], [True, False], [False, True])


class income_tax_charges(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR

    def formula(person, period, parameters):
        gives_up = person(RELINQUISHED, period) > 0
        if not gives_up.any():
            return np.zeros(person.count)
        income = person_variable_with_inputs_zeroed(
            person.simulation, period, ["employment_income"], "net_income"
        )
        return 0.03 * income * gives_up


class ChargeOnACounterfactual(Reform):
    def apply(self):
        self.update_variable(income_tax_charges)


class would_claim_marriage_allowance(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR

    def formula(person, period, parameters):
        given_up = person_variable_with_inputs_zeroed(
            person.simulation, period, [ELECTION], RELINQUISHED
        )
        return given_up == 0


def charge_on_a_gap():
    """income_tax_charges on the gap between adjusted net income and net
    income in counterfactuals with earnings set to nil."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            gives_up = person(RELINQUISHED, period) > 0
            if not gives_up.any():
                return np.zeros(person.count)
            simulation = person.simulation
            net = person_variable_with_inputs_zeroed(
                simulation, period, ["employment_income"], "net_income"
            )
            adjusted = person_variable_with_inputs_zeroed(
                simulation, period, ["employment_income"], "adjusted_net_income"
            )
            return 0.03 * np.maximum(0, adjusted - net) * gives_up

    return income_tax_charges


class TakeUpAndAChargeOnCounterfactuals(Reform):
    def apply(self):
        self.update_variable(would_claim_marriage_allowance)
        self.update_variable(charge_on_a_gap())


class pension_annual_allowance_chargeable_amount(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR

    def formula(person, period, parameters):
        return 2 * person(RELINQUISHED, period)


class PensionChargeOnTheAmountGivenUp(Reform):
    def apply(self):
        self.update_variable(pension_annual_allowance_chargeable_amount)


LANDLORD = dict(
    property_income=800.0, property_rental_income=800.0, property_finance_costs=200.0
)


def couple(ages, reform, election=None, second=None):
    people = {}
    for i, (age, income) in enumerate(zip(ages, [30_000, 9_000])):
        person = {"age": {TAX_YEAR: age}, "employment_income": {TAX_YEAR: income}}
        if i == 1:
            for variable, value in (second or {}).items():
                person[variable] = {TAX_YEAR: value}
        if election is not None:
            person[ELECTION] = {TAX_YEAR: election[i]}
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


def automatic(reform, ages, second):
    return couple(ages, reform, None, second)


def after_a_replayed_election(reform, ages, second):
    # The amount given up is worked out under a supplied election, which is
    # then deleted so the model makes the election. The amount stays cached
    # (deleting an input drops nothing calculated from it), so only the
    # election is compared.
    simulation = couple(ages, reform, [False, False], second)
    simulation.calculate(RELINQUISHED, TAX_YEAR)
    simulation.delete_arrays(ELECTION, as_period(TAX_YEAR))
    return simulation


def net_income_first(reform, ages, second):
    simulation = couple(ages, reform, None, second)
    simulation.calculate("net_income", TAX_YEAR)
    return simulation


# reform, ages, the second spouse's other inputs, how the simulation is made,
# and whether its income tax is compared too.
CASES = {
    "charge on a counterfactual": (
        ChargeOnACounterfactual,
        [70, 70],
        None,
        automatic,
        True,
    ),
    "after a replayed election": (
        ChargeOnACounterfactual,
        [70, 70],
        None,
        after_a_replayed_election,
        False,
    ),
    "with a landlord's route": (
        ChargeOnACounterfactual,
        [70, 70],
        LANDLORD,
        automatic,
        True,
    ),
    "take-up and a gap in counterfactuals": (
        TakeUpAndAChargeOnCounterfactuals,
        [70, 70],
        None,
        net_income_first,
        True,
    ),
    "pension charge on the amount given up": (
        PensionChargeOnTheAmountGivenUp,
        [40, 38],
        None,
        automatic,
        True,
    ),
}


@pytest.mark.parametrize("case", list(CASES))
def test_the_couple_makes_the_least_tax_election(case):
    reform, ages, second, make, compare_tax = CASES[case]
    totals = {
        tuple(choice): couple(ages, reform, choice, second)
        .calculate("income_tax", TAX_YEAR)
        .sum()
        for choice in CHOICES
    }
    least = min(totals, key=totals.get)
    # One choice is strictly cheapest, so the test sees a wrong one.
    assert sorted(totals.values())[0] < sorted(totals.values())[1]
    simulation = make(reform, ages, second)
    election = simulation.calculate(ELECTION, TAX_YEAR)
    assert tuple(bool(x) for x in election) == least, totals
    if compare_tax:
        assert simulation.calculate("income_tax", TAX_YEAR).sum() == totals[least]
