from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    CPS_RESTORED_STATUTORY_DEBIT,
    CPS_SPLIT_ELECTION,
    cps_debit_for_comparison,
    cps_income_split_choice,
    statutory_marriage_allowance_value,
)
from policyengine_uk.utils.income_tax_allocation import forget_kept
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
# counterfactual. The income amounts and benefits after "adjusted_net_income"
# are the ones the allocation of allowances and the Marriage Allowance rate
# test read (utils.income_tax_allocation): held, the branches do not work
# out again the benefits and income behind them.
INDEPENDENT_OF_ELECTION = [
    "age",
    "employment_income",
    "net_income",
    "adjusted_net_income",
    "net_income_before_trade_loss_relief",
    "trade_loss_relief_against_general_income",
    "taxable_employment_income",
    "taxable_self_employment_income",
    "trading_allowance_deduction",
    "taxable_pension_income",
    "social_security_income",
    "taxable_social_security_income",
    "state_pension",
    "carers_allowance",
    "carer_support_payment",
    "taxable_miscellaneous_income",
    "miscellaneous_income_trading_allowance_deduction",
    "taxable_rent_a_room_income",
    "months_since_state_pension_age",
    "pension_annual_allowance_chargeable_amount",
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


def tax_position(simulation, name, period, relinquished, held, *, receivable=None):
    """Calculate tax with a given allowance cut or a proposed receipt.

    The branch holds the election off. It cuts each person's allowance by
    ``relinquished`` (ITA 2007 s. 55B(6)) and lets the allocation search
    consider any proposed transfer the person could receive (s. 25(2)).
    It also holds each variable in ``held`` at the given values, the
    simulation's own values for inputs to income tax the election does not change,
    and the property allowance route. From policyengine-core 3.33, an input
    set on a branch drops what the branch holds that may have been calculated
    from the value it replaces. A choice the simulation made in branches of
    its own before this election (the property allowance route, say) was
    weighed with an election in force there, so without these inputs the
    branch would make that choice again for the counterfactual it represents.
    The branch shares the simulation's cached arrays until it writes, and is
    dropped afterwards so a later period starts from a fresh branch.
    """
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        # A supplied tax is authoritative in the real simulation, but these
        # private counterfactuals must compare formula tax at each allowance
        # cut. Deletion only changes the branch's private storage.
        branch.delete_arrays(COMPARED_TAX, period)
        branch.set_input(
            "makes_marriage_allowance_election",
            period,
            np.zeros(len(relinquished), dtype=bool),
        )
        branch.set_input("marriage_allowance_relinquished", period, relinquished)
        if receivable is not None:
            branch.set_input(
                "marriage_allowance_if_income_conditions_met", period, receivable
            )
        hold(branch, period, held)
        population = branch.populations["person"]
        return {variable: population(variable, period) for variable in BRANCH_OUTPUTS}
    finally:
        del simulation.branches[name]
        release(branch)


def hold(branch, period, held):
    """Hold each variable in ``held`` at the given value in ``branch``.

    Where the branch still holds the given value, it is left as it is: the
    simulation's own value, which the branch shares. Storing it again as an
    input would drop every value the branch holds that was calculated after
    it (policyengine-core 3.33), and the branch would work those out again.
    Any other value is stored as the model's: one an input set on the branch
    has dropped, or one that differs from what the branch holds. Each store
    can drop values calculated after the variable's own, so the check repeats
    until the branch holds every value. A stored value is an input, which no
    later store drops.
    """
    stored = set()
    while True:
        missing = [
            variable
            for variable in held
            if variable not in stored
            and not holds(branch, variable, period, held[variable])
        ]
        if not missing:
            return
        for variable in missing:
            set_model_value(branch, variable, period, held[variable])
            stored.add(variable)


def holds(branch, variable, period, value):
    """Whether ``branch`` holds ``value`` for the variable and period."""
    current = branch.get_array(variable, period)
    if current is None:
        return False
    # The simulation's own array, which the branch shares, is the value.
    return current is value or np.array_equal(np.asarray(current), np.asarray(value))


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
    forget_kept(branch)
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
        could_elect = (
            spouse
            & (transferable > 0)
            & partner_would_claim
            # s. 55B(2)(d): neither spouse claims married couple's allowance.
            & ~married_couples_allowance_claimed
        )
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
        without = tax_position(
            simulation,
            "marriage_allowance_without_election",
            period,
            np.zeros_like(transferable),
            held,
        )
        relinquishing = tax_position(
            simulation,
            "marriage_allowance_relinquishing",
            period,
            spouse * transferable,
            held,
        )
        receiving = tax_position(
            simulation,
            "marriage_allowance_receiving",
            period,
            np.zeros_like(transferable),
            held,
            receivable=spouse * partner(transferable),
        )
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
