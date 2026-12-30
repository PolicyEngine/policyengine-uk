"""Tax-Free Childcare conditions and top-up shared by the award a family gets
(tax_free_childcare) and the one it would get without a Universal Credit
claim (tax_free_childcare_without_universal_credit)."""

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.hmrc.tax_free_childcare.conditions.tax_free_childcare_child_age_eligible import (
    is_disabled_child_for_tax_free_childcare,
)

# The entries of gov.hmrc.tax_free_childcare.disqualifying_benefits that
# are Universal Credit. A family can drop these by not claiming; the tax
# credits stay until the family's legacy awards end.
UNIVERSAL_CREDIT_AWARDS = ("universal_credit", "universal_credit_pre_benefit_cap")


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


def tax_free_childcare_declaration_periods(benunit, period, parameters):
    """The three-month declaration periods in the year open to an eligible
    family: fewer where the applicant or a partner needs the critical worker
    income limit, which began on 21 July 2020 (SI 2020/656 reg 1)."""
    p = parameters(period).gov.hmrc.tax_free_childcare
    needs_critical_worker_limit = benunit.any(
        benunit.members("is_claimant_or_partner", period)
        & benunit.members("tax_free_childcare_critical_worker_income_exception", period)
    )
    return where(
        needs_critical_worker_limit,
        p.income.critical_worker_declaration_periods,
        p.declaration_periods_per_year,
    )


def tax_free_childcare_top_up(person, period, parameters, eligible_periods):
    """Each child's top-up when the family holds an eligible account for
    ``eligible_periods`` declaration periods of the year."""
    tax_free_childcare = parameters(period).gov.hmrc.tax_free_childcare
    p = tax_free_childcare.contribution

    # Calculate per-person amounts
    is_qualifying_child = person("tax_free_childcare_qualifying_child", period)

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

    cap_fraction = eligible_fraction
    # In 2020 the only age cut-off within the year is 5 September.
    # It falls in the first assumed declaration, 21 July to 20 October.
    # SI 2015/522 reg 12(3) counts through the following day for the
    # maximum. Only spending through the last qualifying day is eligible.
    # https://www.legislation.gov.uk/uksi/2015/522/regulation/12
    if period.start.year == 2020 and not is_supplied_input(
        person,
        "tax_free_childcare_child_share_of_year",
        period,
        person("tax_free_childcare_child_share_of_year", period),
    ):
        parents = person("is_claimant_or_partner", period)
        needs_exception = person.benunit.any(
            parents
            & person("tax_free_childcare_critical_worker_income_exception", period)
        )
        partial = (
            needs_exception
            & is_qualifying_child
            & (eligible_periods > 0)
            & (share_of_year < 1)
        )
        if partial.any():
            # By 2020 the scheme was open from 6 April. The calculated
            # share counts days from then through the last qualifying day.
            year_start = np.datetime64("2020-04-06")
            start = np.datetime64("2020-07-21")
            year_days = (np.datetime64("2021-04-06") - year_start).astype(np.int64)
            days = np.rint(share_of_year * year_days) - (start - year_start).astype(
                np.int64
            )
            quarter = (np.datetime64("2020-10-21") - start).astype(np.int64)
            annual_days = quarter * tax_free_childcare.declaration_periods_per_year
            eligible_fraction = where(
                partial, np.clip(days, 0, quarter) / annual_days, eligible_fraction
            )
            cap_fraction = where(
                partial, np.clip(days + 1, 0, quarter) / annual_days, cap_fraction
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
        * cap_fraction
    )

    return min_(contribution, max_amount)
