"""Statutory maternity and paternity pay worked out from entered facts."""

import numpy as np

from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import is_supplied_input

# The first tax year whose lower earnings limit the model holds.
FIRST_YEAR = 2014
DAYS_IN_WEEK = 7
# The weeks entered for a year. They don't carry into later years.
WEEKS = {
    "statutory_maternity_pay": (
        "statutory_maternity_pay_earnings_related_weeks",
        "statutory_maternity_pay_later_weeks",
    ),
    "statutory_paternity_pay": ("statutory_paternity_pay_paid_weeks",),
}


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
    # A single period can straddle April. Infer continuation only where
    # the two sets of paid weeks fit one birth and the facts agree.
    if this_year > 2015 and np.any(entered == 0):
        weeks = WEEKS[payment]
        current = [person(name, period) for name in weeks]
        if np.any(sum(current) > 0):
            previous = period.last_year
            prior = [person(name, previous) for name in weeks]
            if np.any(sum(prior) > 0):
                maximum = getattr(parameters(period).gov.hmrc, payment).maximum_weeks
                if len(weeks) == 2:
                    fits = (
                        (prior[0] + current[0] <= maximum.earnings_related)
                        & (prior[1] + current[1] <= maximum.later)
                        & ((prior[1] <= 0) | (current[0] <= 0))
                    )
                else:
                    fits = prior[0] + current[0] <= maximum
                continuing = (
                    fits
                    & (sum(current) > 0)
                    & (sum(prior) > 0)
                    & person(f"{payment}_continuous_employment", previous)
                    & (
                        earnings
                        == exact_amount(
                            person(f"{payment}_average_weekly_earnings", previous)
                        )
                    )
                )
                original = person(f"{payment}_qualifying_year", previous)
                entered = np.where(
                    (entered == 0) & continuing,
                    np.where(original > 0, original, this_year - 1),
                    entered,
                )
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


def received(person, payment, period):
    """The amount entered for each person who has one, and the calculated amount
    for everyone else. An amount that an earlier year's entry carries into this
    year gives way to weeks entered for this year. A reform that neutralises
    ``payment`` abolishes both, and one that gives it a formula decides it."""
    variable = person.simulation.tax_benefit_system.variables[payment]
    if variable.is_neutralized:
        return np.zeros(person.count)
    entered = person(payment, period)
    if variable.get_formula(period) is not None:
        return entered
    calculated = person(f"{payment}_calculated", period)
    if np.any(entered != 0) and not is_supplied_input(person, payment, period, entered):
        from policyengine_uk.utils.state_pension import split_amount_rows

        for name in WEEKS[payment]:
            weeks = person(name, period)
            if is_supplied_input(person, name, period, weeks):
                entered = np.where(
                    split_amount_rows(person, name, period, weeks), 0, entered
                )
            else:
                entered = np.where(weeks != 0, 0, entered)
    return np.where(entered != 0, entered, calculated)


def weeks_worked_out(person, payment, period, parameters):
    """The weeks behind the pay in ``received``: those entered with the facts,
    up to the most the law pays, or -1 for someone whose pay was entered as an
    amount or who has none."""
    if period.start.year < 2015:
        return np.full(person.count, -1)
    p = parameters(period).gov.hmrc
    if payment == "statutory_maternity_pay":
        most = p.statutory_maternity_pay.maximum_weeks
        limits = (most.earnings_related, most.later)
    else:
        limits = (p.statutory_paternity_pay.maximum_weeks,)
    weeks = sum(
        np.clip(person(name, period), 0, limit)
        for name, limit in zip(WEEKS[payment], limits)
    )
    calculated = person(f"{payment}_calculated", period)
    from_facts = (calculated > 0) & (
        person(f"{payment}_received", period) == calculated
    )
    # Equal amounts can cover different weeks. Keep the reported weeks for
    # a current payment, but ignore weeks carried with an earlier payment.
    entered = person(payment, period)
    if is_supplied_input(person, payment, period, entered):
        from_facts = from_facts & (entered == 0)
    return np.where(from_facts, weeks, -1)


def retain_leave_inputs(simulation, first):
    """Keep actual Core observations through the first-year export and rebuild.

    Replaying all supplied periods of a column avoids turning a projected
    payment into an explicit override. A year with no IDs uses base order.
    """
    from policyengine_uk.data.entity_contract import identifier_positions

    if "_pending_leave_inputs" in simulation.__dict__:
        return
    pending = simulation._pending_leave_inputs = []
    branch = simulation.branch_name
    ids = simulation.get_holder("person_id")
    base = ids.get_array(first, branch)
    for payment, weeks in WEEKS.items():
        later_weeks = any(
            when != first
            for name in weeks
            for when in simulation.get_holder(name).get_input_periods(branch)
        )
        names = (
            payment,
            *weeks,
            payment + "_average_weekly_earnings",
            payment + "_continuous_employment",
            payment + "_qualifying_year",
            payment + "_weeks",
        )
        for name in names:
            if name not in simulation.input_variables:
                continue
            holder = simulation.get_holder(name)
            periods = holder.get_input_periods(branch)
            if not (name == payment and later_weeks) and not any(
                when != first for when in periods
            ):
                continue
            simulation.input_variables.remove(name)
            for when in periods:
                values = holder.get_array(when, branch)
                if when != first and when in ids.get_input_periods(branch):
                    rows = identifier_positions(ids.get_array(when, branch), base)
                    values = np.where(
                        rows >= 0, values[rows], holder.variable.default_value
                    )
                pending.append((name, when, values))
