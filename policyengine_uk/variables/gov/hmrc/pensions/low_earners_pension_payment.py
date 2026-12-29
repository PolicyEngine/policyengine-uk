from policyengine_uk.model_api import *
from policyengine_uk.utils.child_benefit import (
    child_benefit_charge_percentage,
    round_down_to_pounds,
)
from policyengine_uk.utils.entries_for_one_year import entered_for
from policyengine_uk.utils.exact_amounts import ExactAmounts
from policyengine_uk.utils.exact_parts import exact_from_parts
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.income_tax import (
    ALLOWANCES,
    STATUTORY_MARRIAGE_ALLOWANCE,
    add_with_statutory_marriage_allowance,
    effective_income_tax_allowances,
    employee_pension_relief,
    statutory_marriage_allowance_value,
    uses_welsh_income_tax,
    welsh_income_tax_scale,
)
from policyengine_uk.utils.income_tax_reductions import add_step_6_reductions
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)
from policyengine_uk.variables.gov.hmrc.income_tax.charges.winter_fuel_payment_charge import (
    WINTER_FUEL_PAYMENTS,
)

# s. 193A(2)(b)(i): one measure of the relief leaves out the reduction for the
# married couple's allowance (ITA 2007 Part 3 Chapter 3). The Marriage
# Allowance is in Chapter 3A, which the section does not name, so it counts.
EXCLUDED_REDUCTIONS = ("capped_mcad", "community_investment_tax_relief")
MARRIAGE_ALLOWANCE = "marriage_allowance_tax_reduction"
PERSONAL_ALLOWANCE = "personal_allowance"
# Income stored in 32 bits can pass a limit that it only reaches.
HALF_PENNY = 0.005
# Choices the model makes from the tax position. They stay as made when tax is
# worked out again without the contributions, except an election the person
# could not then have made (see ``payment_to``).
CHOICES = (
    "makes_marriage_allowance_election",
    "marriage_allowance_relinquished",
    "uses_property_allowance",
)


# An entered result describes the actual tax bill. Recompute each part
# that can change with pension relief, including the allocation of allowances.
# Keep income sources, credits and the choices above as supplied.
TAX_RESULTS = (
    "total_income_charged_to_tax",
    "total_income",
    PERSONAL_ALLOWANCE,
    ALLOWANCES,
    "received_allowances_earned_income",
    "received_allowances_savings_income",
    "received_allowances_dividend_income",
    "trade_loss_relief_against_savings_and_dividends",
    "non_savings_income_after_allowances",
    "taxable_property_income_after_allowances",
    "earned_taxable_income",
    "non_savings_taxable_income",
    "savings_allowance",
    "basic_rate_savings_income_pre_starter",
    "savings_starter_rate_income",
    "basic_rate_savings_income",
    "higher_rate_savings_income",
    "add_rate_savings_income",
    "earned_income_tax",
    "property_income_tax",
    "savings_income_tax",
    "dividend_income_tax",
    "income_tax_pre_charges",
    "capped_mcad",
    "property_finance_costs_relieved",
    "property_finance_cost_relief",
    "pension_tax_allowance",
    "meets_marriage_allowance_income_conditions",
    STATUTORY_MARRIAGE_ALLOWANCE,
    "marriage_allowance_tax_reduction_limit",
    MARRIAGE_ALLOWANCE,
    "personal_pension_contributions_tax",
    "income_tax",
)


# Of those, the allowances that a person's facts can decide (see
# ``entries_conflict``).
HELD_ALLOWANCES = (
    PERSONAL_ALLOWANCE,
    ALLOWANCES,
    "received_allowances_earned_income",
)


INCOME_AND_TAX_TOTALS = (
    "adjusted_net_income",
    "net_income",
    "net_income_before_trade_loss_relief",
    "non_savings_income_after_allowances",
    "earned_taxable_income",
    "earned_income_tax",
    "income_tax_pre_charges",
)
# Every result that is compared with the model's own where it was entered.
COMPARED = tuple(dict.fromkeys((*TAX_RESULTS, *INCOME_AND_TAX_TOTALS)))


def tax_results_entered(person, period):
    """The income totals and tax results that were entered rather than
    calculated."""
    simulation = person.simulation
    return [
        name
        for name in COMPARED
        if (value := simulation.get_array(name, period)) is not None
        and is_supplied_input(person, name, period, value)
    ]


def entries_conflict(person, period, entered):
    """Whether each person has an income total of their own, and whether an
    entry conflicts with a result, choice or allowance in the household.

    The comparison leaves the entries out, so it would then measure another
    household's tax, which can't show a shortfall. An entry less than that away
    can hold a small expense or pension that has no entry of its own."""
    names = [*dict.fromkeys((*CHOICES, *HELD_ALLOWANCES, *entered))]
    calculated = person_variable_with_inputs(
        person.simulation,
        period,
        {},
        lambda people, period: [people(name, period) for name in names],
        recalculate=COMPARED,
    )
    conflict = np.zeros(person.count, dtype=bool)
    own_total = np.zeros(person.count, dtype=bool)
    for name, value in zip(names, calculated):
        held = person(name, period)
        difference = np.abs(held.astype(np.float64) - value)
        # Allow a pound for rounding: allowances are stored in 32 bits.
        conflict |= difference > (0 if held.dtype == bool else 1)
        if name in INCOME_AND_TAX_TOTALS:
            own_total |= difference > HALF_PENNY
    return own_total, person.household.any(conflict)


def tax_reductions(person, period, excluded=()):
    """The Step 6 tax reductions other than those in ``excluded``."""
    parameters = person.simulation.tax_benefit_system.parameters
    names = [
        name
        for name in parameters(period).gov.hmrc.income_tax.step_6_tax_reductions
        if name not in excluded
    ]
    if not names:
        return np.zeros(person.count)
    reductions = add_step_6_reductions(person, period, names)
    if "community_investment_tax_relief" in excluded and "other_tax_credits" in names:
        reductions = reductions - clip(
            person("community_investment_tax_relief", period),
            0,
            max_(0, person("other_tax_credits", period)),
        )
    if MARRIAGE_ALLOWANCE in names:
        # An election held as made skips the recipient's income conditions
        # (ITA 2007 s. 55B(2)), which the contributions can change.
        reductions = reductions - statutory_marriage_allowance_value(
            person, MARRIAGE_ALLOWANCE, period
        ) * ~person("meets_marriage_allowance_income_conditions", period)
    return max_(0, reductions)


def tax_after_reductions(person, period):
    """Income tax after Step 6."""
    return max_(
        0,
        person("income_tax_pre_charges", period) - tax_reductions(person, period),
    )


def tax_measures(person, period):
    """Tax including the annual allowance charge, and the inputs to the
    benefit charges."""
    charge = person("personal_pension_contributions_tax", period)
    return (
        tax_after_reductions(person, period) + charge,
        person("is_liable_for_child_benefit_charge", period),
        person("child_benefit_charge_income", period),
        person("total_income", period),
    )


def may_elect(person, period):
    """Whether the person, with their allowance cut as it stands, may give part
    of it to a spouse (ITA 2007 s. 55C(1)(c) and (ca))."""
    return (person("meets_marriage_allowance_income_conditions", period),)


def income_charges(person, period, parameters):
    """A function giving the Step 7 charges on Child Benefit and on winter
    fuel payments at given incomes, for the benefits the person's family in
    fact receives: the relief changes their income, not their awards."""
    charges = parameters(period).gov.hmrc.income_tax.charges
    child = charges.CB_HITC
    child_benefit = round_down_to_pounds(person.benunit("child_benefit", period))
    winter = charges.winter_fuel_payment
    winter_payment = np.zeros(person.count)
    if winter.in_effect:
        exempt = (
            add_with_statutory_marriage_allowance(
                person,
                period,
                winter.relevant_benefits,
                "winter_fuel_payment.relevant_benefits",
            )
            > 0
        )
        winter_payment = add(person, period, WINTER_FUEL_PAYMENTS) * ~exempt

    def charged(liable, charge_income, total_income):
        percentage = child_benefit_charge_percentage(
            charge_income, child.phase_out_start, child.phase_out_end
        )
        return (
            round_down_to_pounds(percentage * child_benefit) * (liable > 0)
            + (total_income > winter.income_threshold) * winter_payment
        )

    return charged


def exact_rate_income(person, period, allowance_on_savings=False):
    """Rebuild the taxable slice in pounds from its parts before comparing pence."""
    amounts = ExactAmounts(
        person, period, person.simulation.tax_benefit_system.parameters
    )
    gross = amounts("net_income_before_trade_loss_relief", period)
    loss = amounts("trade_loss_relief_against_general_income", period)
    non_savings = (
        gross
        - amounts("taxable_savings_interest_income", period)
        - amounts("taxable_dividend_income", period)
    )
    # An entered total leaves out a transfer between the spouses.
    transferred = effective_income_tax_allowances(person, period) - person(
        "allowances", period
    )
    allowances = amounts("allowances", period) + transferred
    # Keep the allocation chosen for this tax bill. Relief and allowances
    # set against savings or dividends did not come off the wages.
    income = (
        non_savings
        - loss
        - allowances
        + amounts("received_allowances_savings_income", period)
        + amounts("received_allowances_dividend_income", period)
    )
    if period.start.year >= 2027:
        income -= where(
            person("pays_scottish_income_tax", period),
            0,
            amounts("taxable_property_income", period),
        )
    elif allowance_on_savings:
        # ITA 2007 s. 25(2) permits moving the allowances, but not net pay.
        income = max_(
            income,
            min_(
                non_savings - amounts("pension_contributions_relief", period),
                gross - loss - allowances,
            ),
        )
    return whole_pence(max_(0, income)) / 100


def rate_position(person, period):
    """Income that the named rates can reach, the Personal Allowance, and
    income tax including the annual allowance charge."""
    # The property rates of 2027-28 are not the rates s. 192(4) names. In
    # Scotland they are still Scottish rates (Scotland Act 1998 s. 80C(2B)).
    income = person("non_savings_taxable_income", period)
    if period.start.year >= 2027:
        income = where(
            person("pays_scottish_income_tax", period),
            income,
            person("earned_taxable_income", period),
        )
    return (
        income,
        person(PERSONAL_ALLOWANCE, period),
        tax_after_reductions(person, period)
        + person("personal_pension_contributions_tax", period),
    )


def income_for_personal_pension_extension(person, period, income):
    # ITA 2007 s. 25(2) maximises tax saved; s. 25(3A) ends the choice in 2027-28.
    if period.start.year < 2027:
        total = person("net_income", period)
        non_savings = (
            total
            - person("taxable_savings_interest_income", period)
            - person("taxable_dividend_income", period)
            - person("pension_contributions_relief", period)
            # A trading loss can go against savings and dividends too.
            + person("trade_loss_relief_against_general_income", period)
        )
        allowances = effective_income_tax_allowances(person, period)
        income = max_(income, min_(non_savings, total - allowances))
    return income


def relief_at_source_rules(person, period, parameters):
    """The basic rate of the person's nation, the taxable income up to which
    a lower rate applies (the Scottish starter band), and the income above
    which relief at source raises their rate limits (s. 192(4) to (4B))."""
    rates = parameters(period).gov.hmrc.income_tax.rates
    basic = where(
        uses_welsh_income_tax(person, period),
        welsh_income_tax_scale(rates).rates[0],
        rates.uk.rates[0],
    )
    scotland = rates.scotland.rates
    starter = len(scotland.rates) > 1 and scotland.rates[1] > scotland.rates[0]
    scottish_basic = 1 if starter else 0
    scottish = person("pays_scottish_income_tax", period)
    return (
        where(scottish, scotland.rates[scottish_basic], basic),
        where(scottish & starter, scotland.thresholds[1] if starter else 0, 0),
        where(
            scottish, scotland.thresholds[scottish_basic + 1], rates.uk.thresholds[1]
        ),
    )


def payment_to(
    person,
    period,
    parameters,
    contributor,
    contributions,
    rate,
    basic_rate_limit,
    own_total,
):
    """The payment to each ``contributor``, at most one in a household."""
    relief = person("pension_contributions_relief", period)
    # The person's contributions relieved at source. The model gives their
    # relief as a deduction from income. In law it is not one: it lowers
    # adjusted net income (ITA 2007 s. 58) and raises the rate limits of
    # someone taxed above the basic rate (s. 192(4) to (4B)), as Gift Aid does.
    at_source = where(contributor, max_(0, relief - contributions), 0)
    income_before_relief = person("net_income", period)
    gift = person("gift_aid_grossed_up", period)
    limit = basic_rate_limit + exact_from_parts(person, "gift_aid_grossed_up", period)
    nil = np.zeros(person.count)
    held = {name: person(name, period) for name in CHOICES}
    # What the contributor would have chosen without the relief.
    held_without_relief = dict(held)
    with household_subset(
        person.simulation, "low_earners_pension_payment", contributor
    ) as homes:

        def where_no_relief(net_pay):
            return held_without_relief if net_pay is nil else held

        def outcomes(net_pay, output, raised=0, assumed_ras=0, **changes):
            """``output`` with ``net_pay`` as the contributor's only deduction
            for pension contributions, and rate limits raised by ``raised``."""
            inputs = {
                **where_no_relief(net_pay),
                "pension_contributions_relief": where(contributor, net_pay, relief),
                "employee_pension_contributions": where(
                    contributor & (net_pay == 0),
                    0,
                    person("employee_pension_contributions", period),
                ),
                # Rate limits already include the contributor's relief at
                # source. Do not restore it again in the s. 227 charge.
                "personal_pension_contributions": where(
                    contributor, 0, person("personal_pension_contributions", period)
                ),
                # The actual excess already reflects tapering, carry-forward
                # and flexible access. Only its tax rate can change here.
                "pension_annual_allowance_chargeable_amount": person(
                    "pension_annual_allowance_chargeable_amount", period
                ),
                # Step 1 total income for winter fuel is net of s. 193(2)
                # relief, even if that relief was supplied directly.
                "net_pay_pension_relief": where(
                    contributor & (net_pay == 0),
                    0,
                    person("net_pay_pension_relief", period),
                ),
                "gift_aid_grossed_up": gift + raised,
                **changes,
            }
            # Keep pre-relief income fixed even when adjusted income was
            # supplied. A partner's own supplied income stays as given.
            inputs["net_income"] = income_before_relief
            inputs["adjusted_net_income"] = where(
                contributor,
                income_before_relief - gift - net_pay - at_source - assumed_ras,
                person("adjusted_net_income", period),
            )
            values = person_variable_with_inputs(
                homes.simulation,
                period,
                {name: homes.take(value) for name, value in inputs.items()},
                output,
                recalculate=TAX_RESULTS,
            )
            return [homes.expand(value) for value in values]

        def position(people, year, allowance_on_savings=False):
            income, allowance, tax = rate_position(people, year)
            if allowance_on_savings:
                income = income_for_personal_pension_extension(people, year, income)
            # Only redo sums close to the boundary. An entered total stands,
            # with half a penny for its 32-bit storage: its parts can miss
            # something it holds.
            local_limit = homes.take(limit)
            above = income > local_limit + HALF_PENNY
            near = (np.abs(income - local_limit) <= 1) & ~homes.take(own_total)
            if near.any():
                exact = exact_rate_income(people, year, allowance_on_savings)
                # A penny of Gift Aid raises the limit by 1.25p, so compare
                # in hundredths of a penny.
                pence_apart = whole_pence((exact - local_limit) * 100) / 100
                above = where(near, pence_apart > 0, above)
            return above, allowance, tax

        def raised_by_relief_at_source(net_pay, allowance_on_savings=False):
            if not at_source.any():
                return np.zeros(person.count)
            # Of the two taxes, only the one with net pay takes the larger income.
            # A limit raised in the tax without it could bring that tax below what
            # s. 25(2) allows, and the payment would be for relief that the person
            # already has.
            extends, _, _ = outcomes(
                net_pay,
                lambda people, year: position(people, year, allowance_on_savings),
            )
            return at_source * extends

        raised = raised_by_relief_at_source(nil)
        elects = contributor & (held["marriage_allowance_relinquished"] > 0)
        if elects.any():
            # The relief can keep someone out of the higher rate. Without it
            # they could not elect, and would keep their whole allowance.
            # Setting allowance against savings or dividends can bring the higher
            # limits (s. 25(2)), and with them the election.
            (allowed,) = outcomes(nil, may_elect, raised_by_relief_at_source(nil, True))
            barred = elects & ~(allowed > 0)
            held_without_relief["makes_marriage_allowance_election"] = where(
                barred, False, held["makes_marriage_allowance_election"]
            )
            held_without_relief["marriage_allowance_relinquished"] = where(
                barred, 0, held["marriage_allowance_relinquished"]
            )
            if barred.any():
                raised = raised_by_relief_at_source(nil)
        before = outcomes(nil, tax_measures, raised)
        raised_after = raised_by_relief_at_source(contributions, True)
        after = outcomes(contributions, tax_measures, raised_after)
        charged = income_charges(person, period, parameters)
        charges_saved = charged(*before[1:]) - charged(*after[1:])
        tax_saved = before[0] - after[0]
        # s. 193A(2)(b): the tax saved had the contributor neither reduction.
        # The other reductions are then set against the tax those two used.
        credits = person("other_tax_credits", period)
        investment = clip(
            person("community_investment_tax_relief", period), 0, max_(0, credits)
        )
        # Under a claim, the contributions can decide which spouse has the
        # allowance: a contributor without it could have it in ``before``.
        couple = (
            person("married_couples_allowance_deduction", period) > 0
        ) | entered_for(person.benunit, "claims_married_couples_allowance", period)
        if (contributor & (couple | (investment > 0))).any():
            neither = dict(
                married_couples_allowance_deduction=nil,
                other_tax_credits=credits - investment,
            )
            (before_b, *_) = outcomes(nil, tax_measures, raised, **neither)
            (after_b, *_) = outcomes(
                contributions, tax_measures, raised_after, **neither
            )
            tax_saved = max_(tax_saved, before_b - after_b)
        tax_saved = tax_saved + charges_saved
        relief_at_source = rate * contributions
        # Step 3 names s. 192(4) alone, not the provisions for Scottish and
        # Welsh taxpayers. Hold the Personal Allowance: only the limits move.
        named = ~person("pays_scottish_income_tax", period) & ~uses_welsh_income_tax(
            person, period
        )
        if (contributor & named).any():
            # FA 2004 s. 193A(3) assumes relief at source throughout Step 3.
            # Deduct the gross contribution from adjusted net income in both
            # cases (ITA 2007 s. 58), leaving taxable pay intact.
            above, allowance, tax = outcomes(
                nil, position, raised, assumed_ras=contributions
            )
            extends = contributor & named & above
            if extends.any():
                _, _, tax_extended = outcomes(
                    nil,
                    rate_position,
                    raised + contributions * extends,
                    assumed_ras=contributions,
                    personal_allowance=allowance,
                )
                relief_at_source = relief_at_source + where(
                    extends, max_(0, tax - tax_extended), 0
                )
    return max_(0, relief_at_source - max_(0, tax_saved))


class low_earners_pension_payment(Variable):
    value_type = float
    entity = Person
    label = "Low earner's pension payment"
    documentation = (
        "The payment HMRC makes, from 2024-25, to people whose employee "
        "pension contributions got less relief under a net pay arrangement "
        "than relief at source would have given (FA 2004 s. 193A). It is the "
        "basic rate on the relieved contributions, less the income tax they "
        "saved. The tax saved is the higher of the actual figure and the "
        "figure without the married couple's allowance and community "
        "investment tax relief (s. 193A(2)). Both include the annual "
        "allowance, Child Benefit and winter fuel payment charges. For "
        "someone taxed at the higher or additional rate, relief at source "
        "also includes the tax saved by raising their rate limits (Step 3; "
        "s. 192(4) names neither the savings higher rate nor the dividend "
        "upper rate, and Step 3 does not "
        "name the rules for Scottish and Welsh taxpayers). Marriage "
        "Allowance elections stay as made, unless the person could not have "
        "elected without the relief (ITA 2007 s. 55C(1)(c)). The payment is "
        "not taxable and does not count for benefits. HMRC pays it after the tax year; the model counts it "
        "in the year of the contributions, and assumes that everyone claims "
        "it. Identify the community investment part of other_tax_credits "
        "in community_investment_tax_relief."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Finance Act 2004 s. 193A",
            href="https://www.legislation.gov.uk/ukpga/2004/12/section/193A",
        ),
        dict(
            title="The Registered Pension Schemes (Net Pay Arrangements) Regulations 2026",
            href="https://www.legislation.gov.uk/uksi/2026/671/made",
        ),
        dict(
            title="Low earner's pension payment: what you need to know",
            href="https://www.gov.uk/government/publications/low-earners-pension-payment/low-earners-pension-payment-what-you-need-to-know",
        ),
    ]

    def formula(person, period, parameters):
        nil = np.zeros(person.count)
        p = parameters(period).gov.hmrc.pensions.low_earners_pension_payment
        if not p.in_effect:
            return nil
        contributions = employee_pension_relief(person, period, parameters)
        if not (contributions > 0).any():
            return nil
        rate, lower_rate_limit, basic_rate_limit = relief_at_source_rules(
            person, period, parameters
        )
        # Someone left with income taxed at the basic rate or above after the
        # contributions, and with no tax reduction to waste, saved at least
        # what relief at source would have given on every pound. Nobody else
        # needs a second calculation of tax.
        may_be_paid = (rate * contributions > 0) & (
            (person("earned_taxable_income", period) <= lower_rate_limit + HALF_PENNY)
            | (tax_reductions(person, period, EXCLUDED_REDUCTIONS) > 0)
            # Net pay can also end the higher rate limits that a person's own
            # relief at source gives them.
            | (person("pension_contributions_relief", period) > contributions)
            # Without the relief, someone who gave up allowance could have kept it.
            | (person("marriage_allowance_relinquished", period) > 0)
        )
        # A supplied total fills omitted rows with zero (#3350). Do not
        # infer a shortfall from that zero while any income remains.
        supplied_zero = np.zeros(person.count, dtype=bool)
        for name in INCOME_AND_TAX_TOTALS:
            value = person(name, period)
            if is_supplied_input(person, name, period, value):
                supplied_zero |= value == 0
        if supplied_zero.any():
            income = add(
                person,
                period,
                parameters(period).gov.hmrc.income_tax.adjusted_net_income_components,
            )
            may_be_paid = may_be_paid & (~supplied_zero | (income <= contributions))
        own_total = np.zeros(person.count, dtype=bool)
        entered = tax_results_entered(person, period) if may_be_paid.any() else []
        if entered:
            with household_subset(
                person.simulation, "low_earners_entered_results", may_be_paid
            ) as homes:
                differs, conflict = entries_conflict(
                    homes.simulation.populations["person"], period, entered
                )
                may_be_paid = may_be_paid & ~homes.expand(conflict)
                own_total = homes.expand(differs)
        if not may_be_paid.any():
            return nil
        payment = nil
        # One contributor in a household at a time: a partner's contributions
        # also change who owes the Child Benefit charge, for example.
        order = person.get_rank(person.household, nil, condition=may_be_paid)
        order = where(may_be_paid, order, -1)
        for position in range(int(order.max()) + 1):
            contributor = order == position
            payment = payment + where(
                contributor,
                payment_to(
                    person,
                    period,
                    parameters,
                    contributor,
                    contributions,
                    rate,
                    basic_rate_limit,
                    own_total,
                ),
                0,
            )
        # Whole pence, so float32 rounding in the two taxes is not paid out.
        return np.round(payment, 2)
