from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import (
    birth_offsets,
    child_ends,
    child_intervals,
    childcare_days,
    childcare_end_year,
    worker_days,
    parent_days,
    week_starts,
)
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.variables.gov.dwp._tax_credit_rates import (
    days_in_tax_year,
    rounded_up,
)


# Pounds a week, SI 2002/2005 reg 16(1)(b).
MINIMUM_WEEKLY_CHANGE = 10


def daily_childcare(benunit, period, parameters, *, present=None):
    """Unrounded daily pence before and after the last eligible Saturday.

    A new relevant period needs a fall of £10 or more in the weekly charge, or
    a fall to nil (SI 2002/2008 reg 7(2)(b), SI 2002/2005 reg 16(1)). Without
    one the first amount stays for the rest of the year."""
    WTC = parameters(period).gov.dwp.tax_credits.working_tax_credit
    person = benunit.members
    claimant = person("is_claimant_or_partner", period)
    child = person("is_child_for_working_tax_credit_childcare_element", period)
    charges = max_(0, person("childcare_expenses", period))

    def daily(child):
        children_with_charges = benunit.sum(child & (charges > 0))
        weekly_cap = where(
            children_with_charges >= 2,
            WTC.elements.childcare_2,
            WTC.elements.childcare_1,
        )
        pence_a_year = benunit.sum(where(child | claimant, whole_pence(charges), 0))
        # SI 2002/2005 reg 15(1): the total average weekly charge, "rounding up
        # the total to the nearest whole pound". SI 2002/2008 reg 7(3) Step 8
        # multiplies it by 52 and apportions it over the tax year.
        week = rounded_up(pence_a_year / WEEKS_IN_YEAR / 100) * benunit.any(child)
        costs = week * WEEKS_IN_YEAR * 100
        # Step 9: a seventh of the weekly limit, rounded up to the penny, for
        # each day.
        limit = rounded_up(weekly_cap * 100 / 7)

        amount = WTC.elements.childcare_coverage * min_(
            costs / days_in_tax_year(period), limit
        )
        return amount, week

    if present is not None:
        return daily(child & present)
    before, week_before = daily(child)
    continuing = childcare_end_year(person, period, parameters) > period.start.year
    after, week_after = daily(child & continuing)
    small = (week_after > 0) & (week_before - week_after < MINIMUM_WEEKLY_CHANGE)
    return before, where(small, before, after)


def birth_periods(benunit, period, parameters, starts, ends, work, dependent, care):
    """Reg 7 boundaries, retaining intermediate CTC changes for reg 8."""
    person = benunit.members
    days = days_in_tax_year(period)
    if np.any(care):
        continuing = childcare_end_year(person, period, parameters) > period.start.year
        weeks = week_starts(period, starts)
        # A higher charge has to last four weeks (reg 16(2)(a)). Where paid care
        # for an older child ends sooner, the rise stays on the birth.
        leaving = (
            person("is_child_for_working_tax_credit_childcare_element", period)
            & (person("childcare_expenses", period) > 0)
            & ~continuing
        )
        weeks_left = childcare_days(period) - weeks
        short = (weeks_left > 0) & (weeks_left < 28)
        weeks = where(short & benunit.project(benunit.any(leaving)), starts, weeks)
    previous_week = previous_rate = 0
    previous_parent = np.zeros(benunit.count, dtype=bool)
    intervals = child_intervals(benunit, period, starts, ends, care=True)
    for start, end, present in intervals:
        parent = benunit.any(present)
        active = parent | (work == days)
        changed = (parent != previous_parent) & ((work < days) | dependent)
        if np.any(care):
            still_young = continuing | benunit.project(start < childcare_days(period))
            born = starts <= benunit.project(start)
            rate, week = daily_childcare(
                benunit, period, parameters, present=born & still_young
            )
            week = where(active & care, week, 0)
            update = (
                (week == 0)
                | (previous_week == 0)
                | (np.abs(week - previous_week) >= MINIMUM_WEEKLY_CHANGE)
            )
            previous_week = where(update, week, previous_week)
            rate = where(update, where(week > 0, rate, 0), previous_rate)
            # A rise in existing charges counts from the Sunday of its week
            # (SI 2002/2005 reg 16(5)(a)).
            due = weeks <= benunit.project(start)
            new_rate, week = daily_childcare(
                benunit, period, parameters, present=due & still_young
            )
            rise = (previous_week > 0) & (week - previous_week >= MINIMUM_WEEKLY_CHANGE)
            previous_week = where(rise, week, previous_week)
            rate = where(rise, new_rate, rate)
            changed |= rate != previous_rate
            previous_rate = rate
        yield start, end, present, parent, active, previous_rate, changed
        previous_parent = parent


class WTC_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Working Tax Credit childcare element"
    documentation = (
        "The family's average weekly charge, a fifty-second of its annual "
        "qualifying charges, is rounded up to a whole pound. Charges are "
        "reassessed after the week containing 1 September if they fall by £10 "
        "or more a week, or to nil. Working Tax Credit needs each child's "
        "weekly charge times 52, while other programmes use actual spending, "
        "so one entry cannot represent both for care starting partway through "
        "the year at birth. A rise of £10 or more a week at a birth counts "
        "from the Sunday of its week. Period costs are "
        "capped by the number of eligible children with paid charges, at a daily "
        "limit rounded up to the penny. Charges entered on a claimant are treated "
        "as unallocated family charges and use the one-child cap unless at least "
        "two eligible children have their own charges."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/13",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/14",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/15",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/16",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/20",
        "https://www.legislation.gov.uk/uksi/2002/2008/regulation/7",
    )
    unit = GBP
    defined_for = "is_WTC_eligible"

    def formula(benunit, period, parameters):
        WTC = parameters(period).gov.dwp.tax_credits.working_tax_credit
        person = benunit.members
        claimant = person("is_claimant_or_partner", period)
        working = claimant & (person("weekly_hours", period) >= WTC.min_hours.lower)
        partner_exception = (
            claimant
            & ~working
            & person("meets_wtc_childcare_partner_exception", period)
        )
        meets_work_test = benunit("is_single", period) | (
            (benunit.sum(working) >= 2)
            | (benunit.any(working) & benunit.any(partner_exception))
        )

        early, late = daily_childcare(benunit, period, parameters)
        days = worker_days(benunit, period, parameters)
        # Reg 7 Steps 8-10: round once per relevant period, after coverage.
        end = where(early == late, days, min_(days, childcare_days(period)))
        first = min_(parent_days(benunit, period, parameters), end)
        pence = rounded_up(early * first) + rounded_up(early * (end - first))
        pence += rounded_up(late * (days - end))
        starts = birth_offsets(person, period, parameters)
        if np.any(starts) and np.any(early):
            ends = child_ends(person, period, parameters)
            affected = benunit.any((starts > 0) & (ends > 0))
            dependent = (benunit("WTC_lone_parent_element", period) > 0) | (
                (benunit("WTC_worker_element", period) > 0)
                & ~benunit.any(
                    claimant & (person("weekly_hours", period) >= WTC.min_hours.default)
                )
            )
            total = pending = 0.0
            for start, stop, _, _, _, rate, changed in birth_periods(
                benunit, period, parameters, starts, ends, days, dependent, early > 0
            ):
                total += where(changed, rounded_up(pending), 0)
                pending = where(changed, 0, pending) + rate * (stop - start)
            pence = where(affected, total + rounded_up(pending), pence)
        return meets_work_test * pence / 100
