"""Universal Credit amounts that changed part way through a year.

A parameter holds one value for each year, taken on 30 April. Some changed on
another day, such as the taper and the work allowances on 24 November 2021.
This reads each of the year's twelve assessment periods from the dates the
values were set for.
"""


def assessment_period_values(benunit, period, annual, path, *, mid_month=False):
    """The value for each assessment period that ends in the tax year.

    Childcare periods run from the 6th to the 5th. For the income floor
    and taper, use periods ending in mid-April through mid-March instead.
    A change in the year applies to a period that ends on or after its
    date (SI 2021/1283 reg 1(2); SR 2021/302 reg 1(2)). The next year's rates
    are left to that year.

    Only a year in which current law made such a change is split. A reform that
    changes a few months of another year leaves the annual award alone, as the
    reclaim rules' tests expect. A change made straight to the annual
    parameter, by a structural reform, applies all year.
    """
    from policyengine_uk.tax_benefit_system import projected_timelines

    name = f"gov.dwp.universal_credit.{path}"
    enacted = projected_timelines()
    system = benunit.simulation.tax_benefit_system
    timelines = getattr(system, "_projected_timelines", None) or enacted

    def on(day, dated):
        return next(entry.value for entry in dated if entry.instant_str <= day)

    year = period.start.year
    first, last = f"{year}-04-30", f"{year}-12-31"
    changed = on(first, enacted[name]) != on(last, enacted[name])
    if not changed or annual != on(first, timelines[name]):
        return [annual] * 12
    # Uprated amounts are projected from 1 January, ahead of their April date,
    # so follow changes to 31 December and keep the last to the end of the year.
    first_month, day = (4, 15) if mid_month else (5, 5)
    ends = [f"{year}-{month:02}-{day:02}" for month in range(first_month, 13)]
    ends.extend([last] * (12 - len(ends)))
    return [on(end, timelines[name]) for end in ends]
