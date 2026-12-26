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

From the review at 2253efb286:

4. A charge on the property allowance route a measurement branch chooses,
   for a landlord whose finance costs make the route a choice. A branch's
   descendants must keep the route settled with the election, not choose
   it again under the branch's own election, which no couple makes
   (2253efb286 chose it again and made no election).
5. A charge masked in a formula's result. A branch must hold the mask with
   the amount (2253efb286 dropped it and charged a masked amount).

From the three cases being worked out together, each on its own copy of the
couples' households:

6. A receipt the reform gives a spouse with no election, or one stored in the
   simulation, as an input or as the model's own value. The cases that propose
   no receipt must still count it.
7. That receipt, and a charge on what is left of it in a counterfactual with
   earnings set to nil. The cases that propose no receipt must let such a
   counterfactual work it out again, not fix it.
8. A charge on the wealthiest tenth of households. The copies of one household
   must not be ranked against each other.
9. A charge on what the partner would receive in a counterfactual that sets the
   election itself. The cases that propose no receipt must let such a
   counterfactual work it out, not fix it at nil.
10. A charge shared equally among all households. The copies of the couple's
    household must not take shares of it.

Each choice works income tax out once (test_one_choice_makes_one_tax_calculation)
where every formula is the model's own and the simulation stores no receipt. The
reforms here bring formulas of their own, so their cases are weighed one after
another.

Known limits, expected to fail:

11. A charge on what a landlord giving up allowance lets beyond their net
   income in a counterfactual with earnings set to nil. The landlord's route
   settles on the property allowance with their earnings and on actual
   expenses without them. A counterfactual made from a simulation with the
   election supplied chooses the route again; one made from an election
   branch keeps the route the branch fixes, overstates the charge and makes
   no election. Holding the route as calculated passes this case and fails
   case 4, since a measurement branch then chooses the route again under the
   branch's own election: no one rule passes both.
12. A charge on a spouse whose partner gives up allowance. The comparison
    counts the rise in the elector's own tax and the fall in the
    recipient's, so a charge the election puts on the recipient is missed
    and the model elects where no election costs less. fdaa44a9b5 has the
    same limit.
"""

from collections import Counter

import numpy as np
import pytest
from policyengine_core.periods import period as as_period
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.utils.measurement_branches import measurement_branch
from policyengine_uk.utils.supplied_inputs import set_model_value
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
    person_variable_with_inputs_zeroed,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.makes_marriage_allowance_election import (
    COMPARED_TAX,
)

TAX_YEAR = 2026
ELECTION = "makes_marriage_allowance_election"
RELINQUISHED = "marriage_allowance_relinquished"
RECEIPT = "marriage_allowance_if_income_conditions_met"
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


def charge_on_a_letting_gap():
    """income_tax_charges of 15% of what each spouse giving up allowance
    lets beyond their net income in a counterfactual with earnings set to
    nil."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            gives_up = person(RELINQUISHED, period) > 0
            if not gives_up.any():
                return np.zeros(person.count)
            net = person_variable_with_inputs_zeroed(
                person.simulation, period, ["employment_income"], "net_income"
            )
            rent = person("property_rental_income", period)
            return 0.15 * gives_up * np.maximum(0, rent - net)

    return income_tax_charges


class ChargeOnALettingGap(Reform):
    def apply(self):
        self.update_variable(charge_on_a_letting_gap())


def charge_on_a_partners_election():
    """income_tax_charges of £300 on a spouse earning over £20,000 whose
    partner gives up allowance."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            gives_up = person(RELINQUISHED, period) > 0
            partner_gives_up = person.benunit.sum(gives_up) - gives_up > 0
            earns = person("employment_income", period) > 20_000
            return 300 * earns * partner_gives_up

    return income_tax_charges


class ChargeOnAPartnersElection(Reform):
    def apply(self):
        self.update_variable(charge_on_a_partners_election())


def charge_on_a_measured_route():
    """income_tax_charges of £300 on each spouse giving up allowance where a
    measurement branch, without this charge, finds someone in the benefit
    unit on the property allowance route."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            gives_up = person(RELINQUISHED, period) > 0
            if not gives_up.any():
                return np.zeros(person.count)
            measure = measurement_branch(
                person.simulation, "without_route_charge", period, {}
            )
            measure.tax_benefit_system.neutralize_variable("income_tax_charges")
            route = measure.calculate("uses_property_allowance", period)
            return 300 * gives_up * person.benunit.any(route)

    return income_tax_charges


class ChargeOnAMeasuredRoute(Reform):
    def apply(self):
        self.update_variable(charge_on_a_measured_route())


class CB_HITC(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR

    def formula(person, period, parameters):
        # The second spouse's £500 is masked.
        return np.ma.array(
            np.resize([0.0, 500.0], person.count),
            mask=np.resize([False, True], person.count),
            dtype=np.float32,
        )


def charge_on_a_masked_amount():
    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            gives_up = person(RELINQUISHED, period) > 0
            return np.ma.filled(person("CB_HITC", period), 0) * gives_up

    return income_tax_charges


class ChargeOnAMaskedAmount(Reform):
    def apply(self):
        self.update_variable(CB_HITC)
        self.update_variable(charge_on_a_masked_amount())


class marriage_allowance_if_income_conditions_met(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR

    def formula(person, period, parameters):
        # £500 of allowance for a spouse earning over £20,000, or what their
        # partner gives up if that is more.
        given_up = person(ELECTION, period) * person(RELINQUISHED, period)
        earns = person("employment_income", period) > 20_000
        return np.maximum(500 * earns, person.benunit.sum(given_up) - given_up)


class ReceiptWithoutAnElection(Reform):
    def apply(self):
        self.update_variable(marriage_allowance_if_income_conditions_met)


def charge_on_a_receipt_without_earnings():
    """income_tax_charges of 10% of what each person would receive in a
    counterfactual with earnings set to nil."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            receipt = person_variable_with_inputs_zeroed(
                person.simulation,
                period,
                ["employment_income"],
                "marriage_allowance_if_income_conditions_met",
            )
            return 0.1 * receipt

    return income_tax_charges


class ChargeOnAReceiptWithoutEarnings(Reform):
    def apply(self):
        self.update_variable(marriage_allowance_if_income_conditions_met)
        self.update_variable(charge_on_a_receipt_without_earnings())


def charge_on_the_wealthiest():
    """income_tax_charges of £1,000 on each person in the wealthiest tenth
    of households."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            return 1_000 * (person.household("household_wealth_decile", period) == 10)

    return income_tax_charges


class ChargeOnTheWealthiest(Reform):
    def apply(self):
        self.update_variable(charge_on_the_wealthiest())


def charge_on_what_the_partner_would_receive():
    """income_tax_charges on each spouse giving up allowance, of 25% of what
    their partner would receive if they elected."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            gives_up = person(RELINQUISHED, period) > 0
            if not gives_up.any():
                return np.zeros(person.count)
            receipt = person_variable_with_inputs(
                person.simulation, period, {ELECTION: gives_up}, RECEIPT
            )
            return 0.25 * gives_up * (person.benunit.sum(receipt) - receipt)

    return income_tax_charges


class ChargeOnWhatThePartnerWouldReceive(Reform):
    def apply(self):
        self.update_variable(charge_on_what_the_partner_would_receive())


def charge_shared_among_households():
    """income_tax_charges on each spouse giving up allowance, of an equal
    share of £600 for every household in the simulation."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            gives_up = person(RELINQUISHED, period) > 0
            return gives_up * 600 / person.household.count

    return income_tax_charges


class ChargeSharedAmongHouseholds(Reform):
    def apply(self):
        self.update_variable(charge_shared_among_households())


def adults(ages, incomes=(30_000.0, 9_000.0), second=None):
    first, other = (
        {"age": age, "employment_income": income} for age, income in zip(ages, incomes)
    )
    return [first, {**other, **(second or {})}]


OLDER = adults([70, 70])
LANDLORD = adults(
    [70, 70],
    second=dict(
        property_income=800.0,
        property_rental_income=800.0,
        property_finance_costs=200.0,
    ),
)
YOUNGER = adults([40, 38])
# Giving up £1,260 costs the second spouse £200. It saves the first £252, but
# £152 beside the receipt ReceiptWithoutAnElection gives them anyway.
NEARLY_SAVING = adults([40, 38], incomes=(30_000.0, 12_310.0))
# The same £500 supplied, which leaves an election nothing to save.
SUPPLIED_RECEIPT = [
    {**NEARLY_SAVING[0], RECEIPT: 500.0},
    NEARLY_SAVING[1],
]
# Giving up £1,260 costs the second spouse £50 and saves the first £152 beside
# the same receipt. The 10% charge on what they receive adds £126, so it does
# not save the couple anything.
SAVING_LESS_THAN_THE_CHARGE = adults([40, 38], incomes=(30_000.0, 11_560.0))
# The first spouse lets property with finance costs, so their route is a
# choice. It is actual expenses, and the allowance only where both spouses'
# allowances are cut and neither receives.
# The first spouse would give up allowance. With their earnings their route
# is the property allowance; without them, actual expenses.
RELINQUISHING_LANDLORD = [
    dict(
        age=40,
        employment_income=11_000.0,
        property_income=1_700.0,
        property_rental_income=2_000.0,
        property_finance_costs=100.0,
    ),
    dict(age=38, employment_income=30_000.0),
]
LANDLORD_ON_THE_BORDER = [
    dict(
        age=40,
        employment_income=12_500.0,
        property_income=1_200.0,
        property_rental_income=2_000.0,
        property_finance_costs=100.0,
    ),
    dict(age=38, employment_income=9_000.0),
]


def couple(people_inputs, reform, election=None):
    people = {}
    for i, inputs in enumerate(people_inputs):
        person = {variable: {TAX_YEAR: value} for variable, value in inputs.items()}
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


def automatic(reform, people):
    return couple(people, reform)


def after_a_replayed_election(reform, people):
    # The amount given up is worked out under a supplied election, which is
    # then deleted so the model makes the election. The amount stays cached
    # (deleting an input drops nothing calculated from it), so only the
    # election is compared.
    simulation = couple(people, reform, [False, False])
    simulation.calculate(RELINQUISHED, TAX_YEAR)
    simulation.delete_arrays(ELECTION, as_period(TAX_YEAR))
    return simulation


def net_income_first(reform, people):
    simulation = couple(people, reform)
    simulation.calculate("net_income", TAX_YEAR)
    return simulation


def with_receipts_as_the_models_own(reform, people):
    # The receipts are stored as a scenario stores an amount, not as inputs.
    receipts = [inputs.get(RECEIPT, 0.0) for inputs in people]
    simulation = couple(
        [
            {
                variable: value
                for variable, value in inputs.items()
                if variable != RECEIPT
            }
            for inputs in people
        ],
        reform,
    )
    set_model_value(simulation, RECEIPT, TAX_YEAR, np.array(receipts))
    return simulation


# reform, the couple's inputs, how the simulation is made, and whether its
# income tax is compared too.
CASES = {
    "charge on a counterfactual": (ChargeOnACounterfactual, OLDER, automatic, True),
    "after a replayed election": (
        ChargeOnACounterfactual,
        OLDER,
        after_a_replayed_election,
        False,
    ),
    "with a landlord's route": (ChargeOnACounterfactual, LANDLORD, automatic, True),
    "take-up and a gap in counterfactuals": (
        TakeUpAndAChargeOnCounterfactuals,
        OLDER,
        net_income_first,
        True,
    ),
    "pension charge on the amount given up": (
        PensionChargeOnTheAmountGivenUp,
        YOUNGER,
        automatic,
        True,
    ),
    "charge on a measured route": (
        ChargeOnAMeasuredRoute,
        LANDLORD_ON_THE_BORDER,
        automatic,
        True,
    ),
    "charge on a masked amount": (ChargeOnAMaskedAmount, OLDER, automatic, True),
    "receipt without an election": (
        ReceiptWithoutAnElection,
        NEARLY_SAVING,
        automatic,
        True,
    ),
    "supplied receipt": (None, SUPPLIED_RECEIPT, automatic, True),
    "receipt stored as the model's own": (
        None,
        SUPPLIED_RECEIPT,
        with_receipts_as_the_models_own,
        True,
    ),
    "charge on a receipt without earnings": (
        ChargeOnAReceiptWithoutEarnings,
        SAVING_LESS_THAN_THE_CHARGE,
        automatic,
        True,
    ),
    "charge on the wealthiest": (ChargeOnTheWealthiest, YOUNGER, automatic, True),
    "charge on what the partner would receive": (
        ChargeOnWhatThePartnerWouldReceive,
        YOUNGER,
        automatic,
        True,
    ),
    "charge shared among households": (
        ChargeSharedAmongHouseholds,
        YOUNGER,
        automatic,
        True,
    ),
    "charge on a letting gap in a counterfactual": (
        ChargeOnALettingGap,
        RELINQUISHING_LANDLORD,
        automatic,
        True,
    ),
    "charge on a partner's election": (
        ChargeOnAPartnersElection,
        OLDER,
        automatic,
        True,
    ),
}
LIMITS = {
    "charge on a letting gap in a counterfactual": (
        "An election branch fixes the route settled with the election, which a "
        "counterfactual from it keeps (limit 11 in the module docstring)."
    ),
    "charge on a partner's election": (
        "The comparison does not count a charge the election puts on the "
        "recipient (limit 12 in the module docstring)."
    ),
}


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            case,
            marks=pytest.mark.xfail(
                strict=True, raises=AssertionError, reason=LIMITS[case]
            ),
        )
        if case in LIMITS
        else case
        for case in CASES
    ],
)
def test_the_couple_makes_the_least_tax_election(case):
    reform, people, make, compare_tax = CASES[case]
    totals = {
        tuple(choice): couple(people, reform, choice)
        .calculate("income_tax", TAX_YEAR)
        .sum()
        for choice in CHOICES
    }
    least = min(totals, key=totals.get)
    # One choice is strictly cheapest, so the test sees a wrong one.
    assert sorted(totals.values())[0] < sorted(totals.values())[1]
    simulation = make(reform, people)
    election = simulation.calculate(ELECTION, TAX_YEAR)
    assert tuple(bool(x) for x in election) == least, totals
    if compare_tax:
        assert simulation.calculate("income_tax", TAX_YEAR).sum() == totals[least]


HIGHER_BASIC_RATE = {
    "gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2100-12-31": 0.21}
}
# The reform's formulas are part of the model. It gives a full transfer to
# couples with a child under 6, so not to this one.
EXPANDED_MARRIAGE_ALLOWANCE = {
    f"gov.contrib.cps.marriage_tax_reforms.expanded_ma.{name}": {
        "2026-01-01.2100-12-31": value
    }
    for name, value in {"remove_income_condition": True, "max_child_age": 5}.items()
}


@pytest.mark.parametrize(
    "reform, people",
    [
        (None, OLDER),
        (None, LANDLORD),
        (HIGHER_BASIC_RATE, OLDER),
        (EXPANDED_MARRIAGE_ALLOWANCE, OLDER),
    ],
    ids=[
        "current law",
        "with a landlord's route",
        "with a higher basic rate",
        "with the model's own reform formulas",
    ],
)
def test_one_choice_makes_one_tax_calculation(monkeypatch, reform, people):
    simulation = couple(people, reform)
    # The property allowance route is weighed with an election of its own on
    # each route. A choice counts only the tax calculated for it, not the tax
    # calculated for one made inside it.
    under_way, calculations, deciding = [], [], []
    run_formula = Simulation._run_formula

    def counting(self, variable, population, period):
        if variable.name == COMPARED_TAX and (
            self.branch_name.startswith("marriage_allowance_")
        ):
            under_way[-1] += 1
        if variable.name != ELECTION:
            return run_formula(self, variable, population, period)
        under_way.append(0)
        deciding.append((self, str(period)))
        try:
            return run_formula(self, variable, population, period)
        finally:
            calculations.append(under_way.pop())

    monkeypatch.setattr(Simulation, "_run_formula", counting)
    election = simulation.calculate(ELECTION, TAX_YEAR)
    assert election.tolist() == [False, True]
    assert calculations == [1] * len(calculations), calculations
    # The simulation, and each branch that makes a choice, makes it once and
    # keeps it. Core keeps no result that read a branch whose inputs changed
    # afterwards, so such a choice would be made again each time it is read.
    simulation.calculate(ELECTION, TAX_YEAR)
    simulation.calculate("income_tax", TAX_YEAR)
    choices = Counter((id(branch), year) for branch, year in deciding)
    assert choices[id(simulation), str(TAX_YEAR)] == 1
    assert set(choices.values()) == {1}


def test_the_election_works_out_what_core_does_not_keep():
    # With the cache turned off for net income, Core keeps no calculated
    # value of it, so each branch works it out as the simulation does.
    simulation = couple(OLDER, None)
    system = simulation.tax_benefit_system
    had = "cache_blacklist" in vars(system)
    before = vars(system).get("cache_blacklist")
    simulation.opt_out_cache = True
    system.cache_blacklist = {"net_income"}
    try:
        election = simulation.calculate(ELECTION, TAX_YEAR)
        tax = simulation.calculate("income_tax", TAX_YEAR)
    finally:
        if had:
            system.cache_blacklist = before
        else:
            del system.cache_blacklist
    assert [bool(x) for x in election] == [False, True]
    assert list(tax) == [3_234, 0]
