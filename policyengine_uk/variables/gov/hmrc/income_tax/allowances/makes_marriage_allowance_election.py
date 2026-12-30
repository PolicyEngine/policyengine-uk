import sys
from contextlib import contextmanager
from typing import NamedTuple, Optional

from policyengine_uk.model_api import *
from policyengine_uk.utils.compared_choices import (
    choice_being_compared,
    compare_choice,
    hold_choice,
)
from policyengine_uk.utils.entries_for_one_year import entered_for
from policyengine_uk.utils.household_subset import household_subset, release_branch
from policyengine_uk.utils.income_tax import (
    CPS_RESTORED_STATUTORY_DEBIT,
    CPS_SPLIT_ELECTION,
    cps_debit_for_comparison,
    cps_full_transfer_mask,
    cps_income_split_choice,
    statutory_marriage_allowance_value,
)
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.stated_heads import stated_heads
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    set_model_value,
    uses_outside_definition,
)
from policyengine_uk.utils.unrelated_inputs import unrelated_rows
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.uses_property_allowance import (
    INDEPENDENT_OF_ROUTE,
    ROUTE_INPUTS,
    compared_gift_aid_charge,
    gives,
    hold_gains_fixed,
)

# The election is weighed on income tax before the winter fuel payment charge.
# The charge is Step 7 tax on a person whose own total income (ITA 2007 s.23
# Step 1) is over the threshold, which the election does not change. So it can
# differ between the two positions only through the benefits that the charge
# and the payment read (ITEPA 2003 s.681I(4)), and the election does not weigh
# effects on benefits. Leaving the charge out keeps benefits out of these
# branches.
COMPARED_TAX = "income_tax_before_winter_fuel_payment_charge"
REDUCTION = "marriage_allowance_tax_reduction"
RELINQUISHED = "marriage_allowance_relinquished"
RECEIPT = "marriage_allowance_if_income_conditions_met"
BRANCH_OUTPUTS = [
    COMPARED_TAX,
    "personal_allowance",
    "allowances",
    "meets_marriage_allowance_income_conditions",
    REDUCTION,
]
# Inputs to income tax that do not depend on the election. They are resolved
# before branching and held at the simulation's values in every branch, so
# the result does not depend on which variable a caller asks for first, and a
# choice made in branches upstream of them (a reform's split of net income, or
# a labour supply response in employment income) is not made again for the
# counterfactual.
INDEPENDENT_OF_ELECTION = [
    "age",
    "employment_income",
    "net_income",
    "adjusted_net_income",
    "gift_aid_grossed_up",
    "gift_aid",
    "blind_persons_allowance",
    "blind_persons_allowance_from_claim",
    "covenanted_payments",
    "charitable_investment_gifts",
    "other_deductions",
    "pension_contributions_relief",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "taxable_property_income",
    "pays_scottish_income_tax",
    "CB_HITC",
    "other_tax_credits",
    "married_couples_allowance",
    "married_couples_allowance_from_claim",
]


class Case(NamedTuple):
    """One election a couple's choice compares, or none, as arrays over
    everyone."""

    # What each person gives up of their personal allowance (s. 55B(6)). The
    # people with a positive amount elect.
    relinquished: np.ndarray
    # The transfer proposed to each person, or None where the case proposes
    # none and they receive what the simulation gives them with no election.
    receivable: Optional[np.ndarray] = None


def tax_positions(homes, period, cases, held, route_inputs):
    """Calculate tax in each case, for the people ``homes`` holds.

    ``cases`` maps each case's name to its Case, ``held`` each variable held
    (see ``hold``) to the simulation's values, and ``route_inputs`` each value
    the property allowance route turns on to the simulation's. The result maps
    each name to that case's BRANCH_OUTPUTS, for the people of one copy.

    Where ``homes`` holds the households once for each case, each case is
    set on a copy of its own and one calculation gives them all. Where it
    holds them once (see ``copies_for``, or a subset could not be made), the
    cases are calculated one after another. The case with no election comes last,
    since it needs the others' reductions (see ``with_gift_aid_charge``).
    """
    if homes.copies == len(cases):
        return calculate_cases(
            homes, "marriage_allowance_cases", period, cases, held, route_inputs
        )
    positions = {}
    for name, case in cases.items():
        positions |= calculate_cases(
            homes,
            f"marriage_allowance_{name}",
            period,
            {name: case},
            held,
            route_inputs,
            earlier=list(positions.values()),
        )
    return positions


def calculate_cases(homes, name, period, cases, held, route_inputs, earlier=()):
    """Calculate ``cases`` in one branch, each on its own copy in ``homes``.

    The people with a positive ``relinquished`` amount elect. The branch cuts
    their allowance by it (ITA 2007 s. 55B(6)) and lets the allocation search
    consider ``receivable``, the transfer each partner could receive (s. 25(2)).
    At most one spouse of a couple elects in a case, as in the couple's real
    choice, so a rule that looks at both spouses reads a position they could
    be in. The branch holds the election and these amounts as values it
    calculated, so a counterfactual made from it with inputs changed makes its own
    election, as one made from the simulation does (``compare_choice``). The branch
    also holds each variable in ``held`` at the given values, the
    simulation's own values for inputs to income tax the election does not
    change, and the property allowance route (see ``hold``). A counterfactual that
    leaves ``route_inputs`` as they are keeps that route (``hold_choice``). From
    policyengine-core 3.33, an input set on a branch drops what the branch
    holds that may have been calculated from the value it replaces. A choice
    the simulation made in branches of its own before this election (the
    property allowance route, say) was weighed with an election in force
    there, so without these values the branch would make that choice again
    for the counterfactual it represents. The branch reads the simulation's
    cached arrays, copying each as it first reads it, and is dropped
    afterwards so a later period starts from a fresh branch.

    The tax includes any Gift Aid shortfall (see ``with_gift_aid_charge``).
    ``earlier`` holds the results of the cases calculated before, each with an
    election.
    """
    relinquished = homes.take_each([case.relinquished for case in cases.values()])
    proposed = {RELINQUISHED: relinquished}
    if any(case.receivable is not None for case in cases.values()):
        # One array holds every copy's receipts. Without an election a person
        # receives nothing (see ``copies_for``).
        proposed[RECEIPT] = homes.take_each(
            [
                np.zeros_like(case.relinquished)
                if case.receivable is None
                else case.receivable
                for case in cases.values()
            ]
        )
    held = {variable: homes.take(value) for variable, value in held.items()}
    route_inputs = {name: homes.take(value) for name, value in route_inputs.items()}
    simulation = homes.simulation
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        # A supplied tax is authoritative in the real simulation, but these
        # private counterfactuals must compare formula tax at each allowance
        # cut. Deletion only changes the branch's private storage.
        branch.delete_arrays(COMPARED_TAX, period)
        donors = gives(branch, period, held["gift_aid"])
        if donors.any():
            hold_gains_fixed(branch, period)
        election = "makes_marriage_allowance_election"
        # Setting an input drops the values that may have been calculated from
        # another election. Then each is held as a value the branch calculated,
        # so a counterfactual made from it makes its own election.
        branch.set_input(election, period, relinquished > 0)
        for variable, values in proposed.items():
            branch.set_input(variable, period, values)
        inputs = {variable: held[variable] for variable in INDEPENDENT_OF_ELECTION}
        compare_choice(branch, election, period, relinquished > 0, inputs)
        for variable, values in proposed.items():
            branch.delete_arrays(variable, period)
            store_calculated(branch, variable, period, values)
        hold(branch, period, held)
        route = "uses_property_allowance"
        hold_choice(branch, route, period, held[route], route_inputs)
        population = branch.populations["person"]
        outputs = {
            variable: population(variable, period) for variable in BRANCH_OUTPUTS
        }
        if donors.any():
            outputs[COMPARED_TAX] = with_gift_aid_charge(
                homes, branch, period, cases, outputs, donors, earlier
            )
    finally:
        del simulation.branches[name]
        release_branch(branch)
    return {
        case_name: {
            variable: homes.one_copy(values, copy)
            for variable, values in outputs.items()
        }
        for copy, case_name in enumerate(cases)
    }


def with_gift_aid_charge(homes, branch, period, cases, outputs, donors, earlier):
    """The compared tax in ``branch``, with the Gift Aid shortfall
    (``gift_aid_charge``) of the ``donors`` whose couple the election could save
    tax.

    Either spouse's change in tax can be offset by their own shortfall. In a case
    with an election, the shortfall counts for the couples it gives a tax
    reduction. With no election, it counts for those that any election gives one,
    here or in the ``earlier`` cases. No other couple may elect, so theirs is
    never weighed.
    """
    reduced = [
        homes.one_copy(outputs[REDUCTION], copy) > 0 for copy in range(len(cases))
    ]
    elections = [position[REDUCTION] > 0 for position in earlier] + [
        gains
        for case, gains in zip(cases.values(), reduced)
        if case.receivable is not None
    ]
    by_any_election = sum(elections) > 0
    gaining = homes.take_each(
        [
            homes.expand(by_any_election if case.receivable is None else gains)
            for case, gains in zip(cases.values(), reduced)
        ]
    )
    weighed = branch.populations["person"].benunit.any(gaining)
    return outputs[COMPARED_TAX] + compared_gift_aid_charge(
        branch, period, donors, weighed
    )


def copies_for(cases, person, period):
    """How many copies of the couples' households to weigh ``cases`` on.

    One for each case, so that one calculation gives them all. That relies on
    two things, which the model's own formulas keep to:

    - A case that proposes no transfer has its receipts held at nil, which is
      what the model's formula gives with no election.
    - Income tax reads nothing beyond a person's own household that repeating
      the households changes (see utils.household_subset).

    A reform's own formula can give a receipt with no election, or read other
    households. A receipt the simulation stores, as an input or as the model's
    own value, may be nonzero. The cases are then weighed one after another, on
    households held once.
    """
    if (
        uses_outside_definition(person)
        or person.simulation.get_array(RECEIPT, period) is not None
    ):
        return 1
    return len(cases)


# Choices settled before the election. Under the CPS reforms, the caller's
# restored statutory debit and its choice to split income are settled before
# branching: the branch's inputs replace the election and relinquishment that
# established them. A branch fixes these as inputs. The property allowance route
# is not one of them (see ``hold``).
SETTLED_WITH_ELECTION = frozenset({CPS_RESTORED_STATUTORY_DEBIT, CPS_SPLIT_ELECTION})


def hold(branch, period, held):
    """Hold each variable in ``held`` in ``branch`` at the simulation's value.

    The branch fixes as inputs the choices settled before the election
    (SETTLED_WITH_ELECTION), and anything made from the branch keeps them.

    Every other held value is an amount the election does not change, or the
    property allowance route, which is weighed first, with the election each
    route would bring (ITTOIA 2005 s. 783BL). The branch stores a copy of it
    under its own name as a value it calculated (policyengine-core's
    ``put_in_cache`` with ``derived=True``), which Core does not store over an
    input the branch reads, so a value supplied to the simulation stays an
    input. The branch then works out none of these amounts again, whatever the
    inputs set on it dropped, and a counterfactual made from the branch works
    each calculated one out from its own inputs, as one made from the
    simulation does, whatever the order the simulation worked them out in. So a
    descendant that works values out again (a measurement branch, or a
    counterfactual such as Pension Credit's with earnings set to nil) chooses
    the route again, as one made from the simulation does once the election is
    made. A copy under the branch's own name also
    survives Core deleting the simulation's copy from the branch (the
    invalidations after a spiral, which a branch inherits). Where Core keeps no
    calculated value (a variable its cache settings exclude), the branch works
    the amount out as the simulation does.

    The choices are fixed first: an input set on the branch drops values
    stored after the variable's earlier values, which would include the
    amounts' copies.
    """
    for variable, value in held.items():
        if variable in SETTLED_WITH_ELECTION:
            set_model_value(branch, variable, period, copy_of(value))
    for variable, value in held.items():
        if variable not in SETTLED_WITH_ELECTION:
            store_calculated(branch, variable, period, value)
    different = sorted(
        variable
        for variable in held
        if branch.get_array(variable, period) is not None
        and not holds(
            branch,
            variable,
            period,
            held[variable],
            rows_held(branch, variable, period),
        )
    )
    if different:
        # Core keeps an input the branch reads in place of a calculated
        # value. The branch's only inputs are the simulation's own and those
        # calculate_cases sets, so this does not happen.
        raise ValueError(
            f"The {branch.branch_name} branch holds other values than the "
            f"simulation's for {different}."
        )


def copy_of(value):
    """A copy of ``value``, its mask included, so a formula that writes into
    the branch's array leaves the simulation's alone."""
    return np.asanyarray(value).copy()


def store_calculated(branch, variable, period, value):
    """Store a copy of ``value`` for the variable and period in ``branch``,
    as a value the branch calculated."""
    branch.get_holder(variable).put_in_cache(
        copy_of(value), period, branch.branch_name, derived=True
    )


def holds(branch, variable, period, value, rows=slice(None)):
    """Whether ``branch`` holds ``value``, bit for bit, for the variable and
    period, in ``rows``."""
    current = branch.get_array(variable, period)
    return current is not None and same_bits(current[rows], np.asanyarray(value)[rows])


def rows_held(branch, variable, period):
    """The rows an input the branch reads was given for. The branch works out
    the others as the simulation does (see ``utils.unrelated_inputs``)."""
    missing = unrelated_rows(branch.get_holder(variable), period, branch.branch_name)
    return slice(None) if missing is None else ~missing


def same_bits(a, b):
    """Whether two arrays hold the same bits, and mask the same entries.

    Bits, not numbers: -0.0 is not 0.0, a NaN matches only the same NaN,
    and the type and shape must match too. An array without a mask masks
    nothing.
    """
    a, b = np.asanyarray(a), np.asanyarray(b)
    mask_a, mask_b = np.ma.getmaskarray(a), np.ma.getmaskarray(b)
    data_a, data_b = np.ma.getdata(a), np.ma.getdata(b)
    return (
        data_a.dtype == data_b.dtype
        and data_a.shape == data_b.shape
        and data_a.tobytes() == data_b.tobytes()
        and mask_a.tobytes() == mask_b.tobytes()
    )


@contextmanager
def room_for_nested_tax():
    """Raise Python's recursion limit while tax is worked out inside tax.

    With labour supply responses, the calculation can already be close to the
    default of 1,000 frames when it reaches the election.
    """
    limit = sys.getrecursionlimit()
    try:
        sys.setrecursionlimit(max(limit, 1_200))
        yield
    finally:
        sys.setrecursionlimit(limit)


class makes_marriage_allowance_election(Variable):
    value_type = bool
    entity = Person
    label = "Makes a Marriage Allowance election"
    documentation = (
        "Whether this person elects to give up part of their personal "
        "allowance so that their spouse or civil partner gets the Marriage "
        "Allowance tax reduction. The couple elects only when the election "
        "is allowed, the spouse who would gain has "
        "would_claim_marriage_allowance true, and electing lowers their "
        "combined income tax before the winter fuel payment charge; of the "
        "directions that meet those conditions, they elect in whichever "
        "lowers it more. Set as an input, an election "
        "is taken to be one the other spouse is entitled to gain from: the "
        "conditions are checked only when the model makes the choice. A "
        "supplied relinquished amount, for anyone in the simulation (people "
        "not given one read as 0), replaces the modelled choice: each spouse "
        "with a positive amount elects, and their partner receives that "
        "amount if they meet the income conditions. The elector's "
        "conditions, take-up and the cut check below are not applied. "
        "Otherwise a supplied receipt or reduction replaces the modelled "
        "choice, and no one elects. The model also does not elect for a "
        "person whose allowances the cut cannot lower (a supplied personal "
        "allowance or allowances total, or a reform that replaces them "
        "without applying the cut), since it could not charge them what "
        "the election costs. "
        "A structural reform can make income tax read a counterfactual with "
        "inputs changed, such as tax without earnings. The counterfactual "
        "makes its own election, while the model weighs one and after it has "
        "made it. It keeps the election being weighed where it leaves the "
        "household's incomes and deductions as they are, and where it is made "
        "while another counterfactual weighs its own. An election supplied as "
        "an input stays in every counterfactual."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007 s. 55B",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/55B",
        ),
        dict(
            title="Income Tax Act 2007 s. 55C",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/55C",
        ),
        dict(
            title="Income Tax Act 2007 s. 55E",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/55E",
        ),
    ]

    def formula(person, period, parameters):
        simulation = person.simulation
        reductions = parameters(period).gov.hmrc.income_tax.step_6_tax_reductions
        if REDUCTION not in reductions:
            return np.zeros(person.count, dtype=bool)
        # A supplied relinquished amount fixes the cut (s. 55B(6)), so it
        # says who elected: each spouse who gave allowance up. Their partner
        # receives the amount if they meet the income conditions.
        value = simulation.get_array(RELINQUISHED, period)
        if value is not None and is_supplied_input(person, RELINQUISHED, period, value):
            return person("is_marriage_allowance_spouse", period) & (value > 0)
        # A supplied receipt or reduction already determines the award. The
        # model cannot add to it by cutting the other spouse's allowance.
        for variable in ("marriage_allowance", REDUCTION):
            value = simulation.get_array(variable, period)
            if value is not None and is_supplied_input(person, variable, period, value):
                return np.zeros(person.count, dtype=bool)

        spouse = person("is_marriage_allowance_spouse", period)
        transferable = statutory_marriage_allowance_value(
            person, "marriage_allowance_transferable_amount", period
        )
        if not (spouse & (transferable > 0)).any():
            return np.zeros_like(spouse)

        def partner(values):
            # The other spouse's value, for each spouse.
            return person.benunit.sum(spouse * values) - spouse * values

        # A claim for Married Couple's Allowance rules the transfer out, even if
        # it gives nothing (s. 55B(2)(d)). An entered amount stands for a claim.
        married_couples_allowance_claimed = entered_for(
            person.benunit, "claims_married_couples_allowance", period
        ) | person.benunit.any(
            spouse & (person("married_couples_allowance", period) > 0)
        )
        # The couple's take-up: an election is made only where the spouse who
        # would gain would claim, the draw that decided take-up when the
        # transfer was modelled on the recipient alone. It is applied to each
        # direction before the couple chooses one, so where both directions
        # save, a refusal in one leaves the other open, and which spouse's
        # draw counts does not turn on a tie-break that other choices (the
        # property allowance route, say) can move.
        partner_would_claim = (
            partner(person("would_claim_marriage_allowance", period)) > 0
        )
        # Only these spouses can elect. Where none can, no branch is needed.
        # The check above reads the transferable amount across the
        # simulation; this one leaves it out for each spouse, so the
        # comparison below decides what a transfer saves, as it did before
        # this early return.
        could_elect = (
            spouse
            & partner_would_claim
            # s. 55B(2)(d): neither spouse claims married couple's allowance.
            & ~married_couples_allowance_claimed
        )
        # Under the CPS full transfer, a covered spouse's statutory
        # transferable amount is nil (statutory_marriage_allowance_value), so
        # electing could never save the couple anything.
        covered = cps_full_transfer_mask(person, period)
        if covered is not None:
            could_elect = could_elect & ~covered
        if not could_elect.any():
            return np.zeros_like(spouse)
        # In a counterfactual made while an election is being weighed, a couple
        # whose inputs are unchanged keeps that election.
        settled, weighed = choice_being_compared(
            person, "makes_marriage_allowance_election", period
        )
        weighed = could_elect & settled & weighed
        could_elect = could_elect & ~settled
        if not could_elect.any():
            return weighed

        held = {}
        # Resolve the caller's debit before the counterfactual inputs replace
        # the election and relinquishment that established it.
        restored_debit = cps_debit_for_comparison(person, period)
        if restored_debit is not None:
            held[CPS_RESTORED_STATUTORY_DEBIT] = restored_debit
        # The CPS marriage-neutral reform also reads its split choice from
        # the pooled savings, dividend, property and trade loss tax bases,
        # not just from net income. Hold the choice itself so those bases
        # cannot re-elect to split in the Marriage Allowance counterfactuals
        # while net income still reflects the original choice.
        if CPS_SPLIT_ELECTION in simulation.tax_benefit_system.variables:
            held[CPS_SPLIT_ELECTION] = cps_income_split_choice(person, period)
        held.update(
            {variable: person(variable, period) for variable in INDEPENDENT_OF_ELECTION}
        )
        # The property allowance route (ITTOIA 2005 s. 783BL) is settled
        # first, each route weighed with the election it would bring. The
        # election is then weighed under that route.
        held["uses_property_allowance"] = person("uses_property_allowance", period)
        route_inputs = {
            variable: person(variable, period)
            for variable in INDEPENDENT_OF_ROUTE + ROUTE_INPUTS
        }
        # Only someone in could_elect can have a positive saving_if_allowed.
        # Keep their whole household, including the other benefit units.
        # CPS checks whether anyone has a full transfer when adding listed
        # statutory amounts, so keep those households too.
        compare = could_elect if covered is None else could_elect | covered
        # The first-listed spouse of each couple.
        first = spouse & (
            person.get_rank(person.benunit, np.zeros(person.count), condition=spouse)
            == 0
        )

        def electing(elector):
            # The elector gives up the transferable amount, and their partner
            # could receive it.
            given_up = elector * transferable
            return Case(relinquished=given_up, receivable=spouse * partner(given_up))

        cases = {
            "first_elects": electing(first),
            "second_elects": electing(spouse & ~first),
            "without_election": Case(relinquished=np.zeros_like(transferable)),
        }
        copies = copies_for(cases, person, period)
        with (
            room_for_nested_tax(),
            household_subset(
                simulation, "electing_households", compare, copies=copies
            ) as homes,
        ):
            positions = tax_positions(homes, period, cases, held, route_inputs)
        first_elects, second_elects, without = positions.values()
        # Each spouse's position in the case in which they elect, and in the
        # case in which their partner does. One pair of cases gives both
        # directions for every couple.
        is_first = homes.one_copy(homes.take(first))
        relinquishing = {
            variable: where(is_first, first_elects[variable], second_elects[variable])
            for variable in BRANCH_OUTPUTS
        }
        receiving = {
            variable: where(is_first, second_elects[variable], first_elects[variable])
            for variable in BRANCH_OUTPUTS
        }
        # s. 55B(6): the election cuts the elector's personal allowance by
        # the transferable amount, or to nothing. Where the cut does not
        # lower the allowances deducted from their income (a supplied
        # personal allowance or allowances total, which the cut cannot
        # change, or a reform that replaces them), the branches cannot weigh
        # what electing costs them: their tax would not move and the
        # partner's reduction would come free.
        amount = homes.one_copy(homes.take(transferable))
        cut = np.minimum(amount, without["personal_allowance"])
        allowances_fall = without["allowances"] - relinquishing["allowances"]
        # The tolerance covers float32 rounding. A cut it would swallow (a
        # supplied allowance of a penny, say) must still move the allowances.
        cut_applies = (
            allowances_fall >= cut - 0.01 - 1e-6 * abs(without["allowances"])
        ) & ((cut <= 0) | (allowances_fall > 0))
        # Compare the fall in the partner's tax with the rise in the elector's
        # own, both in the case in which this spouse elects. Under current
        # law they are the Step 6 saving after the recipient's allocation and
        # the tax cost of the transferor's reduced personal allowance. A charge
        # or relief a reform gives either spouse for the election counts too.
        # Both positions include any Gift Aid shortfall.
        # Only the changes and eligibility flags are zero outside the
        # comparison. The simulation keeps its own tax and allowances.
        partner_saving = partner(
            homes.expand(without[COMPARED_TAX] - receiving[COMPARED_TAX])
        )
        extra_tax = homes.expand(relinquishing[COMPARED_TAX] - without[COMPARED_TAX])
        saving = np.round(partner_saving - extra_tax, 2)
        # What the partner's tax falls by at Step 6. A reform can charge them
        # more than this and still leave the couple paying less.
        partner_reduction = partner(homes.expand(receiving[REDUCTION]))
        recipient_meets_conditions = homes.expand(
            receiving["meets_marriage_allowance_income_conditions"]
        )
        allowed = (
            could_elect
            & (partner_reduction > 0)
            # s. 55C(1)(b): the electing spouse is entitled to an allowance.
            & homes.expand(
                (without["personal_allowance"] > 0)
                & cut_applies
                # s. 55C(1)(c), (ca): only basic rates once the allowance is cut.
                & relinquishing["meets_marriage_allowance_income_conditions"]
            )
            # s. 55B(2)(b), (ba): the gaining party pays only basic rates.
            & (partner(recipient_meets_conditions) > 0)
        )
        # Elect only to lower the couple's tax. Only one spouse elects. s. 55E
        # allows each of them one election and one reduction and does not
        # bar elections both ways, which would lower some couples' tax
        # further (where giving up allowance costs less than the basic rate,
        # as on dividends or at the Scottish starter rate), but HMRC's
        # guidance describes a single transfer from the lower earner.
        saving_if_allowed = where(allowed & (saving > 0), saving, 0)
        other_saving = partner(saving_if_allowed)
        # On a tie the spouse with the lower adjusted net income elects, then
        # the elder, then the head of the family.
        income = person("adjusted_net_income", period)
        other_income = partner(income)
        elder = (
            rank_members(
                person,
                period,
                spouse,
                -person("age", period),
                *stated_heads(person, period),
            )
            == 0
        )
        first_on_tie = (income < other_income) | ((income == other_income) & elder)
        elects = (saving_if_allowed > 0) & (
            (saving_if_allowed > other_saving)
            | ((saving_if_allowed == other_saving) & first_on_tie)
        )
        return elects | weighed
