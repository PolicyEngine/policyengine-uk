"""Tax-Free Childcare conditions and top-up shared by the award a family gets
(tax_free_childcare) and the one it would get without a Universal Credit
claim (tax_free_childcare_without_universal_credit)."""

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input

# The entries of gov.hmrc.tax_free_childcare.disqualifying_benefits that
# are Universal Credit. A family can drop these by not claiming; the tax
# credits stay until the family's legacy awards end.
UNIVERSAL_CREDIT_AWARDS = ("universal_credit", "universal_credit_pre_benefit_cap")

# How far, in pounds, an amount for a year may fall short of a full year's pay.
ROUNDING = 1


def declares_for_part_of_year(benunit, period, parameters):
    """Whether each family entered a number of declaration periods above 0 and
    below a whole year's. (The formula gives 0 or a whole year's.)

    The number has no dates, so it can't place a period: the model can't tell
    whether it falls while the scheme is open to a child, or while a
    disability benefit is paid. These families keep the cautious reading: the
    periods share out the child's own share of the year, a disability benefit
    does not make a child disabled, here or for Universal Credit's lower
    disabled child amount (outside the Scottish payments), a whole year's
    top-up is weighed against Universal Credit, and any top-up ends the
    Childcare Grant for the year.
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


def keeps_the_childcare_grant(person, period, parameters):
    """Whether a student in each person's family can have a Childcare Grant that a
    declaration would end, and nobody entered declaration periods.

    The grant pays 85% of the charges and the top-up 20%, so a student doesn't
    declare for a child who qualifies only through a disability benefit. The
    family keeps the grant for the year. Entering four periods says that it
    did declare.
    https://www.legislation.gov.uk/uksi/2011/1986/regulation/45 paragraph (3B)
    """
    benunit = person.benunit
    p = parameters(period).gov.dfe.childcare_grant
    assessed = person("childcare_grant_assessed_dependants_income", period)
    one_child = benunit("childcare_grant_eligible_children", period) == 1
    within_income_limit = where(
        assessed >= 0,
        person("childcare_grant_award_balance", period) > 0,
        person("childcare_grant_household_income", period)
        < where(
            one_child, p.income_limit.one_child, p.income_limit.two_or_more_children
        ),
    )
    country = person.household("country", period)
    student = (
        person("childcare_grant_full_time_student", period)
        & person("childcare_grant_student_finance_eligible", period)
        & person("would_claim_childcare_grant", period)
        & person("childcare_grant_uses_qualifying_provider", period)
        & ~person("childcare_grant_receives_postgraduate_loan", period)
        & within_income_limit
        & person("is_parent", period)
        & (country == country.possible_values.ENGLAND)
    )
    charges = person("childcare_grant_child_eligible", period) & (
        person("childcare_expenses", period) > 0
    )
    keeps = benunit.any(student) & benunit.any(charges & ~person("is_parent", period))
    entered = supplied_input(
        benunit, "tax_free_childcare_eligible_declaration_periods", period
    )
    return keeps if entered is None else keeps & (benunit.project(entered) <= 0)


def is_entered_as_disabled(person, period):
    """Whether a person has the generic disability input or is blind."""
    return person("is_disabled_for_benefits", period) | person("is_blind", period)


def _awards(gov):
    """The disability benefits with award categories, by variable: for each
    component, the inputs with its award category and the weekly rate of each
    category."""
    dla, pip = gov.dwp.dla, gov.dwp.pip
    cdp = gov.social_security_scotland.child_disability_payment
    adp = gov.social_security_scotland.adult_disability_payment
    care = ("higher", "middle", "lower")
    mobility = ("higher", "lower")
    adult = ("enhanced", "standard")
    # The Scottish payments also read the categories of the benefits they
    # replaced.
    return {
        "dla": {
            "dla_sc": (["dla_sc_category"], dla.self_care, care),
            "dla_m": (["dla_m_category"], dla.mobility, mobility),
        },
        "pip": {
            "pip_dl": (["pip_dl_category"], pip.daily_living, adult),
            "pip_m": (["pip_m_category"], pip.mobility, adult),
        },
        "child_disability_payment": {
            "cdp_care": (["cdp_care_category", "dla_sc_category"], cdp.care, care),
            "cdp_mobility": (
                ["cdp_mobility_category", "dla_m_category"],
                cdp.mobility,
                mobility,
            ),
        },
        "adult_disability_payment": {
            "adp_daily_living": (
                ["adp_daily_living_category", "pip_dl_category"],
                adp.daily_living,
                adult,
            ),
            "adp_mobility": (
                ["adp_mobility_category", "pip_m_category"],
                adp.mobility,
                adult,
            ),
        },
    }


def is_paid_disability_benefit_all_year(person, period, parameters, benefits=None):
    """Whether one of ``benefits`` is paid for a person throughout the year.
    Left out, they are those that regulation 5(5) lists for Tax-Free Childcare.
    Universal Credit has a list of its own.

    A child is disabled only while the benefit "is being paid", and an amount
    for the year has no dates. An award category stands for the whole year. An
    amount entered without one counts only from 52 weeks at the highest rate:
    any lower amount could also be a higher award for part of the year.

    - A component is paid all year if its amount is at least 52 weeks at the
      rate of its category, or at its highest rate.
    - A benefit entered as one total also has to be no less than its
      components, or at least 52 weeks at the highest rate of all of them.

    A benefit that a reform adds to the list counts if any of it is paid.
    https://www.legislation.gov.uk/uksi/2015/448/regulation/5
    """
    gov = parameters(period).gov
    awards = _awards(gov)
    if benefits is None:
        benefits = gov.hmrc.tax_free_childcare.disabled_child_benefits

    def is_a_years_pay(amount, weekly_rate):
        return (weekly_rate > 0) & (amount >= weekly_rate * WEEKS_IN_YEAR - ROUNDING)

    result = np.zeros(person.count, dtype=bool)
    for benefit in benefits:
        paid = person(benefit, period)
        if benefit == "armed_forces_independence_payment":
            # Paid at one rate: both enhanced rates of Personal Independence
            # Payment.
            pip = gov.dwp.pip
            result = result | is_a_years_pay(
                paid, pip.daily_living.enhanced + pip.mobility.enhanced
            )
            continue
        if benefit not in awards:
            result = result | (paid > 0)
            continue
        component_all_year = np.zeros(person.count, dtype=bool)
        shown, highest_total = 0, 0
        for component, (categories, rates, levels) in awards[benefit].items():
            amount = person(component, period)
            category_rate = np.zeros(person.count)
            for name in categories:
                category = person(name, period)
                for level in levels:
                    entered = category == category.possible_values[level.upper()]
                    category_rate = max_(category_rate, entered * getattr(rates, level))
            highest = getattr(rates, levels[0])
            component_all_year = (
                component_all_year
                | is_a_years_pay(amount, category_rate)
                | is_a_years_pay(amount, highest)
            )
            shown = shown + amount
            highest_total = highest_total + highest
        result = (
            result
            | (component_all_year & (paid >= shown - ROUNDING))
            | is_a_years_pay(paid, highest_total)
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
