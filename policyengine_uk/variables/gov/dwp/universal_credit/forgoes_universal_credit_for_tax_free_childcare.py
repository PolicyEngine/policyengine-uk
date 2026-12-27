from policyengine_uk.model_api import *
from policyengine_uk.programs import budget_programs, budget_variables_in_effect
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.scottish_child_payment import annual_scottish_child_payment
from policyengine_uk.utils.uc_assessment_periods import assessment_period_values
from policyengine_uk.utils.uc_award_periods import (
    HALVES,
    QUARTERS_IN_YEAR,
    count_quarters_without,
    in_half,
    weeks_with_award,
)
from policyengine_uk.variables.gov.dwp.universal_credit.childcare_element.uc_maximum_childcare_element_amount import (
    uc_childcare_limit_by_assessment_period,
)
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_income_reduction import (
    assessment_periods,
)
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    UNIVERSAL_CREDIT_AWARDS,
    declares_for_part_of_year,
    is_entered_as_disabled,
)
from policyengine_uk.variables.gov.hmrc.tax_free_childcare.conditions.tax_free_childcare_child_share_of_year import (
    share_of_year_scheme_is_open,
)

# Legacy awards a Universal Credit claim ends (SI 2014/1230 regs 8 and 46).
# A family receiving one, until DWP closes it, keeps today's claim: not
# claiming would keep that award as well as Tax-Free Childcare, which this
# comparison does not weigh. Income-related ESA counts only while some of
# the year is payable (esa_income_payable_share): its abolition ends the
# award whether or not the family claims (SI 2025/1148 art. 3A).
LEGACY_AWARDS = (
    "child_tax_credit_reported",
    "working_tax_credit_reported",
    "housing_benefit_reported",
    "income_support_reported",
    "jsa_income_reported",
)
# What a family can forgo: nothing, one of HALVES in a year whose award is worked
# out by assessment period (2021-22), or the whole year.
NOTHING, WHOLE_YEAR = 0, 3
# Benefits that household_benefits counts but the comparison leaves out: the
# top-up, which is added for the family that is deciding, and public services,
# which no claim changes and which are shared out over the whole population.
NOT_COMPARED = {"tax_free_childcare"} | {
    term.variable for term in budget_programs() if term.kind == "public_service"
}


def benefits_less_income_tax(homes, name, period, parameters, forgone):
    """Each home's benefits other than Tax-Free Childcare, less its income tax
    (for the winter fuel payment charge), when each family takes no Universal
    Credit in the part of the year that ``forgone`` gives and claims it in the
    rest. Then its Warm Home Discount on the same choice, which is outside
    household net income.

    It is worked out in a branch of ``homes`` (utils.household_subset) with
    that choice as its input, so nothing in it waits on the choice being made.
    Debts are owed on either choice, so no deductions come out of the award.
    """
    simulation = homes.simulation
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        benunit = branch.populations["benunit"]
        choice = benunit.max(homes.take(forgone)).astype(int)
        branch.set_input(
            "forgoes_universal_credit_for_tax_free_childcare",
            period,
            choice == WHOLE_YEAR,
        )
        branch.set_input(
            "uc_half_year_forgone", period, where(choice == WHOLE_YEAR, 0, choice)
        )
        branch.set_input(
            "uc_award_carries_deductions", period, np.zeros(benunit.count, dtype=bool)
        )
        household = branch.populations["household"]
        benefits = [
            benefit
            for benefit in budget_variables_in_effect("benefit", parameters(period))
            if benefit not in NOT_COMPARED
        ]
        # In double precision, so that a sum of many amounts keeps its pennies.
        total = -np.asarray(add(household, period, ["income_tax"]), dtype=np.float64)
        for benefit in benefits:
            total = total + add(household, period, [benefit])
        discount = household("warm_home_discount", period)
        return [homes.expand(household.project(x)) for x in (total, discount)]
    finally:
        del simulation.branches[name]


def scottish_child_payment_from_claim(benunit, period, parameters):
    """The Scottish Child Payment that a Universal Credit award qualifies the
    family's children for. It is built from the payment's own conditions,
    since scottish_child_payment reads universal_credit."""
    p = parameters(period).gov.social_security_scotland.scottish_child_payment
    person = benunit.members
    in_scotland = person.household("country", period).decode_to_str() == "SCOTLAND"
    payment = (
        annual_scottish_child_payment(p, person("age", period))
        * in_scotland
        * person("is_scp_eligible_child", period)
        * person("would_claim_scp", period)
    )
    return benunit.sum(payment) * p.qualifying_benefits.universal_credit


def top_up_without_disability_benefits(person, period, parameters):
    """The top-up on a whole year of declarations if no disability benefit made
    a child disabled: tax_free_childcare_without_universal_credit with the
    ordinary limit and the ordinary share of the year."""
    limit = parameters(period).gov.hmrc.tax_free_childcare.contribution
    entered = is_entered_as_disabled(person, period)
    top_up = person("tax_free_childcare_without_universal_credit", period)
    share = person("tax_free_childcare_child_share_of_year", period)
    ordinary_share = share_of_year_scheme_is_open(person, period, parameters, entered)
    # A child with no open day has the whole year if a caller says it qualifies.
    ordinary_share = where(share > 0, ordinary_share, 1)
    whole_year = top_up / where(share > 0, share, 1)
    ordinary_limit = where(entered, limit.disabled_child, limit.standard_child)
    return min_(whole_year, ordinary_limit) * ordinary_share


def disabled_child_amounts_from_benefits(benunit, period):
    """The lower disabled child amounts in the family's maximum award that rest
    only on Disability Living Allowance or Personal Independence Payment, and
    not on is_disabled_for_benefits or a Scottish payment."""
    person = benunit.members
    counts_anyway = (
        person("is_disabled_for_benefits", period)
        | (person("child_disability_payment", period) > 0)
        | (person("adult_disability_payment", period) > 0)
    )
    amount = person("uc_individual_disabled_child_element", period)
    return benunit.sum(amount * ~counts_anyway)


def award_lost_to_national_insurance_cuts(benunit, period, parameters):
    """How much less Universal Credit the family has by law than the model works
    out, because employees' National Insurance was cut during 2022-23 and
    2023-24 and the model charges April's rates for the whole year. The award
    falls by the taper on what each claimant's pay gains. Returns the year's
    amount, and what a year at the month with the largest cut would lose."""
    gov = parameters(period).gov
    means_test = gov.dwp.universal_credit.means_test
    cut = means_test.national_insurance_cut_in_year
    person = benunit.members
    schedule = gov.hmrc.national_insurance.class_1.employee_scale
    lower, upper = [schedule.thresholds[i] * WEEKS_IN_YEAR for i in (1, 2)]
    pay = min_(person("employment_income", period), upper) - lower
    above = max_(person("employment_income", period) - upper, 0)
    # Nobody over State Pension age pays it, and a cut can't take off more than
    # April's rates charge: pay just over the threshold has little to gain.
    charged = person("ni_class_1_employee", period)
    claims = person("is_uc_claimant", period) & (pay > 0)

    def lost(amount, rate, rate_above=0):
        gained = min_(amount + rate * pay + rate_above * above, charged)
        return benunit.sum(gained * claims) * means_test.reduction_rate

    return (
        lost(cut.amount, cut.rate),
        lost(
            cut.amount_in_largest_month * MONTHS_IN_YEAR,
            cut.rate_in_largest_month,
            cut.rate_above_limit_in_largest_month,
        ),
    )


# Weekly payments that can fall in the period from 6 April to 5 May.
WEEKS_IN_FIRST_PERIOD = 5


def award_lost_before_uprating(benunit, period, parameters):
    """How much less Universal Credit the family has by law than the model works
    out, because the year's first assessment period still has last year's rates.
    New rates apply to a period that begins on or after the first Monday from 6
    April (SI 2023/316 art. 1(3)(p), for example). The model takes periods to run
    from the 6th, and uses the new rates for all twelve."""
    monday_first = np.is_busday(f"{period.start.year}-04-06", weekmask="Mon")
    if monday_first or period.start.year < 2017:
        return np.zeros(benunit.count)
    now = parameters(period).gov.dwp.universal_credit
    before = parameters(period.last_year).gov.dwp.universal_credit

    # As they stood in March: the work allowance rose in November 2021, and the
    # childcare limit in June 2023.
    def allowance_before(kind):
        path = f"means_test.work_allowance.{kind}"
        amount = before.means_test.work_allowance[kind]
        return assessment_period_values(benunit, period.last_year, amount, path)[-1]

    def childcare_limit_before(number):
        path = f"elements.childcare.cap.{number}"
        amount = before.elements.childcare.cap[number]
        return assessment_period_values(benunit, period.last_year, amount, path)[-1]

    claimant_type = benunit("uc_standard_allowance_claimant_type", period)
    lost = (
        now.standard_allowance.amount[claimant_type]
        - (before.standard_allowance.amount[claimant_type])
    )
    for names, rate, old_rate in (
        (
            ["uc_individual_child_element"],
            now.elements.child.amount,
            before.elements.child.amount,
        ),
        (
            ["uc_individual_disabled_child_element"],
            now.elements.child.disabled.amount,
            before.elements.child.disabled.amount,
        ),
        (
            ["uc_individual_severely_disabled_child_element"],
            now.elements.child.severely_disabled.amount,
            before.elements.child.severely_disabled.amount,
        ),
    ):
        elements = add(benunit, period, names) / MONTHS_IN_YEAR
        lost = lost + elements * (1 - old_rate / rate)
    housing = benunit("uc_housing_costs_element", period) > 0
    p = now.means_test.work_allowance
    allowance = where(housing, p.with_housing, p.without_housing)
    old_allowance = where(
        housing, allowance_before("with_housing"), allowance_before("without_housing")
    )
    # The childcare limit rises with the other rates. A rise later in the year, as
    # in June 2023, is weighed in months_without_an_award.
    children = benunit("uc_childcare_element_eligible_children", period)
    childcare = benunit("uc_childcare_element", period) / MONTHS_IN_YEAR
    first = uc_childcare_limit_by_assessment_period(benunit, period, parameters)[0]
    old_limit = select(
        [children == 0, children == 1],
        [0, childcare_limit_before("1")],
        default=childcare_limit_before("2"),
    )
    lost = lost + max_(min_(childcare, first) - old_limit, 0)
    earns_more = (
        benunit("uc_earned_income_before_work_allowance", period) / MONTHS_IN_YEAR
        > allowance
    )
    lost = lost + (
        (allowance - old_allowance)
        * now.means_test.reduction_rate
        * benunit("is_uc_work_allowance_eligible", period)
        * earns_more
    )
    return max_(lost, 0)


def months_without_an_award(benunit, period, parameters, award, lost_at_most):
    """What a small award can do by law within the year, where the model has one
    award for all of it. Returns whether some months may have no award, and so
    none of the payments that need one, and how much more the other months then
    pay than the model's award for the year.

    ``lost_at_most`` is what a year at the lowest month's National Insurance
    would take off the award. In 2023-24 the childcare limit rose in June, so
    the first two months have less than the average, but an award can't fall
    below nil."""
    limits = uc_childcare_limit_by_assessment_period(benunit, period, parameters)
    lowest = min(limits, key=np.sum)
    months_at_lowest = sum(np.array_equal(limit, lowest) for limit in limits)
    childcare = benunit("uc_childcare_element", period)
    # A year at the lowest limit has this much less childcare element.
    shortfall = childcare - min_(childcare, lowest * MONTHS_IN_YEAR)
    may_end = award <= max_(lost_at_most, shortfall)
    extra = max_(shortfall - award, 0) * months_at_lowest / MONTHS_IN_YEAR
    return may_end, extra


def award_gained_from_taper_cut(benunit, period, parameters, award):
    """How much more Universal Credit the family has by law than the model works
    out in 2021-22. The taper fell to 55% and the work allowances rose for
    assessment periods that ended on or after 24 November 2021 (SI 2021/1283
    reg. 1(2)). The model uses April's values all year."""
    p = parameters(period).gov.dwp.universal_credit
    rates = assessment_period_values(
        benunit, period, p.means_test.reduction_rate, "means_test.reduction_rate"
    )
    if len(set(rates)) == 1:
        return np.zeros(benunit.count)
    allowances = [
        assessment_period_values(
            benunit,
            period,
            p.means_test.work_allowance[kind],
            f"means_test.work_allowance.{kind}",
        )
        for kind in ("with_housing", "without_housing")
    ]
    housing = benunit("uc_housing_costs_element", period) > 0
    has_allowance = benunit("is_uc_work_allowance_eligible", period)
    earned = benunit("uc_earned_income_before_work_allowance", period) / MONTHS_IN_YEAR
    increase = p.standard_allowance.temporary_increase
    most = (
        benunit("uc_maximum_amount", period)
        - benunit("uc_unearned_income", period)
        - increase.amount * increase.months
    ) / MONTHS_IN_YEAR
    by_law = 0
    for month, (rate, with_housing, without) in enumerate(zip(rates, *allowances)):
        allowance = where(housing, with_housing, without) * has_allowance
        most_in_month = most + increase.amount * (month < increase.months)
        by_law = by_law + max_(most_in_month - rate * max_(earned - allowance, 0), 0)
    return max_(by_law - award, 0)


def claims_and_their_cost(benunit, period, periods, award, scp, top_up):
    """What each claim that the family could make brings, its award and Scottish
    Child Payment, and the top-up that it costs. The first claim is for the whole
    year. Where the award is worked out by assessment period (``periods``), one
    for each of HALVES follows."""
    if periods is None:
        return [(award + scp, top_up)]
    # An award for some months of the year brings the payment for those weeks
    # only, and ends Tax-Free Childcare in those quarters only.
    claims = []
    for half in (None, *HALVES):
        amounts = [
            amount * (half is None or in_half(number, half))
            for number, (_, amount) in enumerate(periods)
        ]
        awarded = [amount > 0 for amount in amounts]
        weeks = weeks_with_award(awarded, period.start.year)
        lost = QUARTERS_IN_YEAR - count_quarters_without(awarded)
        claims.append(
            (
                sum(amounts) / 100 + scp * weeks / WEEKS_IN_YEAR,
                top_up * lost / QUARTERS_IN_YEAR,
            )
        )
    return claims


def claims_by_what_they_forgo(claims):
    """``claims`` in the order of what they forgo: NOTHING, WHOLE_YEAR (no claim)
    and, if they are there, each of HALVES. A claim for one half forgoes the
    other."""
    whole, *halves = claims
    return [whole, (0, 0), *reversed(halves)]


def top_ups_lost(claims):
    return [lost for _, lost in claims_by_what_they_forgo(claims)]


def leads_of_the_top_up(claims):
    """How much more than a claim for the whole year the family has by forgoing
    WHOLE_YEAR and each of HALVES."""
    claim, *others = [
        brings - lost for brings, lost in claims_by_what_they_forgo(claims)
    ]
    return [other - claim for other in others]


def worth_most(leads, by_the_year):
    """What to forgo, by the leads over a claim for the whole year. Half a penny
    more is no more for a half, since the sums are not exact. Between a half and
    the whole year that are worth the same, the family claims for the other half."""
    whole, *halves = leads
    forgone = where(whole > 0, WHOLE_YEAR, NOTHING)
    most = max_(whole, 0)
    for half, lead in zip(HALVES, halves):
        better = ~by_the_year & (lead > 0.005) & (lead >= most)
        forgone = where(better, half, forgone)
        most = where(better, lead, most)
    return forgone


def part_of_year_forgone(benunit, period, parameters):
    """The part of the year in which each family takes Tax-Free Childcare instead of
    Universal Credit: NOTHING, one of HALVES or WHOLE_YEAR."""
    p = parameters(period).gov.hmrc.tax_free_childcare
    forgone = np.full(benunit.count, NOTHING)
    if not any(
        program in UNIVERSAL_CREDIT_AWARDS for program in p.disqualifying_benefits
    ):
        # Universal Credit no longer ends Tax-Free Childcare.
        return forgone
    award = benunit("uc_maximum_amount", period) - benunit(
        "uc_income_reduction", period
    )
    person = benunit.members
    top_up = add(benunit, period, ["tax_free_childcare_without_universal_credit"])
    esa_payable = person("esa_income_payable_share", period) > 0
    esa_award = benunit.sum(person("esa_income_reported", period) * esa_payable)
    legacy = (add(benunit, period, LEGACY_AWARDS) > 0) | (esa_award > 0)
    keeps_no_legacy_award = ~legacy | benunit("legacy_benefits_closed", period)
    can_choose = (
        benunit("claims_universal_credit", period) & keeps_no_legacy_award & (award > 0)
    )
    part_of_year = declares_for_part_of_year(benunit, period, parameters)
    scp = scottish_child_payment_from_claim(benunit, period, parameters)
    # In 2021-22 the award is by assessment period, except for the families that
    # have one test for the year.
    periods = assessment_periods(benunit, period, parameters)
    by_the_year = np.ones(benunit.count, dtype=bool)
    if periods is not None:
        by_the_year = benunit("uc_counts_the_whole_year", period)
    claims = claims_and_their_cost(benunit, period, periods, award, scp, top_up)
    forgone = where(
        can_choose & part_of_year,
        worth_most(leads_of_the_top_up(claims), by_the_year),
        forgone,
    )

    # What the family has if the benefit counts for neither programme.
    from_benefits = disabled_child_amounts_from_benefits(benunit, period)
    award_without = award - from_benefits
    top_up_without = benunit.sum(
        top_up_without_disability_benefits(person, period, parameters)
    )
    has_top_up_without = (top_up_without > 0) & (
        (award_without <= 0) | (top_up_without > award_without + scp)
    )
    has_award_without = ~has_top_up_without & (award_without > 0)

    # How far the model may overstate the claim (see the documentation).
    overstated, lost_at_most = award_lost_to_national_insurance_cuts(
        benunit, period, parameters
    )
    lost_in_first_period = by_the_year * award_lost_before_uprating(
        benunit, period, parameters
    )
    starts_late = (lost_in_first_period > 0) & (
        award <= lost_in_first_period * MONTHS_IN_YEAR
    )
    overstated = overstated + min_(lost_in_first_period, award / MONTHS_IN_YEAR)
    may_end, extra = months_without_an_award(
        benunit, period, parameters, award, lost_at_most
    )
    payments = parameters(
        period
    ).gov.treasury.cost_of_living_support.means_tested_households
    margin = overstated + payments.decided_before_year
    # With no award in the first period, neither is what needs one then.
    margin = margin + starts_late * (
        scp * WEEKS_IN_FIRST_PERIOD / WEEKS_IN_YEAR + payments.decided_in_first_period
    )
    margin = margin + may_end * (scp + payments.decided_after_cut)
    # A family without an award if the benefit doesn't count claims only if
    # the claim leads the top-up by more than the margin, so that it is
    # worth more by law, and what it has otherwise by twice that, so that
    # the model's amount is nearer to the law than what it has otherwise.
    ahead = top_up - where(has_top_up_without, top_up_without, 0)
    margin = where(
        has_award_without,
        overstated * (from_benefits > 0) - extra,
        max_(margin, 2 * margin - ahead),
    )
    # In 2021-22 the model understates the claim of a family that has one test for
    # the year. The top-up has to lead by that too, unless the claim's amount in
    # the model is below what the family has without the benefit.
    understated = by_the_year * award_gained_from_taper_cut(
        benunit, period, parameters, award
    )
    margin = margin - min_(understated, ahead)
    # Every family with a top-up is compared, also one whose award is worth
    # more: the award can end a larger Council Tax Reduction.
    undecided = can_choose & ~part_of_year & (top_up > 0)
    home = benunit.value_from_first_person(person.household.members_entity_id)
    while undecided.any():
        # One family in each home decides at a time, with the others' choice
        # held: some payments are the home's, not a family's.
        waiting = np.flatnonzero(undecided)
        _, first = np.unique(home[waiting], return_index=True)
        deciding = np.zeros(benunit.count, dtype=bool)
        deciding[waiting[first]] = True
        with household_subset(
            benunit.simulation,
            "universal_credit_or_tax_free_childcare",
            benunit.project(deciding),
        ) as homes:
            options = [
                [
                    benunit.value_from_first_person(amount)
                    for amount in benefits_less_income_tax(
                        homes,
                        name,
                        period,
                        parameters,
                        benunit.project(where(deciding, part, forgone)),
                    )
                ]
                for name, part in (
                    ("claims_universal_credit_award", NOTHING),
                    ("takes_tax_free_childcare", WHOLE_YEAR),
                    *(
                        (f"takes_tax_free_childcare_in_half_{half}", half)
                        for half in (HALVES if len(claims) > 1 else ())
                    ),
                )
            ]
        with_claim, discount = options[0]
        leads = []
        lost_with_claim, *lost_with_option = top_ups_lost(claims)
        for (without_claim, discount_left), lost in zip(options[1:], lost_with_option):
            gain = np.round(lost_with_claim - lost + without_claim - with_claim, 2)
            loss = where(has_award_without, max_(discount - discount_left, 0), 0)
            leads.append(gain - loss)
        leads[0] = leads[0] + margin
        forgone = where(deciding, worth_most(leads, by_the_year), forgone)
        undecided = undecided & ~deciding
    return forgone


class forgoes_universal_credit_for_tax_free_childcare(Variable):
    value_type = bool
    entity = BenUnit
    label = "Forgoes Universal Credit for Tax-Free Childcare"
    documentation = (
        "Whether a family that would claim Universal Credit takes Tax-Free "
        "Childcare instead. It does if the top-up it would get "
        "(tax_free_childcare_without_universal_credit) leaves its household "
        "with more than the claim does "
        "once everything else that the choice changes in household net income "
        "is counted: Council Tax Reduction, the Scottish Child Payment, the means-tested Cost of "
        "Living Payments, Winter Heating Payment and other benefits that an "
        "award brings, and the Childcare Grant that a declaration for "
        "Tax-Free Childcare takes away. Universal Credit is paid only on a "
        "claim, and any award ends Tax-Free Childcare, so a family better "
        "off with the top-up does not claim. The award is taken before "
        "deductions, which repay debts the family owes either way. Close calls "
        "go by what the family has if its child's disability benefit counts "
        "for neither programme. If that is an award, the family keeps the "
        "claim unless it gains more than the Warm Home Discount it would "
        "lose, which is outside household net income. If it is the top-up or "
        "nothing, the family claims only if the claim leads by more than the "
        "model may overstate it, and by twice that over what the family has "
        "without the benefit. The model may overstate it because the year's "
        "first assessment period, from 6 April, still has last year's rates "
        "(unless 6 April is a Monday), and in 2022-23 and "
        "2023-24: National Insurance was cut during both years, and the model "
        "charges April's rates all year; the first Cost of Living Payment of "
        "2023-24 needed an award in the year before; and an award so small "
        "that by law it ended in some months brings no Scottish Child Payment "
        "in those months, nor the second payment of 2022-23. "
        "Families of one household that have the choice make it one after "
        "another. A family that entered part of the year's declaration "
        "periods, which have no dates, compares a whole year's top-up with "
        "its award and Scottish Child Payment only. A family with a legacy award a "
        "claim would end keeps its claim. A family that forgoes the award "
        "gets none (universal_credit_pre_benefit_cap); "
        "claims_universal_credit, which other rules read, is unchanged. "
        "In 2021-22 the award is worked out by assessment period, so nothing "
        "in it is overstated. A family can also forgo it for one half of that "
        "year (uc_half_year_forgone) and does what leaves it with the most."
    )
    definition_period = YEAR
    defined_for = "claims_universal_credit"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/5/section/1",
        "https://www.legislation.gov.uk/ukpga/2014/28/section/11",
    )

    def formula(benunit, period, parameters):
        return benunit("uc_part_of_year_forgone", period) == WHOLE_YEAR
