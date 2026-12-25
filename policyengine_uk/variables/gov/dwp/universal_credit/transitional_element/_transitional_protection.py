"""Follow transitional protection from one assessment period to the next.

Great Britain: SI 2014/1230 regs 51 and 55 to 57. Northern Ireland: SR 2016/226
regs 52 and 56 to 58, which match them. Regulation numbers below are Great
Britain's.

Assessment periods last a month and keep the first one's day, so each calendar
month has exactly one that starts in it. A monthly input describes that period.
"""

import calendar

from policyengine_core.periods import period as to_period

from policyengine_uk.model_api import *


def _pennies(values):
    """Recover the supplied pennies before comparing float32 inputs."""
    return np.round(np.asarray(values).astype(np.float64), 2)


def _day(values):
    return np.datetime64(date(*values))


class _Element:
    """An amount in the award's latest period, and when last included."""

    def __init__(self, size):
        self.amount = np.zeros(size)
        self.last_included = np.zeros(size)

    def starts(self, amount):
        return (self.amount <= 0) & (amount > 0)

    def stops(self, amount):
        return (self.amount > 0) & (amount <= 0)

    def increase(self, amount, counts_returns):
        """The rise since the previous period (reg 55(4)).

        An amount included for the first time counts in full. Words added on
        1 June 2025 say the same of an amount "included again". Before then a
        returning amount counts only for a rise over what it last was.
        """
        returning = self.starts(amount) & ~counts_returns
        return max_(amount - where(returning, self.last_included, self.amount), 0)

    def record(self, amount, in_award):
        self.amount = where(in_award, amount, self.amount)
        self.last_included = where(in_award & (amount > 0), amount, self.last_included)


class _Carers:
    """The carer elements of the claimant and partner, all at one rate.

    Holding a first and a second element, not each partner's own, keeps one
    that passes between them from looking like an end and a start.
    """

    def __init__(self, size):
        self.elements = _Element(size), _Element(size)

    @staticmethod
    def _amounts(count, total):
        rate = total / max_(count, 1)
        return where(count >= 1, rate, 0), where(count >= 2, rate, 0)

    def changes(self, count, total, counts_returns):
        """Rise in continuing elements, from added ones and from the larger
        added one, and the larger amount removed."""
        continuing = added = largest_added = removed = 0
        for element, amount in zip(self.elements, self._amounts(count, total)):
            rise = element.increase(amount, counts_returns)
            starts = element.starts(amount)
            continuing = continuing + where(starts, 0, rise)
            added = added + where(starts, rise, 0)
            largest_added = max_(largest_added, where(starts, rise, 0))
            removed = max_(removed, where(element.stops(amount), element.amount, 0))
        return continuing, added, largest_added, removed

    def record(self, count, total, in_award):
        for element, amount in zip(self.elements, self._amounts(count, total)):
            element.record(amount, in_award)


def _health_and_carer_increase(
    health, carers, new, counts_returns, nets_lcw, nets_swap
):
    """Rises in the health and carer elements (reg 55(4), (5) and (5B)).

    One element replaces another when it starts in the period the other stops.
    Reg 55(5B) takes "the element which is being removed" off "the element
    replacing it", so one element offsets one, even when both partners' carer
    elements start or stop. A higher health element that replaces the lower one
    is netted against that alone (reg 55(5)).
    """
    lcw, lcwra = health
    lcw_increase = lcw.increase(new["lcw"], counts_returns)
    lcwra_increase = lcwra.increase(new["lcwra"], counts_returns)
    continuing, added, largest_added, removed = carers.changes(
        new["carer_count"], new["carer"], counts_returns
    )
    lcwra_starts = lcwra.starts(new["lcwra"])
    lcw_starts = lcw.starts(new["lcw"])
    # Reg 55(5): the lower health element replaced by the higher.
    upgrade = nets_lcw & lcw.stops(new["lcw"]) & lcwra_starts
    lcwra_increase = where(upgrade, max_(new["lcwra"] - lcw.amount, 0), lcwra_increase)
    # Reg 55(5B): the carer element and a health element replace each other.
    offset = where(nets_swap & ~upgrade, removed, 0)
    lcw_increase = where(lcw_starts, max_(lcw_increase - offset, 0), lcw_increase)
    lcwra_increase = where(
        lcwra_starts, max_(lcwra_increase - offset, 0), lcwra_increase
    )
    # A lower health element that the higher one replaces is netted above.
    ends = where(lcwra.stops(new["lcwra"]), lcwra.amount, 0) + where(
        lcw.stops(new["lcw"]) & ~lcwra_starts, lcw.amount, 0
    )
    offset = where(nets_swap, ends, 0)
    added = added - min_(largest_added, offset)
    return lcw_increase + lcwra_increase + continuing + added


def _national_living_wage(benunit, opens, month, parameters):
    """The rate of reg 4 of the Minimum Wage Regulations on each opening day.

    The parameter holds one rate for each year, taken on 30 April, so January
    to March would have the next rate. Read the dates it was set for instead.
    A change made straight to the annual parameter wins, as in the reclaim
    rules' taper_rate.
    """
    from policyengine_uk.tax_benefit_system import projected_timelines

    scale = parameters(month).gov.hmrc.minimum_wage.non_apprentice
    annual = float(scale.calc(np.array([66]))[0])
    baseline = projected_timelines()
    system = benunit.simulation.tax_benefit_system
    timelines = getattr(system, "_projected_timelines", None) or baseline
    # The oldest age group's rate is in the last bracket.
    name = f"gov.hmrc.minimum_wage.non_apprentice[{len(scale.amounts) - 1}].amount"
    dated = timelines[name]
    year = month.start.year
    # Projected rates are dated 1 January, but new rates start on 1 April. The
    # baseline shows which entry is a projection; a reform's own date stands.
    january, april = f"{year}-01-01", f"{year}-04-01"
    own = {entry.instant_str: entry.value for entry in baseline.get(name, [])}
    projection = None if april in own else own.get(january)

    def on(day):
        for entry in dated:
            early = entry.instant_str == january and day < april
            if entry.instant_str <= day and not (early and entry.value == projection):
                return entry.value

    if not np.isclose(annual, on(f"{year}-04-30")):
        return np.full(opens.shape, annual)
    days, position = np.unique(opens, return_inverse=True)
    return np.array([on(str(day)) for day in days])[position]


def transitional_protection(benunit, period, parameters):
    """Return this month's transitional element and disregarded capital."""
    month = np.datetime64(str(period.start), "M")
    size = benunit.count
    element = np.zeros(size)
    disregarded = np.zeros(size)
    commencement = _day(
        parameters(period).gov.dwp.universal_credit.elements.transitional_start_date
    )

    # Each year's record can start an award only in its own year.
    starts = np.full(size, np.datetime64("NaT", "D"))
    has_element = np.zeros(size, dtype=bool)
    from_tax_credits = np.zeros(size, dtype=bool)
    migration_capital = np.zeros(size)
    upper_age_waived = np.zeros(size, dtype=bool)
    northern_ireland = np.zeros(size, dtype=bool)
    for year_number in range(commencement.astype(object).year, period.start.year + 1):
        year = to_period(str(year_number))
        claim = benunit("uc_migration_claim", year)
        qualifies = claim == claim.possible_values.QUALIFYING
        tax_credits = benunit("uc_migration_from_tax_credits", year)
        if not (qualifies | tax_credits).any():
            continue
        start = benunit("uc_migration_first_assessment_start", year)
        start = start.astype("datetime64[D]")
        country = benunit.household("country", year)
        region = benunit.household("region", year)
        in_ni = (country == country.possible_values.NORTHERN_IRELAND) | (
            region == region.possible_values.NORTHERN_IRELAND
        )
        begins = (
            (qualifies | tax_credits)
            & (in_ni | (country != country.possible_values.UNKNOWN))
            & (start >= commencement)
            & (start.astype("datetime64[Y]") == np.datetime64(str(year_number), "Y"))
            & (start.astype("datetime64[M]") <= month)
        )
        starts = where(begins, start, starts)
        has_element = where(begins, qualifies, has_element)
        from_tax_credits = where(begins, tax_credits, from_tax_credits)
        migration_capital = where(
            begins, _pennies(benunit("uc_migration_capital", year)), migration_capital
        )
        upper_age_waived = where(
            begins, benunit("uc_migration_upper_age_waived", year), upper_age_waived
        )
        northern_ireland = where(begins, in_ni, northern_ireland)
    begun = ~np.isnat(starts)
    if not begun.any():
        return element, disregarded

    first_months = starts.astype("datetime64[M]")
    first_days = (starts - first_months.astype("datetime64[D]")).astype(int) + 1

    people = benunit.members
    allowance, housing, lcw, lcwra = (_Element(size) for _ in range(4))
    child, disabled_child = (_Element(people.count) for _ in range(2))
    carers = _Carers(size)
    awards = np.zeros(size, dtype=int)  # Assessment periods with an award so far
    gap = np.zeros(size, dtype=int)  # Consecutive monthly periods without one
    # Consecutive periods of low earnings, against the threshold of the award's
    # first day and against each period's own.
    low_fixed = np.zeros(size, dtype=int)
    low_own = np.zeros(size, dtype=int)
    ended = np.zeros(size, dtype=bool)
    earnings_unknown = np.zeros(size, dtype=bool)
    amounts_unknown = np.zeros(size, dtype=bool)
    has_disregard = np.zeros(size, dtype=bool)
    first_reached = np.zeros(size, dtype=bool)
    first_threshold = np.full(size, -1.0)

    for current in np.arange(first_months[begun].min(), month + np.timedelta64(1, "M")):
        label = to_period(str(current))
        p = parameters(label).gov
        protection = p.dwp.universal_credit.transitional_protection
        earnings_test = protection.low_earnings
        rises = protection.relevant_increase

        def amount(name, entity=benunit):
            return _pennies(entity(f"uc_transitional_{name}", label))

        def included_amount(name, entity=benunit):
            return max_(amount(name, entity), 0)

        active = begun & (first_months <= current)
        # A first period that starts on the 31st is followed by shorter months.
        month_length = calendar.monthrange(label.start.year, label.start.month)[1]
        days = min_(where(begun, first_days, 1), month_length)
        opens = current.astype("datetime64[D]") + (days - 1).astype("timedelta64[D]")

        starting = begun & (first_months == current)
        if starting.any():
            initial = _pennies(benunit("uc_initial_transitional_element", label))
            element = where(starting & has_element, initial, element)
            has_disregard |= (
                starting
                & from_tax_credits
                & (migration_capital > protection.capital_disregard.threshold)
            )

        # Reg 57: a new award continues the old one if earnings ended it and
        # entitlement returns within three months.
        status = benunit("uc_transitional_award_status", label)
        statuses = status.possible_values
        in_award = active & (status == statuses.IN_PAYMENT)
        no_award = active & (status == statuses.NO_AWARD_BECAUSE_OF_EARNINGS)
        ended |= active & (status == statuses.ENDED)
        ended |= in_award & (gap > protection.subsequent_award.maximum_gap)
        gap = where(no_award, gap + 1, where(in_award, 0, gap))

        # Reg 56(4): a couple forming or separating.
        ended |= active & benunit("uc_transitional_couple_formed_or_separated", label)

        # Reg 56(2) and (3A): the period after three with low earnings. From 30
        # January 2023 reg 56(3)(a) compares all three with the threshold of
        # the award's first day.
        fixed = opens >= _day(earnings_test.fixed_threshold_start)
        low = where(fixed, low_fixed, low_own)
        exempt = upper_age_waived & (
            awards < earnings_test.upper_age_waived.exempt_assessment_periods
        )
        ended |= (
            active & ~exempt & (low >= earnings_test.consecutive_assessment_periods)
        )
        # Earnings that leave no award break a run of low earnings.
        low_fixed = where(no_award, 0, low_fixed)
        low_own = where(no_award, 0, low_own)

        awards = awards + in_award
        first = in_award & (awards == 1)
        later = in_award & (awards > 1)

        # Reg 55(2) to (5B): increases since the award's previous period.
        new_allowance = amount("standard_allowance")
        new_housing = included_amount("housing_costs_element")
        carer = included_amount("carer_element", people)
        new = {
            "lcw": included_amount("lcw_element"),
            "lcwra": included_amount("lcwra_element"),
            "carer": benunit.sum(carer),
            "carer_count": benunit.sum(carer > 0),
        }
        new_child = included_amount("child_amount", people)
        new_disabled_child = included_amount("disabled_child_amount", people)
        amounts_unknown |= later & ((new_allowance < 0) | (allowance.amount < 0))
        returns = opens >= _day(rises.returning_element_start)
        replacement = rises.health_replacement_start
        person_returns = benunit.project(returns)
        housing_excepted = (
            benunit("uc_transitional_housing_follows_housing_benefit", label)
            & housing.starts(new_housing)
            & (opens >= _day(rises.housing_exception_start))
        )
        reduction = (
            allowance.increase(new_allowance, returns)
            + where(housing_excepted, 0, housing.increase(new_housing, returns))
            + _health_and_carer_increase(
                (lcw, lcwra),
                carers,
                new,
                returns,
                opens
                >= where(
                    northern_ireland,
                    _day(replacement.northern_ireland),
                    _day(replacement.great_britain),
                ),
                opens >= _day(rises.carer_health_swap_start),
            )
            + benunit.sum(child.increase(new_child, person_returns))
            + benunit.sum(disabled_child.increase(new_disabled_child, person_returns))
        )
        # Once nil, the element stays nil (reg 55(3)).
        element = where(later, max_(_pennies(element - reduction), 0), element)
        allowance.record(new_allowance, in_award)
        housing.record(new_housing, in_award)
        lcw.record(new["lcw"], in_award)
        lcwra.record(new["lcwra"], in_award)
        carers.record(new["carer_count"], new["carer"], in_award)
        person_in_award = benunit.project(in_award)
        child.record(new_child, person_in_award)
        disabled_child.record(new_disabled_child, person_in_award)

        protected = in_award & ~ended & ~earnings_unknown
        paid = where(protected & has_element & ~amounts_unknown, element, 0)

        # Reg 51: capital over £16,000, for at most twelve assessment periods.
        # A period without that much ends the disregard for later ones.
        capital = amount("capital")
        rule = protection.capital_disregard
        has_disregard &= ~(in_award & (awards > rule.maximum_assessment_periods))
        disregarded = where(
            protected & has_disregard, max_(capital - rule.threshold, 0), 0
        )
        has_disregard &= ~(in_award & (capital <= rule.threshold))

        # Reg 56(2) and (3): this period's earnings can end later periods.
        earned = amount("earned_income")
        own_threshold = amount("administrative_earnings_threshold")
        first_threshold = where(first, own_threshold, first_threshold)
        floor = benunit("uc_transitional_minimum_income_floor_applies", label)

        def reaches(threshold):
            return floor | ((threshold >= 0) & (earned >= threshold))

        first_reached = where(first, reaches(own_threshold), first_reached)
        # Reg 56(3A) has its own threshold and ignores the income floor.
        waived_threshold = _pennies(
            _national_living_wage(benunit, opens, label, parameters)
            * earnings_test.upper_age_waived.weekly_hours
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
        )

        def run(count, threshold):
            below = where(
                upper_age_waived,
                earned < waived_threshold,
                first_reached & ~reaches(threshold),
            )
            return where(in_award, where(below, count + 1, 0), count)

        low_fixed = run(low_fixed, first_threshold)
        low_own = run(low_own, own_threshold)
        # Nil earnings are below any threshold. Under reg 56(3A) only the last
        # three exempt periods, and later ones, can matter.
        threshold = where(fixed, first_threshold, own_threshold)
        known = where(
            upper_age_waived,
            earned >= 0,
            floor | (earned == 0) | ((earned > 0) & (threshold >= 0)),
        )
        needed = where(
            upper_age_waived,
            awards
            > earnings_test.upper_age_waived.exempt_assessment_periods
            - earnings_test.consecutive_assessment_periods,
            first | first_reached,
        )
        earnings_unknown |= in_award & needed & ~known

    return paid, disregarded
