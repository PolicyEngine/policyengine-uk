from hashlib import blake2b

from policyengine_uk.model_api import *
from policyengine_uk.utils.child_benefit import (
    child_benefit_charge_percentage,
    round_down_to_pounds,
)
from policyengine_uk.utils.entries_for_one_year import entered_for
from policyengine_uk.utils.exact_parts import exact_from_parts
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.single_precision import exact_amount_if_unique, source_total
from policyengine_uk.variables.gov.hmrc.income_tax.net_income import (
    net_income_for_rate_test,
)
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    uses_outside_definition,
)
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


def entries_conflict(person, period, entered, *, keep=()):
    """Whether an entered result is another than the model's own for someone
    in the household, or changes a choice or an allowance there.

    Rebuild the tax bill from the facts, including any allowances the
    comparison will keep fixed."""
    names = [*dict.fromkeys((*CHOICES, *HELD_ALLOWANCES, *entered))]
    calculated = person_variable_with_inputs(
        person.simulation,
        period,
        {},
        lambda people, period: [people(name, period) for name in names],
        recalculate=tuple(name for name in COMPARED if name not in keep),
    )
    conflict = np.zeros(person.count, dtype=bool)
    for name, value in zip(names, calculated):
        held = person(name, period)
        difference = np.abs(held.astype(np.float64) - value)
        # Allow a pound for rounding: allowances are stored in 32 bits.
        conflict |= difference > (0 if held.dtype == bool else 1)
    return person.household.any(conflict)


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
    # At the rate boundary, reconstruct the taxable slice using the
    # allocation chosen in this counterfactual (ITA 2007 s. 25).
    total = exact_amount_if_unique(person("net_income", period))
    left = total - exact_from_parts(person, "allowances", period)
    left -= exact_amount_if_unique(person("taxable_savings_interest_income", period))
    left -= exact_amount_if_unique(person("taxable_dividend_income", period))
    # A moved allocation can itself contain float32 noise at the limit.
    # Keep the original half-penny guard for that calculated share only.
    moved = (person("received_allowances_savings_income", period) > 0) | (
        person("received_allowances_dividend_income", period) > 0
    )
    if period.start.year >= 2027:
        left = left - where(
            person("pays_scottish_income_tax", period),
            0,
            exact_amount_if_unique(
                person("taxable_property_income_after_allowances", period)
            ),
        )
    income = where(
        moved,
        income.astype(float) - HALF_PENNY,
        source_total(income, max_(0, left), total),
    )
    return (
        income,
        person(PERSONAL_ALLOWANCE, period),
        tax_after_reductions(person, period)
        + person("personal_pension_contributions_tax", period),
    )


def income_for_personal_pension_extension(person, period):
    income, _, _ = rate_position(person, period)
    # ITA 2007 s. 25(2) maximises tax saved; s. 25(3A) ends the choice in 2027-28.
    if period.start.year < 2027:
        total = exact_amount_if_unique(person("net_income", period))
        non_savings = (
            total
            - exact_amount_if_unique(person("taxable_savings_interest_income", period))
            - exact_amount_if_unique(person("taxable_dividend_income", period))
            - exact_amount_if_unique(person("pension_contributions_relief", period))
            # A trading loss can go against savings and dividends too.
            + exact_amount_if_unique(
                person("trade_loss_relief_against_general_income", period)
            )
        )
        allowances = exact_amount_if_unique(
            effective_income_tax_allowances(person, period)
        )
        income = max_(income, min_(non_savings, total - allowances))
    return (income,)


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
    # In 2017-18 the three bands were basic, higher and additional.
    # Only the later scales have a starter band before the basic rate.
    starter = len(scotland.rates) > 3
    scottish_basic = 1 if starter else 0
    scottish = person("pays_scottish_income_tax", period)
    return (
        where(scottish, scotland.rates[scottish_basic], basic),
        where(scottish & starter, scotland.thresholds[1] if starter else 0, 0),
        where(
            scottish, scotland.thresholds[scottish_basic + 1], rates.uk.thresholds[1]
        ),
    )


# The outcomes ``payment_to`` reads from a calculation of tax, by name.
OUTCOMES = {
    "rate_position": rate_position,
    "income_for_personal_pension_extension": income_for_personal_pension_extension,
    "tax_measures": tax_measures,
    "may_elect": may_elect,
}


def inputs_key(inputs):
    """What tells one case's inputs from another's: each input's values and
    mask.

    Amounts are compared in float64, which holds a float32 amount exactly. A
    nil rise in the rate limits can come as the number 0, which leaves the
    float32 Gift Aid a float32 input, or as an array, which makes it float64.
    A simulation stores both the same way, and marks only float64 entries
    that float32 would change (``utils.entered_fractions``)."""
    key = []
    for name in sorted(inputs):
        values = np.asanyarray(inputs[name])
        data = np.ma.getdata(values)
        if data.dtype.kind == "f":
            data = data.astype(np.float64)
        bits = blake2b(data.tobytes())
        bits.update(np.ma.getmaskarray(values).tobytes())
        key.append((name, data.dtype.str, data.shape, bits.digest()))
    return tuple(key)


def payment_to(
    person, period, parameters, contributor, contributions, rate, basic_rate_limit
):
    """The payment to each ``contributor``, at most one in a household.

    Tax is calculated again in several cases. Each calculation holds the
    contributors' households twice over and weighs two cases, one on each copy
    (``outcomes``), so the cases are taken in rounds: each round holds cases
    that need nothing from each other, and gives what the next round needs.

    Where a formula comes from outside the model's own code, or no subset of
    the households can be made, each calculation holds the households once and
    weighs one case."""
    relief = person("pension_contributions_relief", period)
    # The person's contributions relieved at source. The model gives their
    # relief as a deduction from income. In law it is not one: it lowers
    # adjusted net income (ITA 2007 s. 58) and raises the rate limits of
    # someone taxed above the basic rate (s. 192(4) to (4B)), as Gift Aid does.
    at_source = where(contributor, max_(0, relief - contributions), 0)
    income_before_relief = person("net_income", period)
    gift = person("gift_aid_grossed_up", period)
    # The counterfactuals hold net income fixed as a float32 input. Restore
    # its source pennies here, before comparing with the fractional gift.
    income_adjustment = net_income_for_rate_test(
        person, period, parameters
    ) - exact_amount_if_unique(income_before_relief)
    limit = basic_rate_limit + exact_from_parts(person, "gift_aid_grossed_up", period)

    def above_limit(income):
        # Allow only for float64 arithmetic at equality (FA 2004 s. 192(4)).
        return income + income_adjustment > limit + 0.000_001

    nil = np.zeros(person.count)
    held = {name: person(name, period) for name in CHOICES}
    # What the contributor would have chosen without the relief.
    held_without_relief = dict(held)
    # A formula from outside the model's own code can read beyond a household
    # or ignore the copies' inputs. Then each case is calculated alone, on
    # households held once.
    copies = 1 if uses_outside_definition(person) else 2
    with household_subset(
        person.simulation, "low_earners_pension_payment", contributor, copies=copies
    ) as homes:
        # What each case calculated so far gave, by its inputs (``inputs_key``).
        calculated = {}

        def where_no_relief(net_pay):
            return held_without_relief if net_pay is nil else held

        def case(wanted, net_pay, raised=0, assumed_ras=0, **changes):
            """The outcomes ``wanted`` (names in OUTCOMES) with ``net_pay`` as
            the contributor's only deduction for pension contributions, and
            rate limits raised by ``raised``, with the inputs that give them."""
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
            return wanted, inputs

        def outcomes_together(cases, wanted):
            """The outcomes ``wanted`` of one or two cases, given by their
            inputs, from one calculation: each case on a copy of its own, and a
            single case on every copy."""
            on_copies = [
                cases[min(copy, len(cases) - 1)] for copy in range(homes.copies)
            ]
            values = person_variable_with_inputs(
                homes.simulation,
                period,
                {
                    name: homes.take_each([inputs[name] for inputs in on_copies])
                    for name in cases[0]
                },
                lambda people, period: {
                    name: OUTCOMES[name](people, period) for name in wanted
                },
                recalculate=TAX_RESULTS,
            )
            return [
                {
                    name: tuple(
                        homes.expand(homes.one_copy(value, copy)) for value in outcome
                    )
                    for name, outcome in values.items()
                }
                for copy in range(len(cases))
            ]

        def outcomes(*cases):
            """Each case's outcomes, in order.

            A case with the same inputs as one calculated before gives what
            that one gave. The others are calculated in order, as many at a
            time as ``homes`` holds copies. Only cases that replace the same
            inputs share a calculation: an input that one of them replaces,
            the other would work out."""
            keys = [inputs_key(inputs) for _, inputs in cases]
            waiting = {}
            for key, (wanted, inputs) in zip(keys, cases):
                if set(wanted) <= calculated.get(key, {}).keys():
                    continue
                names, _ = waiting.setdefault(key, (set(), inputs))
                names.update(wanted)
            alike = {}
            for key, (names, inputs) in waiting.items():
                alike.setdefault(frozenset(inputs), []).append((key, names, inputs))
            for group in alike.values():
                for start in range(0, len(group), homes.copies):
                    together = group[start : start + homes.copies]
                    names = set().union(*(names for _, names, _ in together))
                    results = outcomes_together(
                        [inputs for _, _, inputs in together],
                        [name for name in OUTCOMES if name in names],
                    )
                    for (key, _, _), result in zip(together, results):
                        calculated.setdefault(key, {}).update(result)
            return [calculated[key] for key in keys]

        def raised_by_relief_at_source(income):
            if not at_source.any():
                return np.zeros(person.count)
            return at_source * above_limit(income)

        elects = contributor & (held["marriage_allowance_relinquished"] > 0)
        # Tax without and with the net pay, rate limits not raised. Of the two
        # taxes, only the one with net pay takes the larger income of s. 25(2)
        # for the limits. A limit raised in the tax without it could bring that
        # tax below what s. 25(2) allows, and the payment would be for relief
        # that the person already has. An election takes the larger income
        # too (below).
        election_outcomes = (
            ("income_for_personal_pension_extension", "may_elect")
            if elects.any()
            else ()
        )
        without_net_pay, with_net_pay = outcomes(
            case(("rate_position", "tax_measures", *election_outcomes), nil),
            case(
                ("income_for_personal_pension_extension", "tax_measures"),
                contributions,
            ),
        )
        income, _, _ = without_net_pay["rate_position"]
        raised = raised_by_relief_at_source(income)
        (income,) = with_net_pay["income_for_personal_pension_extension"]
        raised_after = raised_by_relief_at_source(income)
        if elects.any():
            # The relief can keep someone out of the higher rate. Without it
            # they could not elect, and would keep their whole allowance.
            # Setting allowance against savings or dividends can bring the higher
            # limits (s. 25(2)), and with them the election. The tax with net
            # pay needs nothing from this, so it is calculated with it.
            (income,) = without_net_pay["income_for_personal_pension_extension"]
            election, _ = outcomes(
                case(
                    ("may_elect", "tax_measures"),
                    nil,
                    raised_by_relief_at_source(income),
                ),
                case(("tax_measures",), contributions, raised_after),
            )
            (allowed,) = election["may_elect"]
            barred = elects & ~(allowed > 0)
            held_without_relief["makes_marriage_allowance_election"] = where(
                barred, False, held["makes_marriage_allowance_election"]
            )
            held_without_relief["marriage_allowance_relinquished"] = where(
                barred, 0, held["marriage_allowance_relinquished"]
            )
            if barred.any() and at_source.any():
                (without_election,) = outcomes(
                    case(("rate_position", "tax_measures"), nil)
                )
                income, _, _ = without_election["rate_position"]
                raised = raised_by_relief_at_source(income)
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
        leaves_out_both = (contributor & (couple | (investment > 0))).any()
        # Step 3 names s. 192(4) alone, not the provisions for Scottish and
        # Welsh taxpayers. Hold the Personal Allowance: only the limits move.
        named = ~person("pays_scottish_income_tax", period) & ~uses_welsh_income_tax(
            person, period
        )
        step_3 = (contributor & named).any()
        cases = [
            case(("tax_measures",), nil, raised),
            case(("tax_measures",), contributions, raised_after),
        ]
        if leaves_out_both:
            neither = dict(
                married_couples_allowance_deduction=nil,
                other_tax_credits=credits - investment,
            )
            cases += [
                case(("tax_measures",), nil, raised, **neither),
                case(("tax_measures",), contributions, raised_after, **neither),
            ]
        if step_3:
            # FA 2004 s. 193A(3) assumes relief at source throughout Step 3.
            # Deduct the gross contribution from adjusted net income in both
            # cases (ITA 2007 s. 58), leaving taxable pay intact.
            cases.append(
                case(("rate_position",), nil, raised, assumed_ras=contributions)
            )
        results = outcomes(*cases)
        before = results[0]["tax_measures"]
        after = results[1]["tax_measures"]
        charged = income_charges(person, period, parameters)
        charges_saved = charged(*before[1:]) - charged(*after[1:])
        tax_saved = before[0] - after[0]
        if leaves_out_both:
            (before_b, *_) = results[2]["tax_measures"]
            (after_b, *_) = results[3]["tax_measures"]
            tax_saved = max_(tax_saved, before_b - after_b)
        tax_saved = tax_saved + charges_saved
        relief_at_source = rate * contributions
        if step_3:
            income, allowance, tax = results[-1]["rate_position"]
            extends = contributor & named & above_limit(income)
            if extends.any():
                (extended,) = outcomes(
                    case(
                        ("rate_position",),
                        nil,
                        raised + contributions * extends,
                        assumed_ras=contributions,
                        personal_allowance=allowance,
                    )
                )
                _, _, tax_extended = extended["rate_position"]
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
        "elected without the relief (ITA 2007 s. 55C(1)(c)). When calculating "
        "marginal rates, a pay rise for one partner can change the election "
        "and therefore the other partner's payment. The payment is "
        "not taxable and does not count for benefits. HMRC pays it after the tax year; the model counts it "
        "in the year of the contributions, and assumes that everyone claims "
        "it. The 2026 wording of s. 193A (SI 2026/671) names no first tax "
        "year, and the model applies it from 2024-25. "
        "Identify the community investment part of other_tax_credits "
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
        entered = tax_results_entered(person, period) if may_be_paid.any() else []
        if entered:
            with household_subset(
                person.simulation, "low_earners_entered_results", may_be_paid
            ) as homes:
                conflict = entries_conflict(
                    homes.simulation.populations["person"], period, entered
                )
                may_be_paid = may_be_paid & ~homes.expand(conflict)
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
                ),
                0,
            )
        # Whole pence, so float32 rounding in the two taxes is not paid out.
        return np.round(payment, 2)
