from inspect import signature
from pathlib import Path

from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_gains import RESPONSE_VARIABLES
from policyengine_uk.utils.compared_choices import (
    choice_being_compared,
    compare_choice,
)
from policyengine_uk.utils.household_subset import household_subset, release_branch
from policyengine_uk.utils.income_tax import (
    CPS_RESTORED_STATUTORY_DEBIT,
    cps_debit_for_comparison,
)
from policyengine_uk.utils.state_pension import _abolished
from policyengine_uk.utils.supplied_inputs import set_model_value
from policyengine_uk.utils.unrelated_inputs import people_not_given

# Inputs to income tax that do not depend on how property profits are
# computed. Resolving them before branching lets both branches reuse them.
INDEPENDENT_OF_ROUTE = [
    "taxable_employment_income",
    "taxable_self_employment_income",
    "taxable_pension_income",
    "taxable_social_security_income",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "taxable_miscellaneous_income",
    "pays_scottish_income_tax",
    "other_tax_credits",
]
# The property amounts the choice reads, and the deductions the tax reads. A
# counterfactual that leaves all of these, and the incomes above, as they are
# keeps the route being compared.
ROUTE_INPUTS = [
    "property_income",
    "overseas_property_income",
    "taxable_rent_a_room_income",
    "property_rental_income",
    "property_receipts_within_allowance",
    "property_allowance_deduction_if_used",
    "deductible_property_finance_costs",
    "property_finance_costs_relievable",
    "age",
    "gift_aid",
    "blind_persons_allowance",
    "blind_persons_allowance_from_claim",
    "covenanted_payments",
    "charitable_investment_gifts",
    "other_deductions",
    "pension_contributions_relief",
    "net_pay_pension_relief",
]
# Rounds of decisions within a household before the routes are taken as
# settled. Members' routes interact only through small amounts (such as the
# Marriage Allowance, or a shared winter fuel payment and so its charge), so
# a second round rarely changes anything.
MAX_ROUNDS = 3
# Only the winter fuel payment charge is bounded separately. Each route
# includes the Gift Aid shortfall under its own Marriage Allowance election.
INCOME_TAX_PARTS = [
    "income_tax_before_winter_fuel_payment_charge",
    "winter_fuel_payment_charge",
    "gift_aid_charge",
]
# The tax before the charge, and the most the charge could be, need nobody's
# benefits; the charge itself needs everyone's.
CEILING = "winter_fuel_payment_charge_ceiling"
BEFORE_CHARGE = [
    "income_tax_before_winter_fuel_payment_charge",
    "gift_aid_charge",
    CEILING,
]
# What the ceiling bounds: the charge, the payments it recovers and
# entitlement to them, as the model works them out. Neutralising one of them
# leaves the charge nil, within the ceiling.
CHARGE_DEFINITIONS = [
    "winter_fuel_payment_charge",
    "winter_fuel_payment",
    "pension_age_winter_heating_payment",
    "winter_fuel_payment_eligible",
    "pawhp_eligible",
]


def ceiling_bounds_the_charge(simulation, period):
    """Whether ``people_bounded_by_the_ceiling`` finds a bound for everyone."""
    bounded, entered = people_bounded_by_the_ceiling(simulation, period)
    return bounded and not entered.any()


def people_bounded_by_the_ceiling(simulation, period):
    """Whether income tax is tax before the charge plus the charge, and the
    ceiling bounds the charge, for the period.

    Both hold while the model works out income tax, the ceiling, the charge,
    the payments it recovers and entitlement to them itself: no input sets
    one for the period (a household calculation can give a payment to a
    person under pensionable age), and no structural reform replaces one (a
    reform can taper the charge) or neutralises income tax or the ceiling.
    Nothing calculates them before this election, which they all wait on, so
    a value held for the period is an input. Where a situation gave it to
    some households only, the ceiling still bounds the others' charge.

    Returns whether both hold for anyone, and the people for whom they do not.
    """
    everyone = np.ones(simulation.populations["person"].count, dtype=bool)
    system = simulation.tax_benefit_system
    income_tax = system.get_variable("income_tax")
    # A neutralised variable keeps its parts but is nil.
    if (
        list(income_tax.adds or ()) != INCOME_TAX_PARTS
        or income_tax.formulas
        or income_tax.is_neutralized
        or system.get_variable(CEILING).is_neutralized
    ):
        return False, everyone
    entered = ~everyone
    for name in ["income_tax", CEILING] + CHARGE_DEFINITIONS:
        if simulation.get_array(name, period) is not None:
            others = people_not_given(simulation, name, period)
            if others is None:
                return False, everyone
            entered |= ~others
    for name in [CEILING] + CHARGE_DEFINITIONS:
        formula = system.get_variable(name).get_formula(period)
        if formula is None:
            return False, everyone
        # The model keeps each formula in a file named after its variable
        # under policyengine_uk/variables. A replacement kept in such a file
        # would pass; structural reforms live elsewhere (policyengine_uk/
        # reforms, or the caller's own code).
        source = Path(formula.__code__.co_filename)
        if source.name != f"{name}.py" or "variables" not in source.parts:
            return False, everyone
    return True, entered


def compare_route(branch, period, route, inputs, debit, *, fixed):
    """Set the property allowance route that ``branch`` works out tax on.

    A counterfactual made from the branch with inputs changed chooses its own
    route (``compare_choice``), as one made from the simulation does once the
    choice is made. ``fixed`` stores the route as an input instead: then every
    counterfactual keeps it, as it keeps a caller's. ``inputs`` are the values the
    choice reads."""
    name = "uses_property_allowance"
    # Setting an input drops the values that may have been calculated from
    # another route.
    branch.set_input(name, period, route)
    # Hold the original debit afterwards, in the order of the people here.
    if debit is not None:
        set_model_value(branch, CPS_RESTORED_STATUTORY_DEBIT, period, debit)
    if not fixed:
        compare_choice(branch, name, period, route, inputs)


def hold_gains_fixed(branch, period):
    """Measuring a response would repeat the allowance choices via CGT."""
    for variable in RESPONSE_VARIABLES:
        if not branch.tax_benefit_system.get_variable(variable).is_neutralized:
            branch.set_input(
                variable, period, branch.populations["person"].empty_array()
            )


def gives(branch, period, net_gift):
    """Donors, by their net gift or by a gross amount entered in its place."""
    gross_gift = branch.get_array("gift_aid_grossed_up", period)
    return (net_gift > 0) | (False if gross_gift is None else gross_gift > 0)


def compared_gift_aid_charge(branch, period, donors, weighed=True):
    """The charge on ``donors`` in a comparison's own branch.

    Only the charge on the people in ``weighed`` can change the choice, so it is
    nil for others. The branch holds the tax already, so most donors cost no more
    than a look at whether it covers the gift. Where the charge is supplied, or a
    reform switches it off or changes it in any way, read the variable for donors'
    households. A charge that a reform puts on people who give nothing isn't seen.
    """
    person = branch.populations["person"]
    if not donors.any():
        return person.empty_array()
    system = branch.tax_benefit_system
    variable = system.get_variable("gift_aid_charge")
    formula = variable.get_formula(period)
    if (
        branch.get_array("gift_aid_charge", period) is None
        and not _abolished(branch, "gift_aid_charge", period)
        # Core sets the first for a variable that a reform updates.
        and variable.baseline_variable is None
        and variable.defined_for is None
        and formula is not None
        and "donors" in signature(formula).parameters
    ):
        homes = person.household.any(donors)
        charge = formula(person, period, system.parameters, homes & weighed)
        return charge.astype(variable.dtype)
    with household_subset(branch, "compared_donors", donors) as homes:
        person = homes.simulation.populations["person"]
        return homes.expand(person("gift_aid_charge", period))


def with_route(
    households,
    name,
    period,
    uses_allowance,
    variables,
    restored_debit,
    inputs,
    fixed=False,
    deciding=None,
):
    """Each person's values of the variables with the given choices of
    property allowance, worked out in a branch of the households subset
    (utils.household_subset), and nil for the people it leaves out.

    A route can change the person's total income, which is after the
    property allowance, and their Pension Credit, and so whether the winter
    fuel payment charge applies (s.681I(1)(b) and (4)). ``inputs`` and
    ``fixed`` say how counterfactuals made from the branch treat the route
    (``compare_route``). The branch shares the
    subset's cached arrays until it writes, and is dropped afterwards so
    a later period starts from a fresh branch.

    ``deciding`` marks the people whose route is being decided. Only their
    benefit units weigh ``gift_aid_charge``, so it is nil for everyone else.
    """
    simulation = households.simulation
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        donors = gives(branch, period, households.take(inputs["gift_aid"]))
        if donors.any():
            hold_gains_fixed(branch, period)
        compare_route(
            branch,
            period,
            households.take(uses_allowance),
            {variable: households.take(values) for variable, values in inputs.items()},
            restored_debit,
            fixed=fixed,
        )
        person = branch.populations["person"]
        # The full tax can also read the charge indirectly via benefits.
        # Cache it after fixing the route so those reads use the same choice.
        if "income_tax" in variables:
            charge = compared_gift_aid_charge(branch, period, donors)
            branch.get_holder("gift_aid_charge").put_in_cache(
                charge, period, branch.branch_name, derived=True
            )
        weighed = True
        if deciding is not None:
            weighed = person.benunit.any(households.take(deciding))
        return [
            households.expand(
                compared_gift_aid_charge(branch, period, donors, weighed)
                if variable == "gift_aid_charge"
                else person(variable, period)
            )
            for variable in variables
        ]
    finally:
        # Core keeps a removed branch until the outermost calculation ends.
        release_branch(simulation.branches.pop(name))


class uses_property_allowance(Variable):
    value_type = bool
    entity = Person
    label = "Uses the property allowance"
    documentation = (
        "Whether the person's property profits are computed with the property "
        "allowance, by full relief or an election for partial relief, rather "
        "than with actual expenses and the finance-cost tax reduction. The "
        "two cannot be combined. Full relief applies to receipts within the "
        "allowance unless the person elects out of it, and partial relief "
        "only if they elect for it; with finance costs to relieve, each "
        "election is made only if it lowers the income tax of the person's "
        "benefit unit, including the winter fuel payment charge, with "
        "everyone else's route held fixed. That tax includes the spouse's, "
        "which the route can move through the Marriage Allowance election. "
        "Tax before the charge settles that comparison "
        "wherever the most the charges could be on either route "
        "(winter_fuel_payment_charge_ceiling) cannot reverse it; the charge "
        "itself, which needs everyone's benefits on each route, is worked "
        "out only where it can. Where an input or a structural reform "
        "replaces income tax, the ceiling, the charge, the payments it "
        "recovers or entitlement to them, or a reform neutralises income tax "
        "or the ceiling, the ceiling does not apply and every choice is "
        "compared on income tax including the charge. "
        "A reform can make income tax read a counterfactual with inputs "
        "changed, such as income without earnings. The counterfactual chooses "
        "its own route, while the model compares routes and after it has "
        "chosen, so the comparison weighs the tax the person then pays. It "
        "keeps the route being compared where it leaves the household's "
        "incomes, property amounts and deductions as they are, where it is "
        "made while another counterfactual compares its own routes, where the "
        "comparison is on income tax including the charge, and where the "
        "calculation that benefits use works the tax out again "
        "(income_tax_with_inputs_zeroed, for one). A route "
        "supplied as an input stays in every counterfactual. "
        "Ties keep the default, so a person with receipts within the "
        "allowance keeps full relief even where electing out would carry "
        "finance costs forward. Without finance costs to relieve, the "
        "allowance is used whenever it lowers taxable property income, "
        "without comparing tax. Under current law that is always the lower "
        "tax before the winter fuel payment charge. A structural reform can "
        "make it the higher tax, such as one that charges a couple who elect "
        "for the Marriage Allowance only where someone uses the property "
        "allowance; the model does not look for that. While the winter fuel "
        "payment charge has effect the allowance can "
        "rarely cost more: the lower tax can lower the income tax the "
        "Pension Credit formula deducts "
        "(legacy_means_test_deducted_income_tax), which raises the income "
        "Pension Credit counts and can end an award that exempts the person "
        "from the charge. The deduction moves with the route where earnings "
        "carry tax on the profits, and, without earnings, where the profits "
        "change the tax on income Pension Credit counts: through its share "
        "of a general tax reduction, the Marriage Allowance or the personal "
        "allowance taper. "
        "The model does not compare routes for these landlords, because "
        "that works out the benefits on both routes for the whole "
        "population and made simulations several times slower; on the "
        "Enhanced FRS the comparison changed no one's tax."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 783BE",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BE",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 783BJ",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BJ",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 783BK",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BK",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 783BL",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BL",
        ),
    ]

    def formula(person, period, parameters):
        deduction = person("property_allowance_deduction_if_used", period)
        profit = person("property_income", period) - person(
            "deductible_property_finance_costs", period
        )
        lowers_income = deduction > 0
        # The finance-cost reduction needs property profits to relieve.
        reduction_at_stake = (
            person("property_finance_costs_relievable", period) > 0
        ) & ((profit > 0) | (person("overseas_property_income", period) != 0))
        # Without a reduction at stake, lower taxable property income means
        # lower tax before the winter fuel payment charge (under current law; a
        # structural reform can change that, see the documentation), so the allowance
        # is used without comparing. The charge can rarely reverse that
        # (lower tax can lower the tax the Pension Credit formula deducts,
        # and so end Pension Credit and with it the exemption, s.681I(4));
        # see the documentation for when that happens and why it is not
        # compared.
        uses = lowers_income & ~reduction_at_stake
        choosing = lowers_income & reduction_at_stake
        if not choosing.any():
            # Nobody has a choice to weigh: skip the branches.
            return uses
        # Full relief applies unless electing out of it (s. 783BJ) lowers
        # tax; partial relief applies only if electing for it (s. 783BK)
        # lowers tax. Until a person decides, they keep that default.
        full_relief = person("property_receipts_within_allowance", period)
        inputs = {
            variable: person(variable, period)
            for variable in INDEPENDENT_OF_ROUTE + ROUTE_INPUTS
        }
        simulation = person.simulation
        # In a counterfactual made while a route is being compared, whoever's
        # inputs are unchanged keeps that route.
        settled, compared = choice_being_compared(
            person, "uses_property_allowance", period
        )
        choosing = choosing & ~settled
        uses = where(settled, compared, uses)
        if not choosing.any():
            return uses
        route = where(choosing, full_relief, uses)
        # One person per household decides at a time, with everyone else's
        # route held fixed: another member's route can move this person's
        # tax (a partner's through the Marriage Allowance; anyone's, through
        # the shared winter fuel payment, when it changes who is entitled),
        # and comparing their switches at once would count that. Rounds
        # repeat until nobody in the household changes, for at most
        # MAX_ROUNDS: routes still changing in the last round are kept as
        # they stand. With one person deciding in a household, everyone
        # else's route is fixed throughout, so one round settles it.
        # Households do not move each other's tax, so each keeps its own
        # place in that order, and every household's next decision is
        # compared in the same pair of branches.
        order = person.get_rank(
            person.household, np.zeros(person.count), condition=choosing
        )
        deciders = person.household.sum(choosing)
        rank = np.zeros(person.count, dtype=int)
        rounds = np.ones(person.count, dtype=int)
        changed = np.zeros(person.count, dtype=bool)
        done = deciders == 0
        bounded, entered = people_bounded_by_the_ceiling(simulation, period)
        # A landlord weighs the benefit unit's tax because the route can change
        # a spouse's Marriage Allowance.
        benunit_total = person.benunit.sum
        restored_debit = cps_debit_for_comparison(person, period)
        # The comparisons concern only the households with someone choosing,
        # so they run in a branch holding only those households.
        with household_subset(
            simulation, "property_allowance_households", choosing
        ) as households:
            if restored_debit is not None:
                restored_debit = households.take(restored_debit)
            while not done.all():
                deciding = choosing & ~done & (order == rank)
                using = route | deciding
                not_using = route & ~deciding
                if bounded:
                    tax_using, gift_using, most_charge_using = with_route(
                        households,
                        "property_allowance_used",
                        period,
                        using,
                        BEFORE_CHARGE,
                        restored_debit,
                        inputs,
                        False,
                        deciding,
                    )
                    tax_not_using, gift_not_using, most_charge_not_using = with_route(
                        households,
                        "property_allowance_not_used",
                        period,
                        not_using,
                        BEFORE_CHARGE,
                        restored_debit,
                        inputs,
                        False,
                        deciding,
                    )
                    tax_using = benunit_total(tax_using + gift_using)
                    tax_not_using = benunit_total(tax_not_using + gift_not_using)
                    most_charge_using = benunit_total(most_charge_using)
                    most_charge_not_using = benunit_total(most_charge_not_using)
                    # Nothing bounds the charge where an input sets it.
                    most_charge_using = where(entered, np.inf, most_charge_using)
                    most_charge_not_using = where(
                        entered, np.inf, most_charge_not_using
                    )
                    # On each route the charge is between nothing and its
                    # ceiling, so the allowance saves at least the saving before
                    # the charge less the ceiling using it, and at most that
                    # saving plus the ceiling not using it. Where those bounds
                    # share a sign, beyond a penny and float32 rounding, the
                    # choice is the one tax including the charge gives.
                    saving = tax_not_using - tax_using
                    rounding = 0.01 + 1e-6 * (abs(tax_using) + abs(tax_not_using))
                    unsettled = (
                        deciding
                        & ((most_charge_using > 0) | (most_charge_not_using > 0))
                        & (saving - most_charge_using < rounding)
                        & (saving + most_charge_not_using > -rounding)
                    )
                else:
                    # Nothing bounds the charge: every choice turns on it.
                    most_charge_using = most_charge_not_using = np.full(
                        person.count, np.inf
                    )
                    unsettled = deciding
                if (deciding & ~unsettled).any():
                    # The rest wait, and their households with them, until no
                    # household can decide without the charge.
                    deciding = deciding & ~unsettled
                else:
                    # Every household's next decision turns on the charge:
                    # compare them all on income tax including it, worked out on
                    # each route where some ceiling is above nothing (where it is
                    # nothing, so is the charge, and tax before it is the tax).
                    if (unsettled & (most_charge_using > 0)).any():
                        (tax_using,) = with_route(
                            households,
                            "property_allowance_used",
                            period,
                            using,
                            ["income_tax"],
                            restored_debit,
                            inputs,
                            True,
                        )
                        tax_using = benunit_total(tax_using)
                    if (unsettled & (most_charge_not_using > 0)).any():
                        (tax_not_using,) = with_route(
                            households,
                            "property_allowance_not_used",
                            period,
                            not_using,
                            ["income_tax"],
                            restored_debit,
                            inputs,
                            True,
                        )
                        tax_not_using = benunit_total(tax_not_using)
                # Round the tax saving to the nearest penny.
                saving = np.round(tax_not_using - tax_using, 2)
                prefers_allowance = where(full_relief, saving >= 0, saving > 0)
                decided = where(deciding, prefers_allowance, route)
                changed = changed | person.household.any(decided != route)
                route = decided
                # Each household that decided moves to its next decider, and at
                # the end of a round to another round or to its settled routes.
                moved = person.household.any(deciding)
                rank = where(moved, rank + 1, rank)
                round_over = moved & (rank == deciders)
                again = round_over & changed & (deciders > 1) & (rounds < MAX_ROUNDS)
                done = done | (round_over & ~again)
                rank = where(again, 0, rank)
                rounds = where(again, rounds + 1, rounds)
                changed = changed & ~round_over
        return route
