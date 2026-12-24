"""Class 2 National Insurance rules shared by ni_class_2 and by the notional
Class 2 that the Universal Credit minimum income floor deducts.

Both charge a whole tax year of self-employment, so they share the s.11(2)
liability test and the number of contribution weeks in the year.
"""

import datetime

import numpy as np


def class_2_contribution_weeks(year: int) -> int:
    """Contribution weeks in the tax year that starts on 6 April of ``year``.

    A contribution week is "a period of seven days beginning with midnight
    between Saturday and Sunday" (SI 2001/1004 reg. 1(2)), and the first week
    of a contribution year starts on the first Sunday after 5 April (HMRC
    NIM70200). A year therefore has one week for each Sunday from 6 April to
    the following 5 April: 53 in 2019-20 and 2025-26, 52 in the other years
    from 2015-16 to 2026-27. NIM70200: "a person who is self-employed for the
    full year will be liable for all 53 weeks."
    """
    start = datetime.date(year, 4, 6)
    end = datetime.date(year + 1, 4, 5)
    # date.weekday() is 6 on a Sunday.
    first_sunday = start + datetime.timedelta(days=(6 - start.weekday()) % 7)
    return (end - first_sunday).days // 7 + 1


def class_2_weeks_within_ages(
    year: int, sixteenth_birthday, pension_age_day
) -> np.ndarray:
    """Contribution weeks of the tax year that a person's age leaves payable.

    s.11(7) SSCBA 1992 rules out any week "before that in which the earner
    attains the age of 16" or "after that in which the earner attains
    pensionable age", so the weeks in which they do are both payable. The two
    days are YYYYMMDD numbers.
    """
    start = datetime.date(year, 4, 6)
    first_sunday = np.datetime64(
        start + datetime.timedelta(days=(6 - start.weekday()) % 7)
    )

    def week_of(day):
        # Contribution weeks counted from the year's first, which is week 0.
        day = np.asarray(day, dtype=np.int64)
        month = (day // 10_000 - 1970) * 12 + day // 100 % 100 - 1
        date = month.astype("datetime64[M]").astype("datetime64[D]") + (
            day % 100 - 1
        ).astype("timedelta64[D]")
        return np.floor_divide((date - first_sunday).astype(np.int64), 7)

    first = np.maximum(week_of(sixteenth_birthday), 0)
    last = np.minimum(week_of(pension_age_day), class_2_contribution_weeks(year) - 1)
    return np.maximum(last - first + 1, 0)


def class_2_liable(relevant_profits, class_2):
    """Whether relevant profits meet the s.11(2) SSCBA 1992 profit condition
    for the year.

    From 2022-23 only relevant profits that exceed the lower profits threshold
    are liable; those from the small profits threshold up to it are treated as
    paid (s.11(5A)-(5B)) and cost nothing. Before then liability started at
    the small profits threshold ("of, or exceeding"). ``class_2`` is the
    gov.hmrc.national_insurance.class_2 parameter node for the year.

    This is the threshold condition only. Callers multiply by the flat rate,
    which is nil from 2024-25, when s.11(2) is omitted; the retained
    thresholds then apply only to a reform that restores a rate.
    """
    return np.where(
        class_2.lower_profits_threshold_applies,
        relevant_profits > class_2.lower_profits_threshold,
        relevant_profits >= class_2.small_profits_threshold,
    )
