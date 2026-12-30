import calendar

import numpy as np
from policyengine_core.model_api import (
    MONTH,
    MONTHS_IN_YEAR,
    WEEKS_IN_YEAR,
    max_,
    where,
)

from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day
from policyengine_uk.utils.supplied_inputs import _supplied_value
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_contracted_out_earnings import (
    monthly_rebate_band,
)


def model_paydays(year):
    """The month ends from April to the following March, as YYYYMMDD numbers.

    The model spreads a year's pay evenly over them, as
    ni_class_1_employee_additional does.
    """
    months = [(year, month) for month in range(4, 13)]
    months += [(year + 1, month) for month in range(1, 4)]
    return [10_000 * y + 100 * m + calendar.monthrange(y, m)[1] for y, m in months]


def _payday_weights(system, year, rate, dates):
    """Weight payments relative to the annual rate used by the cost solver."""
    # Levy (Repeal) Act 2022 s.2. Other years have one statutory rate.
    if year != 2022 or not rate:
        return [1] * len(dates)

    from policyengine_uk.tax_benefit_system import projected_timelines

    timelines = getattr(system, "_projected_timelines", None) or projected_timelines()
    dated = timelines["gov.hmrc.national_insurance.class_1.employer_scale[1].rate"]

    def on(payday):
        day = f"{payday // 10000}-{payday // 100 % 100:02}-{payday % 100:02}"
        return next(entry.value for entry in dated if entry.instant_str <= day)

    # An override applied after annualisation covers the whole year.
    if rate != on(dates[0]):
        return [1] * len(dates)
    return [on(day) / rate for day in dates]


def secondary_class_1_bands(
    person, period, class_1, *, current_law=False, employer_cost=False
):
    """The year's bands for secondary contributions.

    Each payment of earnings takes the earner's age when it is paid: Class 1
    is due over 16 (SSCBA 1992 s.6(1)), and the secondary threshold (s.9)
    rises to the upper secondary threshold for an earner under 21 (s.9A) and
    to the apprentice upper secondary threshold for a relevant apprentice
    under 25 (s.9B). s.9A(1A) gives s.9B priority, and s.9A still zero-rates
    an under-21 apprentice's earnings above the apprentice threshold up to
    the under-21 one, so the higher threshold applies. Earnings above it bear
    the secondary percentage (s.9A(9)-(10), s.9B(7)).

    An election for a veteran or a special tax site employee applies instead of
    the zero rates by age (National Insurance Contributions Act 2022 ss.1(1)(c)
    and 6(1)(d)). The model doesn't work that out payday by payday: with a claim,
    the whole year takes the age of the year and the limit that
    ``secondary_class_1_threshold`` gives, which can still be the one by age.
    ``employer_cost`` is for the cost variables: with a claim they count the
    contributions at that limit whatever the age, also for the year of a sixteenth
    birthday, so that a claim gives one cost before and after a reform.

    There is one pair for each combination of the zero rates: the share
    of paydays (weighted by rate in split years), and the annual earnings
    above which the secondary percentage is then due. Without a claim, paydays
    before the sixteenth birthday are in none, so the shares can sum to less than
    one. With a claim the year has one share: all of it or, for the charge of
    somebody under 16 at the age of the year, none.

    `class_1` is a Class 1 parameter node, so a variable can apply the
    baseline and the reformed schedule with the same function.
    """
    thresholds = class_1.thresholds
    age_limits = class_1.secondary_zero_rate_age_limits
    secondary_threshold = class_1.employer_scale.components[1].threshold
    birthday = birth_day(person, period)

    def turns(age):
        # A reform can lift an age limit without bound; nobody reaches 200.
        return add_months_to_yyyymmdd(birthday, 12 * min(age, 200))

    turns_16 = turns(16)
    turns_21 = turns(age_limits.under_21_group)
    turns_25 = turns(age_limits.relevant_apprentice)
    # Before s.9B took effect, turning 25 did not split the year.
    apprentice = person("is_apprentice", period) & (
        thresholds.apprentice_upper_secondary_threshold > secondary_threshold
    )
    # A supplied age status that the age does not give holds all year.
    over_16 = person("ni_class_1_secondary_liable", period)
    supplied = over_16 != (person("age", period) >= 16)

    paydays = {(young, trainee): 0 for young in (0, 1) for trainee in (0, 1)}
    dates = model_paydays(period.start.year)
    system = (
        person.simulation.current_law_system
        if current_law
        else person.simulation.tax_benefit_system
    )
    weights = _payday_weights(
        system, period.start.year, class_1.employer_scale.components[1].rate, dates
    )
    if class_1.directors.full_year_category_a_2022_23.in_effect:
        # The annual director rate already includes November's reduction.
        director = person("is_full_year_category_a_director", period)
        weights = [where(director, 1, weight) for weight in weights]
    first_band = {}
    for payday, weight in zip(dates, weights):
        due = where(supplied, over_16, turns_16 <= payday)
        under_21 = payday < turns_21
        relevant_apprentice = apprentice & (payday < turns_25)
        # Turning 21 leaves the apprentice band unchanged when it is
        # at least as generous. Keep one full-year band in that case.
        if (
            thresholds.apprentice_upper_secondary_threshold
            >= thresholds.upper_secondary_threshold
        ):
            under_21 = under_21 & ~relevant_apprentice
        for young, trainee in paydays:
            applies = due & (under_21 == young) & (relevant_apprentice == trainee)
            if payday == dates[0]:
                first_band[young, trainee] = applies
            paydays[young, trainee] = paydays[young, trainee] + weight * applies
            # Age limits are crossed only once. A band that covers both
            # endpoints keeps April's rate exactly until #1807.
            if payday == dates[-1]:
                paydays[young, trainee] = where(
                    first_band[young, trainee] & applies,
                    MONTHS_IN_YEAR,
                    paydays[young, trainee],
                )

    # For a new contributor, use the 2015 annual UST for every birthday.
    # In 2017-20 the weekly UST times 52 exceeds twelve monthly limits
    # by £20-£32. Prorating that excess can worsen the error by over £1.
    # SI 2001/1004 regs 10 and 11(3B)-(3C). Keep reformed limits intact.
    new_limits = {
        2015: (815, 42_385),
        2017: (866, 12 * 3_750),
        2018: (892, 12 * 3_863),
        2019: (962, 12 * 4_167),
        2020: (962, 12 * 4_167),
    }
    limits = new_limits.get(period.start.year)
    bands = []
    for (young, trainee), count in paydays.items():
        weekly = max(
            secondary_threshold,
            thresholds.upper_secondary_threshold if young else 0,
            thresholds.apprentice_upper_secondary_threshold if trainee else 0,
        )
        if limits and weekly == limits[0] and (young or trainee):
            part_year = (
                (count > 0)
                & (count < MONTHS_IN_YEAR)
                & (turns_16 > dates[0])
                & ~supplied
            )
            share = np.asarray(
                where(part_year, count, 0) / MONTHS_IN_YEAR, dtype=np.float32
            )
            bands.append((share, np.float32(limits[1])))
            count = where(part_year, 0, count)
        # In the earnings' float32, so that a full year in one band is charged
        # exactly as with a scalar threshold.
        bands.append(
            (
                np.asarray(count / MONTHS_IN_YEAR, dtype=np.float32),
                np.float32(weekly * WEEKS_IN_YEAR),
            )
        )
    claimed = np.any(
        [claim for claim, _ in elected_limits(person, period, thresholds)], axis=0
    )
    if claimed.any():
        limit = secondary_class_1_threshold(person, period, class_1)
        bands = [(where(claimed, 0, share), start) for share, start in bands]
        bands += [
            (
                np.asarray(
                    claimed & (over_16 | employer_cost) & (limit == start), np.float32
                ),
                np.float32(start),
            )
            for start in np.unique(limit[claimed])
        ]
    if (
        employer_cost
        and class_1.contracted_out.upper_accrual_point
        and person("is_in_contracted_out_pension_scheme", period).any()
    ):
        return _ContractedOutBands(bands, person, period, class_1, system)
    if class_1.directors.full_year_category_a_2022_23.in_effect:
        # An apprentice stays in H at 21. A birthday on 1-5 April falls
        # after the last payday. On the birthday itself category A applies.
        # The later birthday counts if a reform puts the first limit above 25.
        birthday = where(apprentice, max_(turns_21, turns_25), turns_21)
        changes = (
            director
            & over_16
            & ~claimed
            & (birthday > dates[0])
            & (birthday <= (period.start.year + 1) * 10_000 + 405)
        )
        if changes.any():
            before = sum(day < birthday for day in dates) / MONTHS_IN_YEAR
            # The higher limit counts where both ages are reached that day.
            upper = max_(
                where(turns_21 >= birthday, thresholds.upper_secondary_threshold, 0),
                where(
                    apprentice & (turns_25 >= birthday),
                    thresholds.apprentice_upper_secondary_threshold,
                    0,
                ),
            )
            # Weekly parameters store the annual limits divided by 52 to
            # two decimals. Recover regulation 11's whole-pound limits.
            return _DirectorBands(
                bands,
                changes,
                before,
                secondary_threshold * WEEKS_IN_YEAR,
                np.rint(upper * WEEKS_IN_YEAR),
            )
    return bands


def director_chargeable_pay(pay, before, secondary, upper):
    """CA44 (November 2022), paras 57-59. Earlier earnings fill the bands first."""
    return max_(before - upper, 0) + max_(pay - max_(before, secondary), 0)


class _DirectorBands(list):
    """Keep the payday bands for other earners and schedule comparisons."""

    def __init__(self, bands, changes, before, secondary, upper):
        super().__init__(bands)
        self.changes = changes
        self.before = before
        self.secondary = secondary
        self.upper = np.maximum(secondary, upper)

    def charged(self, pay):
        return director_chargeable_pay(
            pay, pay * self.before, self.secondary, self.upper
        )

    def solve(self, cost, rate, offset):
        if not rate:
            return cost
        # For pay P and earlier fraction f, the base is
        # max(0, min(P - S, max((1-f)P, P - U))). Inverting the cost
        # reverses the extrema for a positive rate. Work in NI earnings.
        low, high = (np.minimum, np.maximum) if rate >= 0 else (np.maximum, np.minimum)
        gross = cost.astype(np.float64) - offset
        full = (gross + rate * self.secondary) / (1 + rate)
        later = gross / (1 + rate * (1 - self.before))
        above = (gross + rate * self.upper) / (1 + rate)
        return offset + low(gross, high(full, low(later, above)))


class _ContractedOutBands(list):
    """Ordinary payday bands with the s.41 credit at a candidate pay level."""

    def __init__(self, bands, person, period, class_1, system):
        super().__init__(bands)
        self.person, self.period, self.class_1 = person, period, class_1
        policy = system.parameters(period).gov.contrib.policyengine.employer_ni
        self.pension = (
            0
            if policy.exempt_employer_pension_contributions
            else person("employer_pension_contributions", period)
        )
        # Reading calculated primary NI here would depend on the pay being solved.
        self.paydays = [
            (
                person("ni_class_1_primary_liable", month),
                _supplied_value(person, "ni_class_1_employee_primary", month),
            )
            for month in period.get_subperiods(MONTH)
        ]

    def credit(self, earnings):
        pay = earnings - self.pension
        rebate = self.class_1.contracted_out
        band = monthly_rebate_band(self.person, self.period, self.class_1, pay)
        scale = self.class_1.employee_scale.components
        main, upper = scale[1], scale[2]
        primary = (
            main.rate
            * max_(
                0,
                np.minimum(pay, upper.threshold * WEEKS_IN_YEAR)
                - main.threshold * WEEKS_IN_YEAR,
            )
            / MONTHS_IN_YEAR
        )
        if main.rate < 0 and all(paid is None for _, paid in self.paydays):
            primary = max_(primary, 0)
        return sum(
            liable
            * (
                band * rebate.employer_rate
                + max_(
                    band * rebate.employee_rate - (primary if paid is None else paid), 0
                )
            )
            for liable, paid in self.paydays
        )


def elected_limits(person, period, thresholds):
    """Who has an elected zero rate, and its limit.

    NIC Act 2022 ss.1 and 6 allow alternative elections. The model assumes that an
    employer who claims takes the highest limit open to it for the whole year.
    Both elected limits are already annual (s.8).
    """
    return [
        (
            person("claims_veteran_employer_ni_relief", period),
            thresholds.veteran_upper_secondary_threshold,
        ),
        (
            person("claims_special_tax_site_employer_ni_relief", period),
            thresholds.special_tax_site_upper_secondary_threshold,
        ),
    ]


def secondary_class_1(earnings, bands, rate):
    """Secondary Class 1 on annual earnings paid evenly over the year."""
    ordinary = rate * sum(
        share * max_(earnings - threshold, 0) for share, threshold in bands
    )
    if isinstance(bands, _ContractedOutBands):
        return ordinary - bands.credit(earnings)
    if isinstance(bands, _DirectorBands):
        return where(bands.changes, rate * bands.charged(earnings), ordinary).astype(
            ordinary.dtype
        )
    return ordinary


def cost_before_employer_ni(cost, bands, rate, offset):
    """The x at which x + secondary_class_1(x - offset) equals ``cost``.

    The left side is continuous and increasing
    in x, with a kink at each threshold plus the offset. At a positive rate it is convex:
    the highest of the straight lines that charge the bands below each kink,
    so x is the lowest of those lines' solutions. At a negative rate (a
    subsidy above -100%) it is concave, and x is the highest.
    """
    if isinstance(bands, _ContractedOutBands):
        # Solve x + ordinary(x - offset) = cost + credit(x - offset).
        # The credit changes by at most 7.2p per pound in 2015-16.
        ordinary = list(bands)
        pay = cost_before_employer_ni(cost, ordinary, rate, offset)
        for _ in range(8):
            gross = cost + bands.credit(pay - offset)
            pay = cost_before_employer_ni(gross, ordinary, rate, offset)
        return pay
    nearest = np.fmin if rate >= 0 else np.fmax
    solution = cost
    for _, kink in bands:
        charged = [
            (share, threshold + offset)
            for share, threshold in bands
            if threshold <= kink
        ]
        # Round only after adding one to the marginal rate.
        share_total = sum(share for share, _ in charged)
        slope = (1.0 + rate * share_total.astype(np.float64)).astype(np.float32)
        # An infinite threshold gives no finite solution, and is passed over.
        relief = sum(share * where(share > 0, start, 0) for share, start in charged)
        solution = nearest(solution, (cost + rate * relief) / slope)
    if isinstance(bands, _DirectorBands):
        return where(bands.changes, bands.solve(cost, rate, offset), solution).astype(
            solution.dtype
        )
    return solution


def secondary_class_1_threshold(person, period, class_1):
    """Annual earnings above which the secondary percentage applies, at the
    age that ``age`` gives for the year.

    The charge itself uses ``secondary_class_1_bands``, payday by payday.

    The secondary threshold (SSCBA 1992 s.9), raised to the upper secondary
    threshold for an earner under 21 (s.9A) and to the apprentice upper
    secondary threshold for a relevant apprentice under 25 (s.9B). s.9A(1A)
    gives s.9B priority, and s.9A still zero-rates an under-21 apprentice's
    earnings above the apprentice threshold up to the under-21 one, so the
    higher threshold applies. Earnings above it bear the secondary percentage
    (s.9A(9)-(10), s.9B(7)).

    `class_1` is a Class 1 parameter node, so a variable can apply the
    baseline and the reformed schedule with the same function.
    """
    thresholds = class_1.thresholds
    age_limits = class_1.secondary_zero_rate_age_limits
    age = person("age", period)
    under_21_threshold = where(
        age < age_limits.under_21_group,
        thresholds.upper_secondary_threshold,
        0,
    )
    relevant_apprentice = person("is_apprentice", period) & (
        age < age_limits.relevant_apprentice
    )
    apprentice_threshold = where(
        relevant_apprentice,
        thresholds.apprentice_upper_secondary_threshold,
        0,
    )
    weekly = max_(
        class_1.employer_scale.components[1].threshold,
        max_(under_21_threshold, apprentice_threshold),
    )
    # In the earnings' float32, so that where no zero rate applies the charge
    # is computed exactly as with the scalar secondary threshold.
    annual = np.asarray(weekly * WEEKS_IN_YEAR, dtype=np.float32)
    for claimed, limit in elected_limits(person, period, thresholds):
        annual = max_(annual, where(claimed, limit, 0))
    return annual.astype(np.float32)


def _secondary_rates(class_1):
    """The secondary percentage for employees and for full-year category A
    directors.

    In 2022-23 directors have the annual 14.53% (Health and Social Care Levy
    (Repeal) Act 2022 Sch. para 5(3)(b)). The secondary percentage did not
    change during any other year the model covers, so everyone shares it.
    """
    rate = class_1.employer_scale.components[1].rate
    directors = class_1.directors.full_year_category_a_2022_23
    return rate, directors.employer_rate if directors.in_effect else rate


def by_secondary_rate(person, period, amount, *class_1):
    """``amount`` at the secondary percentage for the category each person is
    in. It takes one rate for each Class 1 parameter node in ``class_1``.

    The whole amount is worked out at the ordinary rates and at the rates for
    directors, and only then selected. A reform's rate can be a 64-bit number,
    which changes the precision of all the arithmetic after it. So the ordinary
    rate can't move a director's amount, even in its last bit, and everyone else
    is charged exactly as with one rate for all.
    """
    rates = [_secondary_rates(node) for node in class_1]
    ordinary = amount(*(rate for rate, _ in rates))
    if not any(
        node.directors.full_year_category_a_2022_23.in_effect for node in class_1
    ):
        return ordinary
    return where(
        person("is_full_year_category_a_director", period),
        amount(*(float(director_rate) for _, director_rate in rates)),
        ordinary,
    )


def salary_sacrifice_cost_terms(person, period, current_law=False):
    """The salary sacrifice terms in an employer's cost and NIC earnings.

    Employment income includes salary sacrifice returned to ordinary pay and
    the broad-base haircut, so both are pay. Class 1 earnings also include the
    sacrifice above the cap (salary_sacrifice_pension_ni_excess), which bears
    employer NI but is neither cash pay nor an actual pension payment.

    With `current_law`, each term is its value under current law, so a
    variable can take each schedule's own terms. Returns the pay terms and
    the NIC-only earnings.
    """
    read = person.current_law if current_law else person
    pay = read("salary_sacrifice_returned_to_income", period) + read(
        "salary_sacrifice_broad_base_haircut", period
    )
    return pay, read("salary_sacrifice_pension_ni_excess", period)
