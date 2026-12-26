"""Tax-Free Childcare conditions and top-up shared by the award a family gets
(tax_free_childcare) and the one it would get without a Universal Credit
claim (tax_free_childcare_without_universal_credit)."""

from itertools import product

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input

# The entries of gov.hmrc.tax_free_childcare.disqualifying_benefits that
# are Universal Credit. A family can drop these by not claiming; the tax
# credits stay until the family's legacy awards end.
UNIVERSAL_CREDIT_AWARDS = ("universal_credit", "universal_credit_pre_benefit_cap")

# How far, in pounds, an amount for a year may be from a full year's pay.
ROUNDING = 1


def declares_for_part_of_year(benunit, period, parameters):
    """Whether each family entered a number of declaration periods above 0 and
    below a whole year's. (The formula gives 0 or a whole year's.)

    The number has no dates, so it can't place a period: the model can't tell
    whether it falls while the scheme is open to a child, or while a
    disability benefit is paid. These families keep the cautious reading: the
    periods share out the child's own share of the year, a disability benefit
    does not make a child disabled, a whole year's top-up is weighed against
    Universal Credit, and any top-up ends the Childcare Grant for the year.
    """
    entered = supplied_input(
        benunit, "tax_free_childcare_eligible_declaration_periods", period
    )
    if entered is None:
        return np.zeros(benunit.count, dtype=bool)
    periods_per_year = parameters(
        period
    ).gov.hmrc.tax_free_childcare.declaration_periods_per_year
    return (entered > 0) & (entered < periods_per_year)


def is_entered_as_disabled(person, period):
    """Whether a person has the generic disability input or is blind."""
    return person("is_disabled_for_benefits", period) | person("is_blind", period)


def _weekly_rates(gov):
    """The weekly rates of each component, by variable, of the benefits that
    regulation 5(5) lists."""
    dla, pip = gov.dwp.dla, gov.dwp.pip
    cdp = gov.social_security_scotland.child_disability_payment
    adp = gov.social_security_scotland.adult_disability_payment
    return {
        "dla": {
            "dla_sc": [
                getattr(dla.self_care, x) for x in ("higher", "middle", "lower")
            ],
            "dla_m": [getattr(dla.mobility, x) for x in ("higher", "lower")],
        },
        "pip": {
            "pip_dl": [pip.daily_living.enhanced, pip.daily_living.standard],
            "pip_m": [pip.mobility.enhanced, pip.mobility.standard],
        },
        # Paid at one rate: both enhanced rates of Personal Independence Payment.
        "armed_forces_independence_payment": {
            "armed_forces_independence_payment": [
                pip.daily_living.enhanced + pip.mobility.enhanced
            ],
        },
        "child_disability_payment": {
            "cdp_care": [getattr(cdp.care, x) for x in ("higher", "middle", "lower")],
            "cdp_mobility": [cdp.mobility.higher, cdp.mobility.lower],
        },
        "adult_disability_payment": {
            "adp_daily_living": [adp.daily_living.enhanced, adp.daily_living.standard],
            "adp_mobility": [adp.mobility.enhanced, adp.mobility.standard],
        },
    }


def _is_a_years_pay(amount, weekly_rates):
    """Whether an amount is what the model pays in a year at one of the rates."""
    return np.logical_or.reduce(
        [
            np.abs(amount - rate * WEEKS_IN_YEAR) <= ROUNDING
            for rate in weekly_rates
            if rate > 0
        ]
        or [np.zeros(len(amount), dtype=bool)]
    )


def is_paid_disability_benefit_all_year(person, period, parameters):
    """Whether a benefit that regulation 5(5) lists is paid for a person
    throughout the year.

    A child is disabled only while the benefit "is being paid", and an amount
    for the year has no dates. So the amount has to be a full year's pay:

    - of a component at one of its rates, as every award category gives;
    - or, for a benefit entered as one total, of one of its rates or a pair,
      and no less than any categories entered with it show. A total that half
      a year at another award would also give does not count: 26 weeks at the
      lower rate of both components of Disability Living Allowance is a year
      at the lower rate of one.

    A benefit that a reform adds to the list counts if any of it is paid.
    https://www.legislation.gov.uk/uksi/2015/448/regulation/5
    """
    gov = parameters(period).gov
    rates = _weekly_rates(gov)
    result = np.zeros(person.count, dtype=bool)
    for benefit in gov.hmrc.tax_free_childcare.disabled_child_benefits:
        paid = person(benefit, period)
        if benefit not in rates:
            result = result | (paid > 0)
            continue
        components = rates[benefit]
        amounts = {name: person(name, period) for name in components}
        component_all_year = np.logical_or.reduce(
            [_is_a_years_pay(amounts[name], components[name]) for name in components]
        )
        totals = [
            sum(pair) for pair in product(*([0, *x] for x in components.values()))
        ]
        half_years = [total * WEEKS_IN_YEAR / 2 for total in totals]
        clear_totals = [
            total
            for total in totals
            if not _is_a_years_pay(np.array(half_years), [total]).any()
        ]
        shown = sum(amounts.values())
        result = result | where(
            np.abs(paid - shown) <= ROUNDING,
            component_all_year,
            (paid > shown) & _is_a_years_pay(paid, clear_totals),
        )
    return result


def is_disabled_child_for_tax_free_childcare(person, period, parameters):
    """Whether a child counts as disabled: the generic disability input or
    blindness, or a disability benefit paid throughout the year. The benefit
    does not count for a family that entered part of the year's declaration
    periods (declares_for_part_of_year)."""
    part_of_year = person.benunit.project(
        declares_for_part_of_year(person.benunit, period, parameters)
    )
    return is_entered_as_disabled(person, period) | (
        is_paid_disability_benefit_all_year(person, period, parameters) & ~part_of_year
    )


def meets_tax_free_childcare_family_conditions(benunit, period):
    """The conditions of tax_free_childcare_eligible other than the
    disqualifying programmes and the UK connection: a qualifying child,
    the applicant and any partner within the income limits and the work
    condition.

    The income conditions apply to the applicant and any partner:
    https://www.legislation.gov.uk/ukpga/2014/28/section/3
    https://www.legislation.gov.uk/ukpga/2014/28/section/10
    https://www.legislation.gov.uk/uksi/2015/448/regulation/3
    https://www.legislation.gov.uk/uksi/2015/448/regulation/15
    """
    has_qualifying_child = benunit.any(
        benunit.members("tax_free_childcare_qualifying_child", period),
    )
    meets_income_condition = benunit.all(
        benunit.members("tax_free_childcare_meets_income_requirements", period)
        | ~benunit.members("is_claimant_or_partner", period)
    )
    work_eligible = benunit("tax_free_childcare_work_condition", period)
    return np.logical_and.reduce(
        [has_qualifying_child, meets_income_condition, work_eligible]
    )


def tax_free_childcare_top_up(person, period, parameters, eligible_periods):
    """Each child's top-up when the family holds an eligible account for
    ``eligible_periods`` declaration periods of the year."""
    tax_free_childcare = parameters(period).gov.hmrc.tax_free_childcare
    p = tax_free_childcare.contribution

    # Calculate per-person amounts
    is_qualifying_child = person("tax_free_childcare_qualifying_child", period)

    # A disabled child has the higher limit.
    qualifies_for_higher_amount = is_disabled_child_for_tax_free_childcare(
        person, period, parameters
    )

    childcare_expense = max_(person("childcare_expenses", period), 0)
    uses_qualifying_provider = person(
        "tax_free_childcare_uses_qualifying_provider", period
    )
    eligible_childcare_expense = childcare_expense * uses_qualifying_provider

    # Share of the year the family holds an eligible account. childcare_expenses
    # is an annual figure, so only this share of it is spent while eligible.
    eligible_periods = min_(
        max_(eligible_periods, 0),
        tax_free_childcare.declaration_periods_per_year,
    )
    # Of that, the share of the year in which the scheme is open to this child:
    # it opened by date of birth in 2017-18, and closes in the September after
    # the 11th birthday (16th if disabled). A child with no such day qualifies
    # only if a caller says so, by supplying the age or qualifying child flag,
    # and then has the whole year.
    share_of_year = person("tax_free_childcare_child_share_of_year", period)
    share_of_year = where(is_qualifying_child & (share_of_year == 0), 1, share_of_year)
    eligible_fraction = (
        eligible_periods
        / tax_free_childcare.declaration_periods_per_year
        * share_of_year
    )

    # The top-up is p.rate of the *total* paid to the provider, household and
    # government together — that is what the parameter's own description says
    # and what childcare_expenses records ("Total amount spent on childcare").
    # Childcare Payments Act 2014 section 1(4) sets the top-up at 25% of the
    # qualifying payment *into* the account, and section 21 converts that to
    # R/(100+R) of the topped-up total, i.e. 20% of the gross payment out.
    # HMRC TFC35300 gives the worked example: £2,000 paid in, £500 top-up,
    # £2,500 total. Dividing by (1 - rate) applied the deposit-side 25% to a
    # gross-side figure and overstated every award by a quarter.
    #
    # The eligible share applies to the spend, not only to the cap: a family
    # eligible for half the year puts roughly half its annual childcare spend
    # through the account, so it receives roughly half the top-up. Pro-rating
    # the cap alone left a part-year family below the cap with the full-year
    # amount.
    # Share of annual childcare spending actually paid through the account.
    # Only routed spend attracts a top-up. Clipped to 0-1: data outside that
    # range would otherwise produce a negative or supra-statutory award.
    # Defaults to 1 — a neutral all-spend-routed assumption, not a statutory
    # requirement — so a household calculation returns the statutory amount.
    routed_share = min_(
        max_(person("tax_free_childcare_spend_routed_share", period), 0), 1
    )

    contribution = (
        eligible_childcare_expense * eligible_fraction * routed_share * p.rate
    )

    # Cap the contribution at the maximum amounts, also pro-rated.
    max_amount = (
        where(qualifies_for_higher_amount, p.disabled_child, p.standard_child)
        * is_qualifying_child
        * eligible_fraction
    )

    return min_(contribution, max_amount)
