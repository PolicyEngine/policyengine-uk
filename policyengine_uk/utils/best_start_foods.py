"""Best Start Foods' terms within a fiscal year.

The scheme began on 12 August 2019, its rate rose on 1 August 2021 and its
income limits ended on 26 February 2024, all partway through a fiscal year.
"""

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR, WEEKS_IN_YEAR, where
from policyengine_core.parameters import Parameter

from policyengine_uk.utils.dates import yyyymmdd_to_grid_months
from policyengine_uk.utils.single_precision import whole_pence


def best_start_foods_terms(population, parameters, period):
    """Yield (start, end, terms) for each part of the fiscal year.

    ``start`` and ``end`` are in grid months (utils.dates). The parts divide
    the year where a parameter that keeps its calendar dates changes. A change
    from 1 to 5 April belongs to the next fiscal year, as it does wherever the
    model reads one value a year. Read parameters without calendar dates from
    ``parameters(period)``, not from ``terms``.
    """
    year = period.start.year
    first, last, after = f"{year}-04-06", f"{year + 1}-03-31", f"{year + 1}-04-06"
    schedule = population.simulation.tax_benefit_system.parameters
    schedule = schedule.gov.social_security_scotland.best_start_foods
    days = {first} | {
        value.instant_str
        for leaf in schedule.get_descendants()
        if isinstance(leaf, Parameter)
        and (leaf.metadata or {}).get("preserve_calendar_dates")
        for value in leaf.values_list
        if first < value.instant_str <= last
    }
    days = sorted(days)
    for day, next_day in zip(days, [*days[1:], after]):
        yield (
            _grid_month(day),
            _grid_month(next_day),
            parameters(day).gov.social_security_scotland.best_start_foods,
        )


def _grid_month(day):
    return float(yyyymmdd_to_grid_months(int(day.replace("-", ""))))


def receives_best_start_foods_benefit(benunit, period, terms):
    """Whether the family has a benefit that qualifies it on these ``terms``.

    SSI 2019/193 regulation 10. Until 26 February 2024 Universal Credit,
    Housing Benefit and tax credits qualified a family only up to an income
    limit, and Working Tax Credit only together with Child Tax Credit.
    """
    limits = terms.income_limit
    if terms.working_tax_credit_qualifies and all(
        np.isinf(limit)
        for limit in (
            limits.universal_credit,
            limits.housing_benefit,
            limits.child_tax_credit,
            limits.child_and_working_tax_credit,
        )
    ):
        return benunit("best_start_qualifying_benefit", period)

    def receives(benefit):
        return benunit(benefit, period) > 0

    def within(annual_income, annual_limit):
        return whole_pence(benunit(annual_income, period)) <= whole_pence(annual_limit)

    child_tax_credit = receives("child_tax_credit")
    working_tax_credit = receives("working_tax_credit")
    tax_credit_limit = where(
        working_tax_credit,
        limits.child_and_working_tax_credit,
        limits.child_tax_credit,
    )
    return (
        receives("income_support")
        | receives("claimant_or_partner_jsa_income")
        | receives("claimant_or_partner_esa_income")
        | receives("pension_credit")
        | (
            receives("universal_credit")
            & within(
                "uc_earned_income_before_work_allowance",
                limits.universal_credit * MONTHS_IN_YEAR,
            )
        )
        | (
            receives("housing_benefit")
            & within(
                "housing_benefit_applicable_income",
                limits.housing_benefit * WEEKS_IN_YEAR,
            )
        )
        | (child_tax_credit & within("tax_credits_applicable_income", tax_credit_limit))
        | (
            working_tax_credit
            & ~child_tax_credit
            & bool(terms.working_tax_credit_qualifies)
        )
    )
