from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.variables.gov.dwp.CTC_disabled_child_element import (
    disabled_for_ctc,
)
from policyengine_uk.variables.gov.dwp.WTC_childcare_element import (
    birth_periods,
    daily_childcare,
)
from policyengine_uk.variables.gov.dwp._tax_credit_periods import (
    birth_offsets,
    child_ends,
    included_children,
    parent_days,
    worker_days,
    childcare_days,
    august_days,
)
from policyengine_uk.utils.single_precision import exact_pence, whole_pence
from policyengine_uk.variables.gov.dwp._tax_credit_rates import (
    days_in_tax_year,
    rounded_down,
    rounded_up,
)


def ctc_daily(benunit, period, parameters, remaining):
    """Reg 8 Step 1, in pence, after any earlier leavers have dropped out."""
    person = benunit.members
    p = parameters(period).gov.dwp.tax_credits.child_tax_credit
    elements = p.elements
    family = remaining
    if p.eligibility.family_element_birth_date_condition_applies:
        family = remaining & (
            birth_day(person, period) < p.eligibility.family_element_born_before
        )
    count = included_children(benunit, period, parameters, remaining)
    disabled = benunit.sum(remaining & disabled_for_ctc(person, period))
    severe = benunit.sum(
        remaining & person("is_severely_disabled_for_benefits", period)
    )

    def daily(rate):
        return rounded_up(rate * 100 / days_in_tax_year(period))

    # Before April 2017 round the combined individual rate only once.
    if not elements.disability_element_is_separate:
        count -= disabled
    base = 0 if elements.disability_element_is_separate else elements.child_element
    return benunit("is_CTC_eligible", period) * (
        benunit.any(family) * daily(elements.family_element)
        + count * daily(elements.child_element)
        + (disabled - severe) * daily(base + elements.dis_child_element)
        + severe
        * daily(base + elements.dis_child_element + elements.severe_dis_child_element)
    )


def work_period_loss(means, income, days, length, basic, care):
    earnings = np.floor(income * length / days)
    threshold = rounded_up(means.income_threshold * 100 * length / days)
    maximum = basic * length + rounded_up(care * length)
    taper = rounded_down(means.income_reduction_rate * max_(0, earnings - threshold))
    return maximum, min_(maximum, taper)


def child_period_loss(means, income, days, length, basic, care, child):
    earnings = np.floor(income * length / days)
    threshold = rounded_up(means.income_threshold_CTC_only * 100 * length / days)
    rate = means.income_reduction_rate
    if rate > 0:
        lower = rounded_up(means.income_threshold * 100 * length / days)
        maximum = basic * length + rounded_up(care * length)
        threshold = max_(threshold, lower + rounded_up(maximum / rate))
    taper = rounded_down(rate * max_(0, earnings - threshold))
    return min_(child * length, taper)


def period_reductions(benunit, period, parameters, annual, *, wtc_only=False):
    """Total and WTC reductions in pence, and births needing annual treatment."""
    fallback = False
    wtc = whole_pence(benunit("WTC_maximum_rate", period))
    ordinary = min_(annual, wtc)
    p = parameters(period).gov.dwp.tax_credits
    if period.start.year < 2015 or not p.active or (wtc_only and not np.any(wtc)):
        return annual, ordinary, fallback
    days = days_in_tax_year(period)
    durations = child_ends(benunit.members, period, parameters)
    starts = birth_offsets(benunit.members, period, parameters)
    births = benunit.any((durations > 0) & (starts > 0))
    leaving = (durations > 0) & (durations < days)
    care = whole_pence(benunit("WTC_childcare_element", period))
    if not np.any(leaving) and not np.any(care) and not np.any(births):
        return annual, ordinary, fallback
    parent = parent_days(benunit, period, parameters)
    work = worker_days(benunit, period, parameters)
    early, late = daily_childcare(benunit, period, parameters)
    early = where(care > 0, early, 0)
    late = where(care > 0, late, 0)
    change = childcare_days(period)
    # The lone-parent and joint-hours elements can end while a claimant
    # still qualifies independently. Other non-childcare elements then stay.
    lone = whole_pence(benunit("WTC_lone_parent_element", period))
    worker = whole_pence(benunit("WTC_worker_element", period))
    person = benunit.members
    individual = benunit.any(
        person("is_claimant_or_partner", period)
        & (person("weekly_hours", period) >= p.working_tax_credit.min_hours.default)
    )
    dependent = lone + where(individual, 0, worker)
    split = (
        (benunit.any(leaving) & (benunit("CTC_maximum_rate", period) > 0))
        | (early != late)
        | ((work < days) & (wtc > 0))
        | ((parent < days) & (dependent > 0))
    )
    if not np.any(split | births):
        return annual, ordinary, fallback
    basic = (wtc - care - dependent) / max_(1, work)
    parent_rate = dependent / max_(1, parent)
    income = exact_pence(benunit("tax_credits_applicable_income", period))
    means = p.means_test
    rate = means.income_reduction_rate

    if np.any(births):
        # Reg 7 and reg 8 can have different boundaries. Accumulate days
        # until the corresponding maximum changes, then apply its own taper.
        work_length = child_length = 0
        work_loss = child_loss = 0
        work_max = child_max = 0.0
        previous_basic = previous_care = previous_child = 0
        periods = birth_periods(
            benunit,
            period,
            parameters,
            starts,
            durations,
            work,
            dependent > 0,
            care > 0,
        )
        for start, end, present, responsible, active, daily_care, changed in periods:
            daily_work = basic * active + parent_rate * responsible
            daily_child = ctc_daily(benunit, period, parameters, present)
            child_max += daily_child * (end - start)
            work_span = where(changed, work_length, 0)
            child_span = where(
                changed | (daily_child != previous_child), child_length, 0
            )
            maximum, loss = work_period_loss(
                means, income, days, work_span, previous_basic, previous_care
            )
            work_max += maximum
            work_loss += loss
            if not wtc_only:
                child_loss += child_period_loss(
                    means,
                    income,
                    days,
                    child_span,
                    previous_basic,
                    previous_care,
                    previous_child,
                )
            work_length = work_length - work_span + (end - start)
            child_length = child_length - child_span + (end - start)
            previous_basic = daily_work
            previous_care = daily_care
            previous_child = daily_child
        maximum, loss = work_period_loss(
            means, income, days, work_length, previous_basic, previous_care
        )
        work_max += maximum
        work_loss += loss
        # An entered element may have no underlying charge or disability
        # flag. Never cap the taper at an incomplete reconstruction.
        ctc = whole_pence(benunit("CTC_maximum_rate", period))
        matched = (np.abs(work_max - wtc) <= 1) & (np.abs(child_max - ctc) <= 1)
        fallback = births & ~matched
        use_periods = births & matched
        if not wtc_only:
            child_loss += child_period_loss(
                means,
                income,
                days,
                child_length,
                previous_basic,
                previous_care,
                previous_child,
            )
            annual = where(use_periods, work_loss + child_loss, annual)
        ordinary = where(use_periods, work_loss, ordinary)
        split &= ~births
        if not np.any(split):
            return annual, ordinary, fallback

    def amounts(start, end):
        length = end - start
        earnings = np.floor(income * length / days)
        lower = rounded_up(means.income_threshold * 100 * length / days)
        maximum = length * (basic * (start < work) + parent_rate * (start < parent))
        maximum += rounded_up(
            length * where(start < change, early, late) * (start < work)
        )
        taper = rounded_down(rate * max_(0, earnings - lower))
        return earnings, lower, maximum, min_(maximum, taper)

    # Reg 7(2): a change in CTC alone does not split WTC.
    first = where((dependent > 0) | (work < days), parent, days)
    second = where(early != late, change, days)
    start = np.zeros_like(parent)
    wtc_loss = 0
    for end in (min_(first, second), second, np.full_like(parent, days)):
        wtc_loss += amounts(start, end)[3]
        start = end

    if wtc_only:
        return annual, where(split, wtc_loss, ordinary), fallback

    # Reg 8(2): split wherever either maximum changes.
    august = august_days(period)
    rates = [
        ctc_daily(benunit, period, parameters, durations > offset)
        for offset in (0, august - 1, august)
    ]
    start = np.zeros_like(parent)
    ctc_loss = 0
    for boundary, changed in (
        (august - 1, rates[0] != rates[1]),
        (august, rates[1] != rates[2]),
        (change, early != late),
        (days, True),
    ):
        end = where(changed | (first == boundary), boundary, start)
        earnings, lower, maximum, _ = amounts(start, end)
        threshold = rounded_up(
            means.income_threshold_CTC_only * 100 * (end - start) / days
        )
        if rate > 0:
            threshold = max_(threshold, lower + rounded_up(maximum / rate))
        daily = where(
            start < august - 1, rates[0], where(start < august, rates[1], rates[2])
        )
        taper = rounded_down(rate * max_(0, earnings - threshold))
        ctc_loss += min_(daily * (end - start), taper)
        start = end
    return (
        where(split, wtc_loss + ctc_loss, annual),
        where(split, wtc_loss, ordinary),
        fallback,
    )


class tax_credits_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Reduction in Tax Credits from means-tested income"
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2008/regulation/7",
        "https://www.legislation.gov.uk/uksi/2002/2008/regulation/8",
    )

    def formula(benunit, period, parameters):
        means_test = parameters(period).gov.dwp.tax_credits.means_test
        rate = means_test.income_reduction_rate
        CTC_pence = whole_pence(benunit("CTC_maximum_rate", period))
        WTC_pence = whole_pence(benunit("WTC_maximum_rate", period))
        income = benunit("tax_credits_applicable_income", period)
        # Steps 3 and 5: income "rounded down to the nearest penny".
        income_pence = np.floor(exact_pence(income))

        def reduction(threshold_pence):
            # Steps 5 and 6: 41% of the excess, "rounded down to the nearest
            # penny".
            return rounded_down(rate * max_(0, income_pence - threshold_pence))

        WTC_reduction = reduction(means_test.income_threshold * 100)
        # Reg 8(3) Step 4: Child Tax Credit's own threshold or, alongside Working
        # Tax Credit and if greater, the lowest income, to the penny, at which no
        # Working Tax Credit is left.
        CTC_threshold = means_test.income_threshold_CTC_only * 100
        if rate > 0:
            lowest_income_without_WTC = means_test.income_threshold * 100 + rounded_up(
                WTC_pence / rate
            )
            CTC_threshold = where(
                WTC_pence > 0,
                max_(CTC_threshold, lowest_income_without_WTC),
                CTC_threshold,
            )
        CTC_reduction = reduction(CTC_threshold)
        # Working Tax Credit is reduced first, then Child Tax Credit.
        pence = where(
            CTC_pence > 0,
            min_(WTC_reduction, WTC_pence) + CTC_reduction,
            WTC_reduction,
        )
        total, _, _ = period_reductions(benunit, period, parameters, pence)
        return total / 100
