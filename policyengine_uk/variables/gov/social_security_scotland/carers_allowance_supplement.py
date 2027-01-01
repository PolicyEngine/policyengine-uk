from datetime import date, timedelta

from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.overlapping_benefits import (
    assessed_jsa_overlap,
    award_after_overlap,
    award_share,
    war_widows_pension_in,
)
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.variables.household.demographic.country import Country

# Qualifying Mondays, distinct from the dates money reached bank accounts.
# Social Security Scotland prints the dates from April 2020 to April 2025.
# Those for 2018 and 2019 follow the same Monday pattern.
# https://www.socialsecurity.gov.scot/publications/2025/02/summary-statistics-for-carers-allowance-supplement-to-october-eligibility-date-2024
QUALIFYING_DATES = {
    2018: ("2018-04-16", "2018-10-15"),
    2019: ("2019-04-15", "2019-10-14"),
    2020: ("2020-04-13", "2020-10-12"),
    2021: ("2021-04-12", "2021-10-11"),
    2022: ("2022-04-11", "2022-10-10"),
    2023: ("2023-04-10", "2023-10-09"),
    2024: ("2024-04-08", "2024-10-07"),
    # Both dates of 2026 are published.
    # https://www.mygov.scot/carers-allowance-supplement
    2025: ("2025-04-14", "2025-10-13"),
    2026: ("2026-04-13", "2026-10-12"),
}


def likely_supplement(year, april, october, weeks, *, gap):
    """Count possible starts of one continuous gap or one continuous award."""
    # Project the latest known pair of weeks for later saved awards.
    year = min(year, max(QUALIFYING_DATES))
    start = date(year, 4, 6)
    first_monday = start + timedelta(days=-start.weekday() % 7)
    a, b = [
        (date.fromisoformat(day) - first_monday).days // 7
        for day in QUALIFYING_DATES[year]
    ]
    starts = WEEKS_IN_YEAR + 1 - weeks

    def covering(first, last):
        # Start on or before first and finish on or after last.
        return np.maximum(
            0, np.minimum(starts, first + 1) - np.maximum(0, last + 1 - weeks)
        )

    both = covering(a, b)
    april_only = covering(a, a) - both
    october_only = covering(b, b) - both
    neither = starts - both - april_only - october_only
    if gap:
        both, neither = neither, both
        april_only, october_only = october_only, april_only

    # Combine starts giving the same amount. On a tie take the larger sum.
    counts = {}
    for amount, count in (
        (april + october, both),
        (april, april_only),
        (october, october_only),
        (0, neither),
    ):
        counts[amount] = counts.get(amount, 0) + count
    most = np.maximum.reduce(list(counts.values()))
    return np.maximum.reduce(
        [np.where(count == most, amount, 0) for amount, count in counts.items()]
    )


class carers_allowance_supplement(Variable):
    value_type = float
    entity = Person
    label = "Carer's Allowance Supplement"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Two payments a year to people in Scotland who get Carer's Allowance "
        "on a qualifying date, one in April and one in October. Carer Support "
        "Payment also qualified from April 2024 until 14 March 2026. It "
        "started on 19 November 2023, after the last qualifying date of "
        "2023-24, and an award backdated before that day counts as Carer's "
        "Allowance until then. From 15 March 2026 Carer Support Payment comes "
        "with the weekly Scottish Carer Supplement instead "
        "(scottish_carer_supplement). Only people who still get Carer's "
        "Allowance itself, under a saving for people aged 65 or over in 2002, "
        "keep this payment, so from 2026-27 the model pays it only on "
        "carers_allowance in Scotland with no Carer Support Payment. The "
        "person must have been born on or before 27 October 1937. A few "
        "people whose Carer Support Payment was running on after a death or a "
        "move on 14 March 2026 also keep it. For these saved awards in 2026-27, "
        "enter carers_allowance_supplement and set scottish_carer_supplement "
        "to zero. They do not transfer to the weekly supplement, which the "
        "model would otherwise calculate from Carer Support Payment. "
        "The model has annual amounts and no dates. An award for the whole "
        "year counts as receipt on both qualifying dates: one that the model "
        "works out, or an entered one within 1% (or a halfpenny a week) of 52 "
        "weeks at the weekly rate less any overlapping benefit. War widow's "
        "pension comes off only in the weeks it is paid for "
        "(war_widows_pension_weeks). Assessed JSA takes off the number of "
        "weeks that it shares with the payment, wherever in the year they "
        "lie. Where it leaves nothing to pay in some "
        "weeks, the model counts every possible start of one unbroken gap "
        "from the first Monday on or after 6 April. April's date is in week "
        "one in 2021-24 and week two in 2018-20 and 2025-26. October is 26 "
        "weeks later. The most frequent total wins, counting equal payments "
        "together and taking the larger total on a tie. Where the rounding "
        "margin can hide a whole week at a constant reduced rate, an exact "
        "shorter award takes priority and the model counts starts of that "
        "award instead. The same goes for a pre-overlap award of 27 to 51 "
        "full weeks beside a part-year pension that leaves something in every "
        "week. A 2023-24 transfer counts both parts of the award "
        "where there was earlier Carer's Allowance. Otherwise the model "
        "assumes an unbroken award. One worth at least 26 full "
        "weeks but less than the year brings October's payment alone, and a "
        "smaller one brings none. An award with breaks can miss both dates. "
        "Where the award covered only part of the "
        "year or had a break, or a war widow's pension left nothing to pay in "
        "some weeks, enter carers_allowance_supplement: the payment "
        "for the date or dates it covered, or 0 if it covered neither. It "
        "leaves out people who live abroad. The supplement is taxable from "
        "2018-19, and the income-related benefits don't count it."
    )
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/section/81",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/20/2023-11-19",
        "https://www.legislation.gov.uk/ssi/2025/340/schedule/1/paragraph/2/made",
        "https://www.legislation.gov.uk/ssi/2025/340/regulation/6/made",
        "https://www.legislation.gov.uk/uksi/2002/1457/article/4/made",
        "https://www.legislation.gov.uk/ukpga/2019/1/section/12",
        "https://www.mygov.scot/carers-allowance-supplement",
    )

    def formula_2018(person, period, parameters):
        year = period.start.year
        scotland = person.household("country", period) == Country.SCOTLAND
        # Section 81(2) of the 2018 Act, before and after SSI 2025/340.
        allowance = person("carers_allowance", period)
        support = person("carer_support_payment", period)
        rate = parameters(period).gov.dwp.carers_allowance.rate
        full_rate = WEEKS_IN_YEAR * rate
        full_pence = whole_pence(full_rate)
        lists = {
            "carers_allowance": parameters(period).gov.dwp.carers_allowance,
            "carer_support_payment": parameters(
                period
            ).gov.social_security_scotland.carer_support_payment,
        }

        def amount(month):
            return parameters(
                f"{year}-{month:02d}-01"
            ).gov.social_security_scotland.carers_allowance_supplement.amount

        april, october = amount(4), amount(10)

        def payments(paid, benefit):
            """Return the likely total, or -1 for an unknown duration."""
            # What a full year's award leaves, week by week, as in the benefit.
            overlapping = max_(person(f"{benefit}_overlapping_benefits", period), 0)
            pension, share = war_widows_pension_in(
                person, period, overlapping, lists[benefit].overlapping_benefits
            )
            left, share_left = award_after_overlap(
                full_rate, overlapping, pension, share, 1
            )
            # The payment places assessed JSA in whole weeks. Use those weeks.
            full_year = np.ones_like(overlapping)
            assessed = assessed_jsa_overlap(
                person,
                period,
                parameters,
                lists[benefit].overlapping_benefits,
                full_year * full_rate,
                overlapping,
                pension,
                share,
                full_year,
                support_weeks=(
                    person("carer_support_payment_weeks", period)
                    if benefit == "carer_support_payment"
                    else None
                ),
            )
            placed = False
            if assessed is not None:
                placed, amount, weeks = assessed
                left = where(placed, amount, left)
                share_left = where(placed, weeks / WEEKS_IN_YEAR, share_left)
            left = whole_pence(left)
            # Weekly amounts are whole pence, so the margin is at least 26p.
            margin = max_(WEEKS_IN_YEAR * HALF_PENNY * 100, left / 100)
            paid_pence = whole_pence(paid)
            whole_year = (
                (paid_pence > 0) & (left > 0) & (np.abs(paid_pence - left) <= margin)
            )
            # A constant whole-penny balance can identify a short award
            # even where the 26p rounding margin would accept a full year.
            weekly = left / WEEKS_IN_YEAR
            duration = paid_pence / max_(weekly, 1)
            short = (
                np.logical_not(placed)
                & ((pension == 0) | (share == 1))
                & (weekly > 0)
                & (weekly <= margin)
                & (weekly == np.rint(weekly))
                & (duration > 0)
                & (duration < WEEKS_IN_YEAR)
                & (duration == np.rint(duration))
            )
            gaps = np.rint(WEEKS_IN_YEAR * (1 - share_left))
            estimate = where(
                whole_year, likely_supplement(year, april, october, gaps, gap=True), -1
            )
            if np.any(short):
                awards = likely_supplement(
                    year, april, october, where(short, duration, 0), gap=False
                )
                estimate = where(short, awards, estimate)
            # A part-year pension that leaves something to pay in every week
            # lowers the sum and not the number of award weeks. More than 26
            # of them always cover a qualifying date.
            own = allowance if benefit == "carers_allowance" else support
            gross = max_(person(f"{benefit}_pre_overlap", period), 0)
            weeks = np.rint(WEEKS_IN_YEAR * award_share(gross, lists[benefit].rate))
            lowered = (
                (estimate < 0)
                & (pension > 0)
                & (share < 1)
                & (gaps == 0)
                & (left > 0)
                & (own > 0)
                & (paid == own)
                & (weeks > 26)
                & (weeks < WEEKS_IN_YEAR)
            )
            if np.any(lowered):
                awards = likely_supplement(
                    year, april, october, where(lowered, weeks, 0), gap=False
                )
                estimate = where(lowered, awards, estimate)
            return estimate

        paid = allowance
        estimate = payments(allowance, "carers_allowance")
        if year in (2023, 2024, 2025):
            # Both 2023 qualifying dates preceded the start of CSP.
            if year == 2023:
                support = where(allowance > 0, support, 0)
            paid = allowance + support
            # A transfer can split one award between the two benefits.
            for award in (support, paid):
                estimate = max_(estimate, payments(award, "carer_support_payment"))
        full = (whole_pence(paid) > 0) & (
            full_pence - whole_pence(paid) <= full_pence / 100
        )
        fallback = (paid - 26 * rate >= -HALF_PENNY) * october
        total = where(full, april + october, where(estimate >= 0, estimate, fallback))
        if year >= 2026:
            # SI 2002/1457 art. 4 saved Carer's Allowance only for people who
            # had reached 65 before 28 October 2002 (born by 27 October 1937),
            # and the two benefits aren't paid together.
            kept = ~(support > 0) & (birth_day(person, period) <= 19371027)
            total = total * kept
        return scotland * total
