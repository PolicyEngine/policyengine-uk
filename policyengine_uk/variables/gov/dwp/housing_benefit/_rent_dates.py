from datetime import date

from policyengine_uk.model_api import *
from policyengine_uk.tax_benefit_system import projected_timelines


def hb_assessment_date(benunit, period):
    dates = benunit("housing_benefit_rate_date", period)
    year = period.start.year
    return where((dates // 10_000 == year) & (year >= 2021) & (year <= 2026), dates, 0)


def hb_calendar_dates(benunit, period, parameters, *, weekly_source):
    """Translate rent cadence for statutory series kept on the other calendar."""
    dates = hb_assessment_date(benunit, period)
    if not np.any(dates):
        return dates
    weekly_rent = benunit("housing_benefit_rent_payable_weekly_or_multiple", period)
    weekly_start = parameters(period).gov.dwp.housing_benefit.weekly_rent_uprating_date
    april_first = period.start.year * 10_000 + 401
    between_starts = (dates >= april_first) & (dates < weekly_start)
    if weekly_source:
        return where(between_starts & ~weekly_rent, weekly_start, dates)
    return where(between_starts & weekly_rent, period.start.year * 10_000 + 331, dates)


def hb_projected_timelines(population):
    """Read the system's rate histories before annual sampling."""
    system = population.simulation.tax_benefit_system
    timelines = getattr(system, "_projected_timelines", None)
    return projected_timelines() if timelines is None else timelines


def hb_rate_instant(yyyymmdd):
    year, month_day = divmod(int(yyyymmdd), 10_000)
    month, day = divmod(month_day, 100)
    return date(year, month, day).isoformat()


def hb_timeline_value(timeline, instant):
    return next((entry.value for entry in timeline if entry.instant_str <= instant), 0)


def hb_allowance_reader(benunit, period, parameters):
    """Read an allowance leaf using the annual snapshot or the claim's rate date."""
    annual = parameters(period).gov.dwp.housing_benefit.allowances
    dates = hb_calendar_dates(benunit, period, parameters, weekly_source=False)
    if not np.any(dates):
        return lambda path: annual[path[0]][path[1]]

    timelines = hb_projected_timelines(benunit)
    actual_dates = hb_assessment_date(benunit, period)

    def read(path):
        key = "gov.dwp.housing_benefit.allowances." + ".".join(path)
        timeline = timelines[key]
        value = annual[path[0]][path[1]]
        # The lower pension cohort begins by separate instrument on 1 April 2021.
        effective = (
            actual_dates
            if path[1] == "aged_from_cutoff" and period.start.year == 2021
            else dates
        )
        for day in np.unique(effective[effective > 0]):
            rate = hb_timeline_value(timeline, hb_rate_instant(day))
            value = where(effective == day, rate, value)
        return value

    return read
