"""Universal Credit amounts that changed part way through a year.

A parameter holds one value for each year, taken on 30 April. Some changed on
another day, such as the taper and the work allowances on 24 November 2021.
This reads each of the year's twelve assessment periods from the dates the
values were set for.
"""

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR, add, select

from policyengine_uk.utils.supplied_inputs import (
    _supplied_value,
    is_supplied_input,
    supplied_by,
)

UNIVERSAL_CREDIT = "gov.dwp.universal_credit."
# The first year for which the model has all of Universal Credit's rates. Other
# payments, such as tax credits, can be worked out for earlier ones.
FIRST_YEAR = 2015
# An award, or a step on the way to one, that is an input counts for the year.
STEPS = (
    "universal_credit_pre_benefit_cap",
    "uc_income_reduction",
    "uc_maximum_amount",
    "uc_earned_income",
    "uc_work_allowance",
)


def _on(day, dated):
    return next(entry.value for entry in dated if entry.instant_str <= day)


def award_is_entered(benunit, period):
    """Whether the award, or a step on the way to it (STEPS), is an input. It then
    counts for the year, and nothing is worked out by assessment period."""
    return supplied_by(benunit, "universal_credit", period) or any(
        _supplied_value(benunit, name, period) is not None for name in STEPS
    )


def pence(amount):
    """Whole pence; half a penny or more counts as a penny (reg. 6(1); in
    Northern Ireland reg. 7(1) of SR 2016/216). A year's amount is stored to
    some seven digits, which can put a twelfth of it up to a twentieth of a
    penny below the half it comes to."""
    return np.floor(np.asarray(amount, dtype=float) * 100 + 0.55)


def assessment_period_values(benunit, period, annual, path):
    """The value for each assessment period that ends in the tax year.

    The periods are taken to run from the 6th of a month to the 5th of the
    next. A change in the year applies to a period that ends on or after its
    date (SI 2021/1283 reg 1(2); SR 2021/302 reg 1(2)). The next year's rates
    are left to that year.

    Only a year in which current law made such a change is split. A reform that
    changes a few months of another year leaves the annual award alone, as the
    reclaim rules' tests expect. A change made straight to the annual
    parameter, by a structural reform, applies all year.
    """
    from policyengine_uk.tax_benefit_system import projected_timelines

    name = UNIVERSAL_CREDIT + path
    enacted = projected_timelines()
    system = benunit.simulation.tax_benefit_system
    timelines = getattr(system, "_projected_timelines", None) or enacted

    year = period.start.year
    first, last = f"{year}-04-30", f"{year}-12-31"
    changed = _on(first, enacted[name]) != _on(last, enacted[name])
    if not changed or annual != _on(first, timelines[name]):
        return [annual] * 12
    # Uprated amounts are projected from 1 January, ahead of their April date,
    # so follow changes to 31 December and keep the last to the end of the year.
    ends = [f"{year}-{month:02}-05" for month in range(5, 13)] + [last] * 4
    return [_on(end, timelines[name]) for end in ends]


def rise_since_last_year(period, annual, path, included=None):
    """What the monthly rate at ``path`` gained in April.

    The first assessment period of 2021-22 began on 6 April, and the new rates
    are for periods that begin on or after 12 April (SI 2021/162 arts 1(3)(p)
    and 33; SR 2021/82 in Northern Ireland), so it has last year's. A rate that a
    reform of the year has changed gives 0, since that applies all year.
    ``included`` is the path of an amount that last year's rate had in it and
    this year's hasn't.
    """
    from policyengine_uk.tax_benefit_system import projected_timelines

    enacted = projected_timelines()
    year = period.start.year
    dated = enacted[UNIVERSAL_CREDIT + path]
    if annual != _on(f"{year}-04-30", dated):
        return 0
    before = _on(f"{year - 1}-04-30", dated)
    if included:
        before -= _on(f"{year}-04-30", enacted[UNIVERSAL_CREDIT + included])
    return annual - before


def maximum_amount_lost_in_first_period(benunit, period, parameters):
    """What the maximum amount of 2021-22's first assessment period is below the
    others', because it has the rates of 2020-21: 2.54 pounds for a couple and
    1.25 for each child, for example."""
    p = parameters(period).gov.dwp.universal_credit

    def rate_and_rise(path, included=None):
        rate = p
        for name in path.split("."):
            rate = rate[name]
        return rate, rise_since_last_year(period, rate, path, included)

    def months(amount, rate):
        return amount / rate / MONTHS_IN_YEAR if rate else 0

    # Last year's standard allowance included the coronavirus increase, and the
    # first period of this year has it on top of the allowance.
    increase = "standard_allowance.temporary_increase.amount"
    claimant_type = benunit("uc_standard_allowance_claimant_type", period)
    lost = sum(
        (claimant_type == claimant_type.possible_values[name])
        * rate_and_rise(f"standard_allowance.amount.{name}", increase)[1]
        for name in p.standard_allowance.amount
    )
    children = [
        rate_and_rise(f"elements.child.{path}")
        for path in ("first.higher_amount", "amount")
    ]
    element = benunit.members("uc_individual_child_element", period)
    lost = lost + benunit.sum(
        select(
            [np.isclose(element, rate * MONTHS_IN_YEAR) for rate, _ in children],
            [rise for _, rise in children],
            default=0,
        )
    )
    for name, path in {
        "uc_individual_disabled_child_element": "child.disabled",
        "uc_individual_severely_disabled_child_element": "child.severely_disabled",
        "uc_LCWRA_element": "disabled",
    }.items():
        rate, rise = rate_and_rise(f"elements.{path}.amount")
        lost = lost + months(add(benunit, period, [name]), rate) * rise
    # A higher contribution from a non-dependant lowers the amount. A housing
    # costs element that is an input already has it off, and
    # uc_non_dep_receives_pension_credit enters one to end a cycle.
    housing = benunit("uc_housing_costs_element", period)
    if is_supplied_input(benunit, "uc_housing_costs_element", period, housing):
        return lost
    rate, rise = rate_and_rise("elements.housing.non_dep_deduction.amount")
    contributions = benunit("uc_non_dep_deductions", period)
    return lost - (housing > 0) * months(contributions, rate) * rise
