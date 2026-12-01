from policyengine_uk.model_api import *


def ctr_capital_parameter_period(period):
    # The national schemes begin in April 2013. The annual parameter
    # conversion starts in 2015.
    if period.start.year < 2015 and period.start.month == 1:
        return f"{period.start.year}-04-30"
    return period


def scottish_assessment_dates(benunit, period):
    supplied = benunit("council_tax_reduction_scottish_assessment_date", period)
    year = period.start.year
    start = np.datetime64(f"{year}-04-01")
    end = np.datetime64(f"{year + 1}-04-01")
    snapshot = (
        np.datetime64(f"{year}-04-30")
        if period.start.month == 1
        else np.datetime64(period.start.date)
    )
    return where((supplied >= start) & (supplied < end), supplied, snapshot)


def scottish_values_at_dates(parameter, dates):
    # The parameter stores its newest entry first.
    points = parameter.values_list[::-1]
    starts = np.array([point.instant_str for point in points], dtype="datetime64[D]")
    values = np.array([0, *(point.value for point in points)])
    return values[np.searchsorted(starts, dates, side="right")]
