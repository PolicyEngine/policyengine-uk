"""Statutory maternity and paternity pay worked out from entered facts."""

import numpy as np

from policyengine_uk.data.isa_income import latest_input
from policyengine_uk.utils.data_source import built_from_data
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
    qualifying_year = np.clip(entered, FIRST_YEAR, this_year)
    limit = np.zeros(person.count)
    for year in np.unique(qualifying_year):
        thresholds = parameters(
            f"{year}-04-30"
        ).gov.hmrc.national_insurance.class_1.thresholds
        limit[qualifying_year == year] = thresholds.lower_earnings_limit
    qualifies = person(f"{payment}_continuous_employment", period) & (
        earnings >= np.round(limit, 2)
    )
    return np.where((entered >= FIRST_YEAR) & qualifies & (earnings > 0), earnings, 0)


def received(person, payment, period):
    """The amount entered for each person who has one, and the calculated amount
    for everyone else. In data an amount carried from an earlier
    year gives way to explicit no leave or complete facts for this year.
    A reform that neutralises ``payment`` abolishes both, and one that gives
    it a formula decides it."""
    variable = person.simulation.tax_benefit_system.variables[payment]
    if variable.is_neutralized:
        return np.zeros(person.count)
    entered = person(payment, period)
    if variable.get_formula(period) is not None:
        return entered
    calculated = person(f"{payment}_calculated", period)
    if is_supplied_input(person, payment, period, entered):
        return np.where(entered != 0, entered, calculated)

    # After a reported payment, a single week count cannot establish how
    # much of the leave falls in this year. In a household the earlier
    # amount expires, but replacing it still needs both counts.
    earlier = None
    if (
        payment == "statutory_maternity_pay"
        and np.any(calculated > 0)
        and not built_from_data(person.simulation)
    ):
        earlier = latest_input(person.simulation, payment, period, earlier=True)
    if earlier is not None or np.any(entered != 0):
        from policyengine_uk.utils.state_pension import split_amount_rows

        # Every kind of week has to be entered. One alone doesn't say how many of
        # the other are due. Only a dataset retains the earlier payment.
        all_entered = np.ones(person.count, dtype=bool)
        positive_weeks = np.zeros(person.count, dtype=bool)
        for name in WEEKS[payment]:
            weeks = person(name, period)
            if is_supplied_input(person, name, period, weeks):
                all_entered &= split_amount_rows(person, name, period, weeks)
            else:
                all_entered &= weeks != 0
            positive_weeks |= weeks > 0

        if earlier is not None:
            previous = person.get_holder(payment).get_array(
                earlier, person.simulation.branch_name
            )
            calculated = np.where((previous != 0) & ~all_entered, 0, calculated)

        # Complete facts can establish zero pay below the earnings limit.
        complete = (
            (period.start.year >= 2015)
            & (person(f"{payment}_average_weekly_earnings", period) > 0)
            & person(f"{payment}_continuous_employment", period)
            & (person(f"{payment}_qualifying_year", period) >= FIRST_YEAR)
        )
        if payment == "statutory_maternity_pay":
            complete &= person("maternity_allowance", period) <= 0
        entered = np.where(all_entered & (~positive_weeks | complete), 0, entered)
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
