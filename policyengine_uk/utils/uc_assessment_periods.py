"""Universal Credit amounts that changed part way through a year.

A parameter holds one value for each year, taken on 30 April. Some changed on
another day, such as the taper and the work allowances on 24 November 2021.
This reads each of the year's twelve assessment periods from the dates the
values were set for.
"""

from policyengine_uk.utils.supplied_inputs import _supplied_value, supplied_by

UNIVERSAL_CREDIT = "gov.dwp.universal_credit."
# The first year for which the model has all of Universal Credit's rates. Other
# payments, such as tax credits, can be worked out for earlier ones.
FIRST_YEAR = 2015


def _on(day, dated):
    return next(entry.value for entry in dated if entry.instant_str <= day)


def award_is_entered(benunit, period):
    """Whether the award, or what income takes off it, is an input. It then
    counts for the year, and nothing is worked out by assessment period."""
    return supplied_by(benunit, "universal_credit", period) or any(
        _supplied_value(benunit, name, period) is not None
        for name in ("universal_credit_pre_benefit_cap", "uc_income_reduction")
    )


def rise_since_last_year(period, annual, path, included=None):
    """What the monthly rate at ``path`` gained in April 2021.

    The first assessment period of 2021-22 began on 6 April, and the new rates
    are for periods that begin on or after 12 April (SI 2021/162 arts 1(3)(p)
    and 33; SR 2021/82 in Northern Ireland), so it has last year's. Other years,
    which aren't worked out by period, give 0, and so does a rate that a reform
    of the year has changed: that applies all year. ``included`` is the path of
    an amount that last year's rate had in it and this year's hasn't.
    """
    from policyengine_uk.tax_benefit_system import projected_timelines

    enacted = projected_timelines()
    year = period.start.year
    taper = enacted[UNIVERSAL_CREDIT + "means_test.reduction_rate"]
    first = f"{year}-04-30"
    if _on(first, taper) == _on(f"{year}-12-31", taper):
        return 0
    dated = enacted[UNIVERSAL_CREDIT + path]
    if annual != _on(first, dated):
        return 0
    before = _on(f"{year - 1}-04-30", dated)
    if included:
        before -= _on(first, enacted[UNIVERSAL_CREDIT + included])
    return annual - before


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
