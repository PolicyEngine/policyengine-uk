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
   for a landlord whose finance costs make the route a choice. A measurement
   branch made from an election branch makes its own election and chooses the
   route again, as one made from the simulation does (2253efb286 weighed the
   route with both spouses electing, and made no election).
5. A charge masked in a formula's result. A branch must hold the mask with
   the amount (2253efb286 dropped it and charged a masked amount).

From #3045, which PolicyEngine/policyengine-uk#1963 left as limits:

6. A charge on what a landlord giving up allowance lets beyond their net
   income in a counterfactual with earnings set to nil. The landlord's route
   settles on the property allowance with their earnings and on actual
   expenses without them. A counterfactual made from a simulation with the
   election supplied chooses the route again, and so must one made from an
   election branch. A branch that fixed the route overstated the charge and
   made no election. The branches that compare the landlord's routes must let
   it be chosen again too: with £10,900 of earnings, holding the route there
   put the landlord on actual expenses, on which no election pays.
7. A charge on a spouse whose partner gives up allowance, whether the reform
   reads the amount given up or the election. Each branch must have one
   elector, so the charge falls on their partner only. With both spouses
   electing in one branch, the charge landed on the wrong side of the
   comparison and the model elected where no election costs less.
8. A charge on what tax without earnings would be. The calculation without
   earnings makes its own election while the model weighs one, as it does once
   the election is made, so the charge weighed is the charge paid.
9. A charge on a low earner that their election lifts, beside a charge on
   their partner of more than the £252 reduction. The election raises the
   partner's tax but lowers the couple's, so the model must make it.

From the three cases being worked out together, each on its own copy of the
couples' households:

10. A receipt the reform gives a spouse with no election, or one stored in the
    simulation, as an input or as the model's own value. The case with no
    election must still count it.
11. That receipt, and a charge on what is left of it in a counterfactual with
    earnings set to nil. Nobody elects there, so an election brings no charge.
    Each case must let such a counterfactual work the receipt out again, not
    fix it.
12. A charge on the wealthiest tenth of households. The copies of one household
    must not be ranked against each other.
13. A charge on what each person would receive in a counterfactual that sets the
    election itself. It is the same in all three cases, so the case with no
    election must let such a counterfactual work it out, not fix it at nil.
14. A charge shared equally among all households. The copies of the couple's
    household must not take shares of it.

Each choice works income tax out once (test_one_choice_makes_one_tax_calculation)
where every formula is the model's own and the simulation stores no receipt. The
reforms here bring formulas of their own, so their cases are weighed one after
another. test_the_least_tax_election_by_hand weighs its cases both ways: a formula
that keeps to each household's own members must see the same position in a copy.
"""

from collections import Counter

import numpy as np
import pytest
from policyengine_core.periods import period as as_period
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable, where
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
TAX = "income_tax_before_winter_fuel_payment_charge"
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


def charge_on_a_letting_gap(rate=0.15):
    """income_tax_charges of 15%, or another rate, of what each spouse giving up allowance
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
            return rate * gives_up * np.maximum(0, rent - net)

    return income_tax_charges


class ChargeOnALettingGap(Reform):
    def apply(self):
        self.update_variable(charge_on_a_letting_gap())


class HigherChargeOnALettingGap(Reform):
    def apply(self):
        self.update_variable(charge_on_a_letting_gap(0.18))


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


def charge_read_from_a_partners_election():
    """The same £300, read from the election and not the amount given up."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            elects = person(ELECTION, period)
            partner_elects = person.benunit.sum(elects) - elects > 0
            earns = person("employment_income", period) > 20_000
            return 300 * earns * partner_elects

    return income_tax_charges


class ChargeReadFromAPartnersElection(Reform):
    def apply(self):
        self.update_variable(charge_read_from_a_partners_election())


def charge_an_election_moves():
    """income_tax_charges of £400 on a spouse earning £20,000 or less who gives
    up no allowance, and of £300 on one earning more whose partner does."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            gives_up = person(RELINQUISHED, period) > 0
            partner_gives_up = person.benunit.sum(gives_up) - gives_up > 0
            earns = person("employment_income", period) > 20_000
            return where(earns, 300 * partner_gives_up, 400 * ~gives_up)

    return income_tax_charges


class ChargeAnElectionMoves(Reform):
    def apply(self):
        self.update_variable(charge_an_election_moves())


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


def charge_on_tax_without_earnings(rate):
    """income_tax_charges on each spouse with earnings who gives up allowance:
    ``rate`` times the income tax their partner would pay if nobody had
    earnings. A negative rate is a relief."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            earns = person("employment_income", period) > 0
            if not earns.any():
                return np.zeros(person.count)
            tax = person_variable_with_inputs_zeroed(
                person.simulation, period, ["employment_income"], TAX
            )
            gives_up = person(RELINQUISHED, period) > 0
            return rate * earns * gives_up * (person.benunit.sum(tax) - tax)

    return income_tax_charges


class ChargeOnTaxWithoutEarnings(Reform):
    def apply(self):
        self.update_variable(charge_on_tax_without_earnings(2))


class ReliefOnTaxWithoutEarnings(Reform):
    def apply(self):
        self.update_variable(charge_on_tax_without_earnings(-2))


def charge_on_the_election_without_earnings(rate):
    """income_tax_charges of ``rate`` times the allowance each spouse would give up if
    nobody had earnings, whatever they give up. The calculation without earnings
    has the charge too, and works it out from another without earnings."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            return rate * person_variable_with_inputs_zeroed(
                person.simulation, period, ["employment_income"], RELINQUISHED
            )

    return income_tax_charges


class ChargeOnTheElectionWithoutEarnings(Reform):
    def apply(self):
        self.update_variable(charge_on_the_election_without_earnings(0.1))


class HigherChargeOnTheElectionWithoutEarnings(Reform):
    def apply(self):
        self.update_variable(charge_on_the_election_without_earnings(0.3))


def charge_on_the_election_with_half_the_pay():
    """income_tax_charges of 10% of the allowance each spouse who elects would give
    up on half the pay. The calculation with half the pay has the charge too, and
    works it out from another with a quarter of the pay."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            half = {"employment_income": person("employment_income", period) / 2}
            given_up = person_variable_with_inputs(
                person.simulation, period, half, RELINQUISHED
            )
            return 0.1 * given_up * (person(RELINQUISHED, period) > 0)

    return income_tax_charges


class ChargeOnTheElectionWithHalfThePay(Reform):
    def apply(self):
        self.update_variable(charge_on_the_election_with_half_the_pay())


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


def charge_on_what_each_would_receive():
    """income_tax_charges of 25% of what each person would receive if the
    lower paid of the couple elected."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            spouse = person("is_marriage_allowance_spouse", period)
            pay = spouse * person("employment_income", period)
            partners_pay = spouse * (person.benunit.sum(pay) - pay)
            receipt = person_variable_with_inputs(
                person.simulation, period, {ELECTION: pay < partners_pay}, RECEIPT
            )
            return 0.25 * receipt

    return income_tax_charges


class ChargeOnWhatEachWouldReceive(Reform):
    def apply(self):
        self.update_variable(charge_on_what_each_would_receive())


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
# the same receipt. A 10% charge on what they receive would be £126, so an
# election that brought it would not pay.
SAVING_LESS_THAN_A_CHARGE = adults([40, 38], incomes=(30_000.0, 11_560.0))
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
LOWER_PAID_LANDLORD = [
    dict(RELINQUISHING_LANDLORD[0], employment_income=10_900.0),
    RELINQUISHING_LANDLORD[1],
]
# With receipts within the £1,000 allowance the default is full relief, and a
# landlord with no other income keeps it: every route leaves no tax.
WITHIN_THE_ALLOWANCE = [
    dict(
        age=40,
        employment_income=12_000.0,
        property_income=800.0,
        property_rental_income=800.0,
        property_finance_costs=50.0,
    ),
    dict(age=38, employment_income=14_000.0),
]
AT_THE_ALLOWANCE = [
    dict(
        age=40,
        employment_income=11_000.0,
        property_income=1_000.0,
        property_rental_income=1_000.0,
        property_finance_costs=400.0,
    ),
    dict(age=38, employment_income=13_000.0),
]
# Without earnings nobody in the first two couples elects, and the second
# spouse pays (13,000 - 12,570) x 20% = 86. In the third the first spouse elects.
PENSIONS_AND_PAY = [
    dict(age=60, employment_income=100.0, private_pension_income=11_900.0),
    dict(age=60, employment_income=17_000.0, private_pension_income=13_000.0),
]
MORE_PAY = [dict(PENSIONS_AND_PAY[0], employment_income=1_200.0), PENSIONS_AND_PAY[1]]
ELECTS_WITHOUT_PAY = [
    dict(age=60, employment_income=3_000.0, private_pension_income=9_000.0),
    dict(age=60, private_pension_income=20_000.0),
]
PENSIONS_ONLY = [
    dict(age=60, private_pension_income=9_000.0),
    dict(age=60, private_pension_income=20_000.0),
]
# Without earnings the first spouse has 3,000 of savings interest, and the second
# a pension of 13,000 and the property.
PARTNER_LETS_PROPERTY = [
    dict(age=60, employment_income=12_000.0, savings_interest_income=3_000.0),
    dict(
        age=72,
        employment_income=5_000.0,
        private_pension_income=13_000.0,
        property_income=1_700.0,
        property_rental_income=2_000.0,
        property_finance_costs=100.0,
    ),
]
# The first spouse lets property with finance costs, so their route is a
# choice. With the election the couple makes (the second spouse's), it is actual
# expenses. It would be the property allowance if both spouses' allowances were
# cut and neither received anything.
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
# Donors whose Income Tax may not cover the 25p reclaimed on each £1 they give.
SMALL_GIFT = adults([40, 38], incomes=(13_830.0, 12_569.0))
SMALL_GIFT[0]["gift_aid"] = 0.40
LARGER_GIFT = [dict(SMALL_GIFT[0], gift_aid=1.20), SMALL_GIFT[1]]
GIFT_WITHOUT_TAX = adults([40, 38], second=dict(gift_aid=1_200.0))
GIFT_AND_PENSION = adults([40, 38], incomes=(15_000.0, 9_000.0))
GIFT_AND_PENSION[0].update(gift_aid=800.0, personal_pension_contributions=1_500.0)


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
    "charge on a lower paid landlord's letting gap": (
        ChargeOnALettingGap,
        LOWER_PAID_LANDLORD,
        automatic,
        True,
    ),
    "higher charge on a letting gap": (
        HigherChargeOnALettingGap,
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
    "charge read from a partner's election": (
        ChargeReadFromAPartnersElection,
        OLDER,
        automatic,
        True,
    ),
    "charge an election moves": (ChargeAnElectionMoves, OLDER, automatic, True),
}


@pytest.mark.parametrize("case", CASES)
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
        "2025-01-01.2100-12-31": value
    }
    for name, value in {"remove_income_condition": True, "max_child_age": 5}.items()
}


@pytest.mark.parametrize(
    "reform, people, election, tax",
    [
        # £30,000 of pay: 17,430 x 20% = 3,486. The landlord gives up 1,260 for
        # a £252 reduction, 3,234. Their 11,000 of pay and 2,000 of rent less
        # the 1,000 property allowance leave 690 over 11,310: 138. With no
        # earnings they would deduct actual expenses, for net income of 1,700,
        # so the charge is 15% x (2,000 - 1,700) = 45. No election costs 3,486.
        (ChargeOnALettingGap, RELINQUISHING_LANDLORD, [True, False], [183, 3_234]),
        # The same with 10,900 of pay: 590 over 11,310, 118, and the 45.
        (ChargeOnALettingGap, LOWER_PAID_LANDLORD, [True, False], [163, 3_234]),
        # The same as the first with a charge of 18% x 300 = 54.
        (
            HigherChargeOnALettingGap,
            RELINQUISHING_LANDLORD,
            [True, False],
            [192, 3_234],
        ),
        # The landlord uses the allowance, so their income without earnings is
        # nil and an election brings a charge of 15% x 800 = 120. It would cost
        # them (12,000 - 11,310) x 20% + 120 = 258 and save 252. So no one
        # elects: (14,000 - 12,570) x 20% = 286.
        (ChargeOnALettingGap, WITHIN_THE_ALLOWANCE, [False, False], [0, 286]),
        # A charge of 18% x 1,000 = 180, to save (13,000 - 12,570) x 20% = 86.
        (HigherChargeOnALettingGap, AT_THE_ALLOWANCE, [False, False], [0, 86]),
        # Electing would save £252 and cost the £300 charge.
        (ChargeOnAPartnersElection, OLDER, [False, False], [3_486, 0]),
        (ChargeReadFromAPartnersElection, OLDER, [False, False], [3_486, 0]),
        # 3,486 and the £400 charge with no election; 3,486 - 252 + 300 with one.
        (ChargeAnElectionMoves, OLDER, [False, True], [3_534, 0]),
        # The first spouse's election would cost them (12,000 - 11,310) x 20%
        # and a charge of 2 x 86, 310 in all, and save 252.
        (ChargeOnTaxWithoutEarnings, PENSIONS_AND_PAY, [False, False], [0, 3_486]),
        # Electing takes the first spouse's own tax from 106 to 358, for a
        # relief of 172 and the partner's 252.
        (ReliefOnTaxWithoutEarnings, MORE_PAY, [True, False], [186, 3_234]),
        # The first spouse pays 10% x 1,260 whether they elect or not. Electing
        # costs them (12,000 - 11,310) x 20% = 138 and saves 252.
        (
            ChargeOnTheElectionWithoutEarnings,
            ELECTS_WITHOUT_PAY,
            [True, False],
            [264, 1_234],
        ),
        # Neither spouse has earnings, so a calculation without them keeps the
        # election being weighed. It would save 252 and bring a charge of
        # 30% x 1,260 = 378, so nobody elects: (20,000 - 12,570) x 20% = 1,486.
        (
            HigherChargeOnTheElectionWithoutEarnings,
            PENSIONS_ONLY,
            [False, False],
            [0, 1_486],
        ),
        # Without earnings the first spouse's election would save 252 and bring
        # a charge of 30% x 1,260 = 378, so nobody elects and there is no charge.
        # With earnings it costs them (12,000 - 11,310) x 20% = 138, their savings
        # being in the starting rate band. The second spouse pays
        # (18,000 + 2,000 - 1,000 - 12,570) x 20% - 252 = 1,034.
        (
            HigherChargeOnTheElectionWithoutEarnings,
            PARTNER_LETS_PROPERTY,
            [True, False],
            [138, 1_034],
        ),
        # Without earnings nobody elects or receives anything, so the charge is
        # nil in every case. Electing costs the second spouse
        # (11,560 - 11,310) x 20% = 50 and leaves the first 3,486 - 252. With no
        # election the first pays 3,486 - 100, for the £500 they receive anyway.
        (
            ChargeOnAReceiptWithoutEarnings,
            SAVING_LESS_THAN_A_CHARGE,
            [False, True],
            [3_234, 50],
        ),
        # Alone in the simulation, the couple's household is in the top tenth, and
        # each spouse pays £1,000 whoever elects.
        (ChargeOnTheWealthiest, YOUNGER, [False, True], [4_234, 1_000]),
        # The first spouse pays 25% x 1,260 = 315 whoever elects, and 252 less
        # where the second does.
        (ChargeOnWhatEachWouldReceive, YOUNGER, [False, True], [3_549, 0]),
        # On half the pay the first spouse's election would cost them
        # (11,950 - 11,310) x 20% = 128 and a charge of 126, and save 252. So
        # nobody elects there, and on full pay the election brings no charge.
        (
            ChargeOnTheElectionWithHalfThePay,
            PENSIONS_AND_PAY,
            [True, False],
            [138, 3_234],
        ),
        # Nobody lets property, so this reform charges none of these donors.
        # The election takes the first spouse's tax from 252 to nil and costs the
        # second (12,569 - 11,310) x 20% = 251.80. No tax is left to cover the
        # 10p reclaimed on the gift, so the first pays it. The couple saves 10p.
        (ChargeOnALettingGap, SMALL_GIFT, [False, True], [0.10, 251.80]),
        # The same with 30p reclaimed, more than the 20p saved.
        (ChargeOnALettingGap, LARGER_GIFT, [False, False], [252, 0]),
        # The second spouse has no tax, so they pay the 300 reclaimed on their
        # gift whoever elects. Electing saves the first 252.
        (ChargeOnALettingGap, GIFT_WITHOUT_TAX, [False, True], [3_234, 300]),
        # The first spouse's tax is (13,500 - 12,570) x 20% = 186, or 486 with
        # the pension contribution left in their income. The election leaves
        # 486 - 252 = 234 of that, which covers the 200 reclaimed.
        (ChargeOnALettingGap, GIFT_AND_PENSION, [False, True], [0, 0]),
    ],
    ids=[
        "letting gap",
        "lower paid landlord",
        "higher charge",
        "receipts within the allowance",
        "receipts at the allowance",
        "partner charged",
        "read from the election",
        "charge moved",
        "charge on tax without earnings",
        "relief on tax without earnings",
        "charge on the election without earnings",
        "charge that stops the election of a couple with no earnings",
        "charge that stops the election without earnings",
        "charge on a receipt without earnings",
        "charge on the wealthiest",
        "charge on what each would receive",
        "charge on the election with half the pay",
        "small gift",
        "gift that costs more than the election saves",
        "gift by a spouse with no tax",
        "gift by a spouse who pays into a pension",
    ],
)
@pytest.mark.parametrize("together", [False, True], ids=["one by one", "together"])
def test_the_least_tax_election_by_hand(
    reform, people, election, tax, together, monkeypatch
):
    """The model weighs these reforms' cases one after another, since it can't
    tell what an outside formula reads. These formulas keep to each household's
    own members, so weighing the cases together must give the same choice."""
    simulation = couple(people, reform)
    election_of = simulation.tax_benefit_system.get_variable(ELECTION).get_formula()
    if together:
        monkeypatch.setitem(
            election_of.__globals__, "uses_outside_definition", lambda person: False
        )
    weighed = []
    get_branch = Simulation.get_branch

    def record(self, name="branch", *args, **kwargs):
        weighed.append(name)
        return get_branch(self, name, *args, **kwargs)

    monkeypatch.setattr(Simulation, "get_branch", record)
    assert simulation.calculate(ELECTION, TAX_YEAR).tolist() == election
    np.testing.assert_allclose(
        simulation.calculate("income_tax", TAX_YEAR), tax, atol=0.01
    )
    assert ("marriage_allowance_cases" in weighed) == together
    assert ("marriage_allowance_first_elects" in weighed) != together


@pytest.mark.parametrize(
    "reform, people",
    [
        (None, OLDER),
        (None, LANDLORD),
        (None, GIFT_WITHOUT_TAX),
        (HIGHER_BASIC_RATE, OLDER),
        (EXPANDED_MARRIAGE_ALLOWANCE, OLDER),
    ],
    ids=[
        "current law",
        "with a landlord's route",
        "with a donor whose tax doesn't cover the gift",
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


@pytest.mark.parametrize(
    "reform, people",
    [
        (ChargeOnTaxWithoutEarnings, PENSIONS_AND_PAY),
        (ReliefOnTaxWithoutEarnings, MORE_PAY),
        (ChargeOnTheElectionWithoutEarnings, ELECTS_WITHOUT_PAY),
        (HigherChargeOnTheElectionWithoutEarnings, PARTNER_LETS_PROPERTY),
        (ChargeOnTheElectionWithHalfThePay, PENSIONS_AND_PAY),
        (ChargeOnALettingGap, LOWER_PAID_LANDLORD),
        (ChargeOnALettingGap, WITHIN_THE_ALLOWANCE),
    ],
    ids=[
        "charge",
        "relief",
        "election without earnings",
        "no election without earnings",
        "half the pay",
        "landlord",
        "small receipts",
    ],
)
def test_the_couple_pays_the_tax_the_election_was_weighed_on(reform, people):
    """Each choice is stored as if the model had made it, not as an input, so a
    calculation without earnings makes its own. The couple pays the least."""
    totals = {}
    for choice in CHOICES:
        simulation = couple(people, reform)
        simulation.get_holder(ELECTION).put_in_cache(
            np.array(choice), as_period(TAX_YEAR), simulation.branch_name, derived=True
        )
        totals[tuple(choice)] = simulation.calculate(TAX, TAX_YEAR).sum()
    simulation = couple(people, reform)
    assert simulation.calculate(TAX, TAX_YEAR).sum() == min(totals.values()), totals
    chosen = tuple(simulation.calculate(ELECTION, TAX_YEAR).tolist())
    assert totals[chosen] == min(totals.values())


@pytest.mark.parametrize("first", ["uses_property_allowance", ELECTION, "income_tax"])
@pytest.mark.parametrize(
    "reform, people",
    [
        (ChargeOnALettingGap, RELINQUISHING_LANDLORD),
        (ChargeOnALettingGap, LOWER_PAID_LANDLORD),
        (HigherChargeOnALettingGap, RELINQUISHING_LANDLORD),
    ],
    ids=["letting gap", "lower paid landlord", "higher charge"],
)
def test_supplying_the_election_the_model_makes_changes_nothing(reform, people, first):
    """The landlord uses the property allowance (1,000 less of income than their
    receipts, against 300 of actual expenses) whether the model makes the
    election or is given it, and whichever it works out first."""
    model = couple(people, reform)
    model.calculate(first, TAX_YEAR)
    supplied = couple(people, reform, [True, False])
    supplied.calculate(first, TAX_YEAR)
    for simulation in (model, supplied):
        assert simulation.calculate(ELECTION, TAX_YEAR).tolist() == [True, False]
        route = simulation.calculate("uses_property_allowance", TAX_YEAR)
        assert route.tolist() == [True, False]
    np.testing.assert_array_equal(
        model.calculate("income_tax", TAX_YEAR),
        supplied.calculate("income_tax", TAX_YEAR),
    )


def test_a_supplied_route_stays_in_every_counterfactual():
    """With the property allowance supplied, the counterfactual without earnings
    uses it too: net income of 2,000 less 1,000, so the charge is 15% of 1,000.
    118 + 150 + 3,234 is more than 3,486, so no one elects."""
    people = [dict(LOWER_PAID_LANDLORD[0], uses_property_allowance=True)]
    people.append(dict(LOWER_PAID_LANDLORD[1], uses_property_allowance=False))
    simulation = couple(people, ChargeOnALettingGap)
    assert simulation.calculate(ELECTION, TAX_YEAR).tolist() == [False, False]
    tax = couple(people, ChargeOnALettingGap, [True, False]).calculate(
        "income_tax", TAX_YEAR
    )
    np.testing.assert_allclose(tax, [268, 3_234], atol=0.01)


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
