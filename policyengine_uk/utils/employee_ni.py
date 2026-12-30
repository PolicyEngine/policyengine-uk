from contextlib import contextmanager
from contextvars import ContextVar

import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR, max_, where
from policyengine_core.periods import MONTH, YEAR, period as as_period

from policyengine_uk.utils.supplied_inputs import _supplied_value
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


_held_primary = ContextVar("held_contracted_out_primary", default=None)


def primary_entries(person, period):
    return [
        (
            person("ni_class_1_primary_liable", month),
            _supplied_value(person, "ni_class_1_employee_primary", month),
        )
        for month in period.get_subperiods(MONTH)
    ]


def primary_before_pay_step(simulation, year):
    """Keep an entered payment's match and charge at the unstepped pay."""
    if year != 2015:
        return None
    period = as_period(str(year))
    person = simulation.person
    entries = primary_entries(person, period)
    if not any(paid is not None for _, paid in entries):
        return None
    return matches_entries(person, period, entries), person("ni_class_1_income", period)


@contextmanager
def hold_primary_in_pay_step(simulation, primary):
    """Scope the hold to the measurement, including in-place progression steps."""
    token = _held_primary.set((simulation, primary) if primary is not None else None)
    try:
        yield
    finally:
        _held_primary.reset(token)


def contracted_out_primary(person, period, class_1, paydays):
    """Unreduced main Class 1 on liable paydays for regulation 100(4)."""
    held = _held_primary.get()
    if held is not None and held[0] is person.simulation and period.start.year == 2015:
        matched, pay = held[1]
        charge = unreduced_primary(person, period, class_1, paydays, pay)
        return where(matched, charge, 0)
    months = period.get_subperiods(MONTH)
    entries = primary_entries(person, period)
    pay = person("ni_class_1_income", period)
    charge = unreduced_primary(person, period, class_1, paydays, pay)
    if any(paid is not None for _, paid in entries):
        return where(matches_entries(person, period, entries), charge, 0)

    # With no payment entered, keep the comparison with calculated NI.
    paid = sum(
        liable
        * (
            person("ni_class_1_employee", month).astype(np.float64)
            - person("ni_class_1_employee_additional", month)
        )
        for month, (liable, _) in zip(months, entries)
    )
    qualifying = sum(
        person("ni_class_1_contracted_out_earnings", month).astype(np.float64)
        for month in months
    )
    even = paydays * monthly_rebate_band(person, period, class_1, pay)
    net = max_(charge - class_1.contracted_out.employee_rate * qualifying, 0)
    return where(
        (abs(net - paid) <= 0.0605) & (abs(qualifying - even) <= 0.065), charge, 0
    )


def matches_entries(person, period, entries):
    """Test one even job at entered pay, before any employer response."""
    # Core policy cases can supply employment income directly. Read only
    # the stored value here because calculated pay depends on the solver.
    entered_pay = _supplied_value(person, "employment_income", period)
    if entered_pay is None:
        entered_pay = person("employment_income_before_lsr", period)
    pay = entered_pay.astype(np.float64) + sum(
        person(name, period).astype(np.float64)
        for name in (
            "statutory_sick_pay",
            "statutory_maternity_pay_received",
            "statutory_paternity_pay_received",
        )
    )
    count = sum(liable for liable, _ in entries)
    # The entry describes 2015–16 payroll even under a reform. Use the
    # original limits here (regs 8 and 11), retaining the model's 52-week
    # director ceiling. Only unreduced_primary uses the reformed schedule.
    director = person("is_full_year_category_a_director", period)
    member = person("is_in_contracted_out_pension_scheme", period)
    lower = where(director, 5_824, 12 * 486)
    upper = where(director, 40_040, 12 * 3_337)
    band = max_(np.minimum(pay, upper) - lower, 0) / 12
    monthly = max_(np.minimum(pay / 12, 3_532) - 672, 0)
    annual = max_(np.minimum(pay * count / 12, 42_380) - 8_060, 0)
    # SSCBA s.8 and Pension Schemes Act s.41(1A).
    main = where(director, annual / max_(count, 1), monthly)
    net = member * max_(0.12 * main - 0.014 * band, 0)
    paid_total = 0
    expected = 0
    band_difference = 0
    for month, (liable, paid) in zip(period.get_subperiods(MONTH), entries):
        if paid is not None:
            paid_total += liable * paid.astype(np.float64)
            expected += liable * net
        entered = _supplied_value(person, "ni_class_1_contracted_out_earnings", month)
        if entered is not None:
            band_difference += liable * (entered - band)

    # Reg 12(1): the 1.4% rebate and 10.6% or 12% band can each
    # round by half a penny. Above £3,337 the full 10.6% band is
    # exactly £282.49. Twelve times 2 × 0.5p = 12p, or 6p for one
    # qualifying amount. Allow for float32 storage at the upper limits.
    # A nil payment needs no wider window. The £2.604 rebate rounds
    # down to £2.60. Widening would admit two jobs totalling £8,359.56.
    tolerance = where(paid_total > 0, 0.1205, 0.0605)
    return (abs(paid_total - expected) <= tolerance) & (abs(band_difference) <= 0.065)


def unreduced_primary(person, period, class_1, paydays, pay):
    """Charge on the actual or candidate pay after deciding the match."""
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
    return member * main.rate * band * where(director, 1, share)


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
