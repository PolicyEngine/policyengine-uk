from contextlib import contextmanager
from typing import NamedTuple, Optional

from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.income_tax import (
    CPS_RESTORED_STATUTORY_DEBIT,
    CPS_SPLIT_ELECTION,
    cps_debit_for_comparison,
    cps_full_transfer_mask,
    cps_income_split_choice,
    statutory_marriage_allowance_value,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input, set_model_value

# The election is weighed on income tax before the winter fuel payment charge.
# The charge is Step 7 tax on a person whose own total income (ITA 2007 s.23
# Step 1) is over the threshold, which the election does not change. So it can
# differ between the two positions only through the benefits that the charge
# and the payment read (ITEPA 2003 s.681I(4)), and the election does not weigh
# effects on benefits. Leaving the charge out keeps benefits out of these
# branches.
COMPARED_TAX = "income_tax_before_winter_fuel_payment_charge"
REDUCTION = "marriage_allowance_tax_reduction"
RECEIPT = "marriage_allowance_if_income_conditions_met"
BRANCH_OUTPUTS = [
    COMPARED_TAX,
    "personal_allowance",
    "allowances",
    "meets_marriage_allowance_income_conditions",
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
]


class Case(NamedTuple):
    """One case a couple's choice compares, as arrays over everyone."""

    # What each person gives up of their personal allowance (s. 55B(6)).
    relinquished: np.ndarray
    # The transfer proposed to each person, or None where the case proposes
    # none and they receive what the simulation's own formula or input gives.
    receivable: Optional[np.ndarray] = None


def tax_positions(homes, period, cases, held):
    """Calculate tax in each case, for the people ``homes`` holds.

    ``cases`` maps each case's name to its Case, and ``held`` each variable
    held (see ``hold``) to the simulation's values. The result maps each
    name to that case's BRANCH_OUTPUTS, over everyone, with nil for the
    people ``homes`` leaves out.

    Where ``homes`` holds the households once for each case, each case is
    set on a copy of its own and one calculation gives them all. Where it
    holds them once (a subset could not be made), the cases are calculated
    one after another.
    """
    if homes.copies == len(cases):
        return calculate_cases(homes, "marriage_allowance_cases", period, cases, held)
    positions = {}
    for name, case in cases.items():
        positions |= calculate_cases(
            homes, f"marriage_allowance_{name}", period, {name: case}, held
        )
    return positions


def calculate_cases(homes, name, period, cases, held):
    """Calculate ``cases`` in one branch, each on its own copy in ``homes``.

    The branch holds the election off. It cuts each person's allowance by
    their case's ``relinquished`` (ITA 2007 s. 55B(6)) and lets the
    allocation search consider any proposed transfer the person could
    receive (s. 25(2)).
    It also holds each variable in ``held`` at the given values, the
    simulation's own values for inputs to income tax the election does not
    change, and the property allowance route (see ``hold``). From
    policyengine-core 3.33, an input set on a branch drops what the branch
    holds that may have been calculated from the value it replaces. A choice
    the simulation made in branches of its own before this election (the
    property allowance route, say) was weighed with an election in force
    there, so without these values the branch would make that choice again
    for the counterfactual it represents. The branch reads the simulation's
    cached arrays, copying each as it first reads it, and is dropped
    afterwards so a later period starts from a fresh branch.
    """
    relinquished = homes.take_each([case.relinquished for case in cases.values()])
    held = {variable: homes.take(value) for variable, value in held.items()}
    with dropped_branch(homes.simulation, name) as branch:
        # A supplied tax is authoritative in the real simulation, but these
        # private counterfactuals must compare formula tax at each allowance
        # cut. Deletion only changes the branch's private storage.
        branch.delete_arrays(COMPARED_TAX, period)
        # An input drops what was calculated after the value it replaces, by
        # going through every variable the branch holds. The simulation settled
        # these choices before this election, so once they are fixed the inputs
        # after them find nothing left to drop.
        fix_choices(branch, period, held)
        branch.set_input(
            "makes_marriage_allowance_election",
            period,
            np.zeros(len(relinquished), dtype=bool),
        )
        branch.set_input("marriage_allowance_relinquished", period, relinquished)
        hold(branch, period, held)
        receivable = proposed_receipts(branch, homes, period, cases)
        if receivable is not None:
            branch.set_input(RECEIPT, period, receivable)
            # Setting it can drop held values too.
            hold(branch, period, held)
        outputs = {
            variable: person_values(branch, variable, period)
            for variable in BRANCH_OUTPUTS
        }
    return {
        case_name: {
            variable: homes.expand(values, copy) for variable, values in outputs.items()
        }
        for copy, case_name in enumerate(cases)
    }


def proposed_receipts(branch, homes, period, cases):
    """What each person of ``branch`` would receive, or None where none of
    ``cases`` proposes a transfer.

    One input holds the receipts of every copy, so the people of a case that
    proposes none need theirs too: the amount the branch gives them without a
    proposal, which is nil under current law, or a supplied amount.
    policyengine-core keeps no result that read a branch whose inputs changed
    afterwards. So that amount is read in a branch of its own: read in
    ``branch``, before the receipts are set there, it would leave the couple's
    choice to be made again each time something reads it.
    """
    proposals = [case.receivable for case in cases.values()]
    if all(proposal is None for proposal in proposals):
        return None
    if all(proposal is not None for proposal in proposals):
        return homes.take_each(proposals)
    with dropped_branch(branch, "marriage_allowance_receipts") as unproposed:
        receipts = copy_of(person_values(unproposed, RECEIPT, period))
    for copy, proposal in enumerate(proposals):
        if proposal is not None:
            homes.set_copy(receipts, copy, proposal)
    return receipts


@contextmanager
def dropped_branch(simulation, name):
    """A branch of ``simulation``, dropped when the block ends."""
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        yield branch
    finally:
        del simulation.branches[name]
        release(branch)


# Choices settled with the election: the property allowance route is weighed
# with the election each route would bring (ITTOIA 2005 s. 783BL). Under the
# CPS reforms, the caller's restored statutory debit and its choice to split
# income are also settled before branching: the branch's inputs replace the
# election and relinquishment that established them. A branch fixes these as
# inputs, as it fixes the election it represents.
SETTLED_WITH_ELECTION = frozenset(
    {"uses_property_allowance", CPS_RESTORED_STATUTORY_DEBIT, CPS_SPLIT_ELECTION}
)


def hold(branch, period, held):
    """Hold each variable in ``held`` in ``branch`` at the simulation's value.

    The branch fixes as inputs what it represents: the election, the amount
    given up and the receipt proposed (set by ``calculate_cases``), and the
    choices settled with the election (SETTLED_WITH_ELECTION). Anything made
    from the branch keeps them, as it keeps the election: a descendant that
    works values out again (a measurement branch, or a counterfactual such
    as Pension Credit's with earnings set to nil) does not settle the route
    again under the branch's election, which no couple chose.

    Every other held value is an amount the election does not change. The
    branch stores a copy of it under its own name as a value it calculated
    (policyengine-core's ``put_in_cache`` with ``derived=True``), which Core
    does not store over an input the branch reads, so a value supplied to
    the simulation stays an input. The branch then works out none of these
    amounts again, whatever the inputs set on it dropped, and a
    counterfactual made from the branch works each calculated one out from
    its own inputs, as one made from the simulation does, whatever the
    order the simulation worked them out in. A copy under the branch's own
    name also survives Core deleting the simulation's copy from the branch
    (the invalidations after a spiral, which a branch inherits). Where Core
    keeps no calculated value (a variable its cache settings exclude), the
    branch works the amount out as the simulation does.

    The choices are fixed first: an input set on the branch drops values
    stored after the variable's earlier values, which would include the
    amounts' copies.
    """
    fix_choices(branch, period, held)
    for variable, value in held.items():
        if variable not in SETTLED_WITH_ELECTION:
            store_calculated(branch, variable, period, value)
    different = sorted(
        variable
        for variable in held
        if branch.get_array(variable, period) is not None
        and not holds(branch, variable, period, held[variable])
    )
    if different:
        # Core keeps an input the branch reads in place of a calculated
        # value. The branch's only inputs are the simulation's own and those
        # calculate_cases sets, so this does not happen.
        raise ValueError(
            f"The {branch.branch_name} branch holds other values than the "
            f"simulation's for {different}."
        )


def fix_choices(branch, period, held):
    """Fix the choices settled with the election as inputs of ``branch``."""
    for variable, value in held.items():
        if variable in SETTLED_WITH_ELECTION:
            set_model_value(branch, variable, period, copy_of(value))


def person_values(branch, variable, period):
    """``variable`` for each person of ``branch``, calculated if need be."""
    return branch.populations["person"](variable, period)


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


def holds(branch, variable, period, value):
    """Whether ``branch`` holds ``value``, bit for bit, for the variable and
    period."""
    current = branch.get_array(variable, period)
    return current is not None and same_bits(current, value)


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


def release(branch):
    """Free the arrays a deleted branch holds.

    policyengine-core records each new branch in every calculation then
    under way, which keeps it until they finish. Without this, the branches
    and their copies of the simulation's arrays would last until the
    calculation that asked for the election (household net income, say)
    ended. The storage is cleared directly: deleting values through the
    branch would record a change in each of those calculations, though
    nothing reads the branch again.
    """
    for population in branch.populations.values():
        population._holders.clear()
    branch._fast_cache = {}
    if hasattr(branch, "_model_values"):
        branch._model_values.clear()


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
        "the election costs."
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
        variable = "marriage_allowance_relinquished"
        value = simulation.get_array(variable, period)
        if value is not None and is_supplied_input(person, variable, period, value):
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

        married_couples_allowance_claimed = person.benunit.any(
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
        # Only someone in could_elect can have a positive saving_if_allowed.
        # Keep their whole household, including the other benefit units.
        # CPS checks whether anyone has a full transfer when adding listed
        # statutory amounts, so keep those households too.
        compare = could_elect if covered is None else could_elect | covered
        nothing = np.zeros_like(transferable)
        cases = {
            "without_election": Case(relinquished=nothing),
            "relinquishing": Case(relinquished=spouse * transferable),
            "receiving": Case(
                relinquished=nothing, receivable=spouse * partner(transferable)
            ),
        }
        with household_subset(
            simulation, "electing_households", compare, copies=len(cases)
        ) as homes:
            positions = tax_positions(homes, period, cases, held)
        without, relinquishing, receiving = positions.values()
        # s. 55B(6): the election cuts the elector's personal allowance by
        # the transferable amount, or to nothing. Where the cut does not
        # lower the allowances deducted from their income (a supplied
        # personal allowance or allowances total, which the cut cannot
        # change, or a reform that replaces them), the branches cannot weigh
        # what electing costs them: their tax would not move and the
        # partner's reduction would come free.
        cut = np.minimum(transferable, without["personal_allowance"])
        allowances_fall = without["allowances"] - relinquishing["allowances"]
        # The tolerance covers float32 rounding. A cut it would swallow (a
        # supplied allowance of a penny, say) must still move the allowances.
        cut_applies = (
            allowances_fall >= cut - 0.01 - 1e-6 * abs(without["allowances"])
        ) & ((cut <= 0) | (allowances_fall > 0))
        # Compare the Step 6 saving after the recipient's allocation with the
        # tax cost of the transferor's reduced personal allowance.
        # Every amount and flag is nil for the people outside the comparison.
        # The simulation keeps its own tax and allowances.
        partner_reduction = partner(without[COMPARED_TAX] - receiving[COMPARED_TAX])
        extra_tax = relinquishing[COMPARED_TAX] - without[COMPARED_TAX]
        saving = np.round(partner_reduction - extra_tax, 2)
        allowed = (
            could_elect
            & (partner_reduction > 0)
            # s. 55C(1)(b): the electing spouse is entitled to an allowance.
            & (without["personal_allowance"] > 0)
            & cut_applies
            # s. 55C(1)(c), (ca): only basic rates once the allowance is cut.
            & relinquishing["meets_marriage_allowance_income_conditions"]
            # s. 55B(2)(b), (ba): the gaining party pays only basic rates.
            & (partner(receiving["meets_marriage_allowance_income_conditions"]) > 0)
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
        # the elder, then the first listed.
        income = person("adjusted_net_income", period)
        other_income = partner(income)
        elder = (
            person.get_rank(person.benunit, -person("age", period), condition=spouse)
            == 0
        )
        first_on_tie = (income < other_income) | ((income == other_income) & elder)
        return (saving_if_allowed > 0) & (
            (saving_if_allowed > other_saving)
            | ((saving_if_allowed == other_saving) & first_on_tie)
        )
