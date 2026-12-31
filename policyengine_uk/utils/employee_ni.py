import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR, max_, where
from policyengine_core.periods import MONTH, YEAR

from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import _supplied_value, supplied_rows
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_contracted_out_earnings import (
    monthly_rebate_band,
)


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

    The second declared bracket is the main band and the third the additional
    one, so a reform that lists them again has to keep that order.

    Where the upper limit is above the primary threshold, or a reform takes a
    threshold or rate away from either band, the schedule applies as it stands.
    The total then includes any band a reform adds; the split covers only the
    first two bands above the primary threshold. Where the two limits meet or
    cross, there is no main band.
    """
    bands = scale.brackets[1:3]
    complete = len(bands) == 2 and all(
        value is not None for band in bands for value in (band.threshold, band.rate)
    )
    if not complete or bands[0].threshold < bands[1].threshold:
        if not split:
            return scale.calc(earnings)
        # The scale leaves out bands without a threshold or a rate.
        thresholds = [*scale.thresholds, np.inf, np.inf]
        rates = [*scale.rates, 0, 0]
        primary = rates[1] * np.minimum(
            max_(earnings - thresholds[1], 0), thresholds[2] - thresholds[1]
        )
        return primary, rates[2] * max_(earnings - thresholds[2], 0)

    if not split:
        earnings = earnings.astype(np.float64)
    # SSCBA 1992 s. 6(1)(a) gates the whole charge. Under s. 8(1) a
    # crossed upper limit leaves the main band empty, but still starts
    # the additional band once the earner is liable.
    main, additional = bands
    extra = where(
        earnings > main.threshold,
        additional.rate * max_(earnings - additional.threshold, 0),
        0,
    )
    return (np.zeros_like(earnings), extra) if split else extra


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


def contribution_pennies(amount):
    """SI 2001/1004 reg 12(1): disregard half a penny or less."""
    # Strip binary noise at a halfpenny before rounding ties down.
    return np.ceil(np.round(amount * 100, 8) - 0.5) / 100


def class_1_for_earnings_test(
    person, period, parameters, pay, directors=None, *, use_entered=False
):
    """Round the charge on recovered pay once per earnings period (regs 8, 12)."""
    months = period.get_subperiods(MONTH)
    if directors is not None:
        liable_pay = pay * director_paydays(person, period) / len(months)
        return contribution_pennies(
            annual_director_ni(directors.employee_scale, liable_pay)
        )

    class_1 = parameters(period).gov.hmrc.national_insurance.class_1
    scale = class_1.employee_scale
    lower, upper = [
        np.float64(scale.components[i].threshold) * WEEKS_IN_YEAR for i in (1, 2)
    ]
    above = max_(0, pay - upper)
    rate = scale.components[1].rate
    director_main = rate * max_(0, max_(0, pay - lower) - above)
    monthly_pay = pay / len(months)
    rebate = class_1.contracted_out.employee_rate
    use_entered = use_entered and rebate and has_primary_payment(person, period)
    if use_entered:
        member = person("is_in_contracted_out_pension_scheme", period)
        same_pay = person("employment_income", period) == person(
            "ni_class_1_income", period
        )
    if rebate:
        band = monthly_rebate_band(person, period, class_1, pay)
        director_main = max_(0, director_main - len(months) * band * rebate)
        rebate = band * rebate

    def on_payday(month):
        liable = person("ni_class_1_primary_liable", month)
        threshold = monthly_primary_threshold(month, scale.components[1].threshold)
        # Reg 11: the ordinary threshold belongs to this payday, including
        # the July 2022 increase. Apply the rebate before reg 12 rounding.
        band_pay = max_(0, monthly_pay - threshold - above / len(months))
        main = max_(0, rate * band_pay - rebate)
        additional = (
            (monthly_pay > threshold)
            * above
            * employee_additional_rate(parameters, month)
        )
        director = liable * (director_main + additional) / len(months)
        ordinary = contribution_pennies(liable * (main + additional / len(months)))
        if use_entered:
            # ESA reg 96(3): an entered primary payment already includes
            # the rebate. A zero can represent two separate low-paid jobs.
            entered = supplied_rows(person, "ni_class_1_employee_primary", month)
            ordinary = where(
                member & same_pay & entered,
                exact_amount(person("ni_class_1_employee", month)),
                ordinary,
            )
        return director, ordinary

    annual, monthly = zip(*(on_payday(month) for month in months))
    return where(
        person("is_full_year_category_a_director", period),
        contribution_pennies(sum(annual)),
        sum(monthly),
    )


def _any_month_supplied(person, name, year):
    # Ask about every month at once: a formula runs again for each question
    # that households answer differently.
    return any(
        [
            _supplied_value(person, name, month) is not None
            for month in year.get_subperiods(MONTH)
        ]
    )


def has_primary_payment(person, year):
    """A single entered month rules out assuming an even year of pay."""
    return _any_month_supplied(person, "ni_class_1_employee_primary", year)


def contracted_out_primary(person, period, class_1, paydays):
    """Unreduced main Class 1 on liable paydays for regulation 100(4).

    Nil where the rebate doesn't absorb it: a payment is then due, and an
    employee contribution entered as nil means separate jobs.
    """
    # A supplied band can represent separate jobs with separate thresholds.
    if has_primary_payment(person, period) or _any_month_supplied(
        person, "ni_class_1_contracted_out_earnings", period
    ):
        return 0
    pay = person("ni_class_1_income", period)
    scale = class_1.employee_scale.components
    main, upper = scale[1], scale[2]
    director = person("is_full_year_category_a_director", period)
    # Regulation 11(3): £672 monthly, £8,060 annually in 2015–16.
    threshold = where(
        director,
        main.threshold * WEEKS_IN_YEAR,
        monthly_primary_threshold(period, main.threshold) * 12,
    )
    # Regulation 8(3): apply the full annual limits to a director's pay
    # on liable paydays. Ordinary employees have a separate period each month.
    share = paydays / 12
    earnings = where(director, pay * share, pay)
    # Regulation 11(2A)(a) prescribes £3,532 per month in 2015–16.
    limit = upper.threshold * WEEKS_IN_YEAR
    if period.start.year == 2015 and upper.threshold == 815:
        limit = where(director, limit, 12 * 3_532)
    band = max_(np.minimum(earnings, limit) - threshold, 0)
    member = person("is_in_contracted_out_pension_scheme", period)
    charge = member * main.rate * band * where(director, 1, share)
    rebate = (
        class_1.contracted_out.employee_rate
        * paydays
        * monthly_rebate_band(person, period, class_1, pay)
    )
    return where(charge <= rebate, charge, 0)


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
