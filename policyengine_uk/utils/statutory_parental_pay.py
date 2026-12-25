"""Statutory maternity and paternity pay worked out from entered facts."""

import numpy as np

from policyengine_uk.utils.single_precision import exact_amount

# The first tax year whose lower earnings limit the model holds.
FIRST_YEAR = 2015
DAYS_IN_WEEK = 7


def payments(weekly_rate, weeks, maximum_weeks):
    """Pay for ``weeks`` at ``weekly_rate``. Each payment, for a week or for the
    days of a part week at a seventh each, is rounded up to the next penny (SI
    1986/1960 reg. 28, SI 2002/2818 reg. 4). Rounding to six places first keeps
    32-bit storage from adding a penny or a day."""

    def round_up(pounds):
        return np.ceil(np.round(pounds * 100, 6)) / 100

    weeks = np.clip(np.asarray(weeks, dtype=np.float64), 0, maximum_weeks)
    days = np.round(weeks * DAYS_IN_WEEK, 3)
    whole_weeks = days // DAYS_IN_WEEK
    odd_days = days - whole_weeks * DAYS_IN_WEEK
    return whole_weeks * round_up(weekly_rate) + round_up(
        weekly_rate * odd_days / DAYS_IN_WEEK
    )


def average_weekly_earnings(person, payment, period, parameters):
    """Average weekly earnings where the person qualifies for ``payment``, and
    nil for anyone else: they need the continuous employment, and earnings that
    are not less than the lower earnings limit of the year in which they
    qualified."""
    earnings = exact_amount(person(f"{payment}_average_weekly_earnings", period))
    entered = np.asarray(person(f"{payment}_qualifying_year", period))
    this_year = period.start.year
    qualifying_year = np.clip(
        np.where(entered == 0, this_year, entered),
        min(FIRST_YEAR, this_year),
        this_year,
    )
    limit = np.zeros(person.count)
    for year in np.unique(qualifying_year):
        thresholds = parameters(
            f"{year}-04-30"
        ).gov.hmrc.national_insurance.class_1.thresholds
        limit[qualifying_year == year] = thresholds.lower_earnings_limit
    qualifies = person(f"{payment}_continuous_employment", period) & (
        earnings >= np.round(limit, 2)
    )
    return np.where(qualifies & (earnings > 0), earnings, 0)
