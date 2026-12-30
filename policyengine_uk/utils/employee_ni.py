import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR, max_, where
from policyengine_core.periods import MONTH, YEAR


def model_payday(month):
    """The last day of the month a model month stands for.

    The model year labels the tax year starting in April, so January to March
    paydays fall in the next calendar year. Move the month before taking its
    end for leap years.
    """
    if month.start.month < 4:
        month = month.offset(1, YEAR)
    return month.stop


def employee_additional_rate(parameters, month):
    """Ordinary Class 1 additional rate on the model month's payday.

    Only the additional rate retains calendar dates.
    """
    class_1 = parameters(model_payday(month)).gov.hmrc.national_insurance.class_1
    return class_1.employee_scale.components[2].rate


def full_year_director_schedule(class_1):
    """The annual employee schedule for full-year category A directors.

    None in years without one. Only 2022-23 and 2023-24 have one, because the
    Class 1 rates changed during those years and the law gives directors one
    rate for the whole year. `class_1` is a Class 1 parameter node.
    """
    directors = class_1.directors
    for schedule in (
        directors.full_year_category_a_2022_23,
        directors.full_year_category_a_2023_24,
    ):
        if schedule.in_effect:
            return schedule
    return None


def by_employee_schedule(person, period, parameters, amount):
    """``amount(schedule)`` for each person: with None for the ordinary employee
    schedule, and with the annual schedule for a full-year category A director.

    The whole amount is worked out for each group and only then selected. A
    reform's rate can be a 64-bit number, which changes the precision of all the
    arithmetic after it. So the ordinary rate can't move a director's amount,
    even in its last bit.
    """
    ordinary = amount(None)
    directors = full_year_director_schedule(
        parameters(period).gov.hmrc.national_insurance.class_1
    )
    if directors is None:
        return ordinary
    return where(
        person("is_full_year_category_a_director", period), amount(directors), ordinary
    )


def annual_director_ni(scale, earnings, *, split=False):
    """Annual primary Class 1, optionally split into main and additional amounts.

    Only the declared main and additional bands enter the director's charge.
    In 2022-23, setting the first rate to 5% leaves £2,303.11 due on £30,000.
    Appending 5% above £100,000 leaves £6,787.11 due on £120,000. With ordered
    limits, ESA and sacrifice still use the whole scale, including such edits.
    """
    main, additional = scale.brackets[1:3]
    if not split and main.threshold < additional.threshold:
        # Preserve the scale's double-precision total for ESA and sacrifice.
        return scale.calc(earnings)

    if not split:
        earnings = earnings.astype(np.float64)

    # SSCBA 1992 s. 6(1)(a) gates the whole charge. Under s. 8(1) a
    # crossed upper limit leaves the main band empty, but still starts
    # the additional band once the earner is liable.
    # Test before subtracting so two infinite thresholds give an empty band.
    width = (
        additional.threshold - main.threshold
        if additional.threshold > main.threshold
        else 0
    )
    primary = main.rate * np.minimum(max_(earnings - main.threshold, 0), width)
    extra = where(
        earnings > main.threshold,
        additional.rate * max_(earnings - additional.threshold, 0),
        0,
    )
    return (primary, extra) if split else primary + extra


def director_paydays(person, year):
    """How many of the year's 12 paydays a director's annual charge covers.

    No contribution is due on earnings paid before 16 or after pensionable age
    (SSCBA 1992 s. 6(1) and (3)). A director's thresholds are still those of the
    whole year, so the annual schedule applies to the earnings paid on these
    paydays, not to a share of the charge on the year's earnings.
    """
    return sum(
        person("ni_class_1_primary_liable", month).astype(np.float32)
        for month in year.get_subperiods(MONTH)
    )


# SI 2001/1004 reg 11(3)(a). Match the model's April weekly value to
# the prescribed monthly amount. From 2027 assume the freeze continues
# while the model still uses £241.73.
_PRIMARY_THRESHOLDS = {
    2015: (155, 672),
    2016: (155, 672),
    2017: (157, 680),
    2018: (162, 702),
    2019: (166, 719),
    2020: (183, 792),
    2021: (184, 797),
    2022: (190, 823),
}


def monthly_primary_threshold(month, weekly):
    """Section 6 liability threshold for an ordinary monthly payday."""
    year = month.start.year
    baseline, monthly = _PRIMARY_THRESHOLDS.get(year, (241.73, 1_048))
    if weekly != baseline or year < 2015:
        # A weekly reform supplies no monthly equivalent.
        return weekly * WEEKS_IN_YEAR / 12
    if year == 2022 and month.start.month not in (4, 5, 6):
        return 1_048
    return monthly


def primary_class_1_on_pay(person, period, parameters, pay):
    """Primary Class 1 on annual pay spread evenly over the year's paydays,
    on those when the person's age makes it payable.

    The main band uses annual amounts. Additional liability and its rate
    are determined on each payday.
    """
    scale = parameters(period).gov.hmrc.national_insurance.class_1.employee_scale
    primary_threshold = scale.components[1].threshold * WEEKS_IN_YEAR
    upper_earnings_limit = scale.components[2].threshold * WEEKS_IN_YEAR
    # A reform can put the limit below the threshold. The main band is then
    # empty, and pay up to the threshold still bears no contribution.
    above_limit = max_(0, pay - upper_earnings_limit)
    main_band = max_(0, max_(0, pay - primary_threshold) - above_limit)
    months = period.get_subperiods(MONTH)
    liable = [person("ni_class_1_primary_liable", month) for month in months]
    # Weight the rates rather than add monthly amounts, in the pay's float32,
    # so that a full year is charged exactly as on annual pay.
    share = sum(liable_month.astype(int) for liable_month in liable) / len(months)
    additional_rate = sum(
        liable_month
        * (pay / 12 > monthly_primary_threshold(month, scale.components[1].threshold))
        * employee_additional_rate(parameters, month)
        for liable_month, month in zip(liable, months)
    ) / len(months)
    return (
        share.astype(np.float32) * (scale.components[1].rate * main_band)
        + additional_rate.astype(np.float32) * above_limit
    )
