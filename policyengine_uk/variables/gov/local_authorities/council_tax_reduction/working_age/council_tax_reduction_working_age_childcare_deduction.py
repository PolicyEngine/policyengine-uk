from datetime import date

import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
    working_age_child,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)


_RATE_SCALE = 1_000_000
# Bound 2 * numerator + denominator for a £1m annual element and 100% coverage.
assert (2 * 100_000_000 + WEEKS_IN_YEAR) * _RATE_SCALE <= np.iinfo(np.int64).max


def _weekly_uc_charges(element, expense_pence, uc_rate, ctr_rate, maximum=None):
    """Gross up the annual UC element and round weekly charges (reg 78(3))."""
    uc_millionths = round(uc_rate * _RATE_SCALE)
    ctr_millionths = round(ctr_rate * _RATE_SCALE)
    covered = expense_pence * uc_millionths
    # Compare at Core's storage precision. Storing each person's expenses
    # before calculating UC can move the stored element by one float32 step.
    candidate = (covered / (100 * _RATE_SCALE)).astype(np.float32)
    with np.errstate(under="ignore"):
        near_expenses = np.abs(element - candidate) <= np.spacing(np.abs(candidate))
    # Covered expenses that exceed the maximum in exact pence give the capped
    # award, even where the two lie within one float32 step.
    from_expenses = near_expenses
    if maximum is not None:
        maximum_pence = np.round(np.asarray(maximum, dtype=np.float64) * 100)
        from_expenses = from_expenses & (
            covered <= maximum_pence.astype(np.int64) * _RATE_SCALE
        )

    # Keep fractional pence for expense-derived awards. Capped or supplied
    # awards are whole pence. Round the weekly fraction half up only once.
    award_pence = np.round(element.astype(np.float64) * 100).astype(np.int64)
    numerator = where(from_expenses, covered, award_pence * _RATE_SCALE)
    denominator = ctr_millionths * WEEKS_IN_YEAR
    weekly_pence = (2 * numerator + denominator) // (2 * denominator)
    return weekly_pence / 100


def _uc_deduction(weekly_charges, weekly_cap, year):
    """Spread costs uniformly over Scotland's financial year (SSI 2021/249 reg 2)."""
    start = date(year, 4, 1)
    end = date(year + 1, 4, 1)
    duration = end - start
    deduction = 0
    # Core stores changes newest first. Cap each interval before weighting.
    for rate in weekly_cap.values_list:
        if rate.instant_str >= end.isoformat():
            continue
        # Core uses 0000-01-01 for an open start. Clamp it before parsing.
        first = date.fromisoformat(max(start.isoformat(), rate.instant_str))
        share = (end - first) / duration
        deduction += min_(weekly_charges, rate.value) * share
        if first == start:
            break
        end = first
    return deduction * WEEKS_IN_YEAR


class council_tax_reduction_working_age_childcare_deduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction childcare charges deduction"
    documentation = (
        "Annual relevant childcare charges deducted from a working-age "
        "applicant's income in Scotland or Wales. Without Universal Credit, "
        "the formula deducts the charges, up to a weekly maximum, where a "
        "lone parent, or both members of a couple, work 16 hours or more a "
        "week (remunerative work). Wales deducts "
        "them from earnings after the earnings disregards (never below zero); "
        "Scotland deducts them from earnings plus unearned income "
        "(council_tax_reduction_working_age_applicable_income). A Scottish "
        "applicant with Universal Credit deducts the Universal Credit "
        "childcare costs element grossed up to the full cost. The calculation "
        "rounds weekly charges to the nearest penny, halves up, before "
        "applying each weekly cap. The deduction cannot be negative. "
        "A Welsh applicant with Universal Credit uses the Secretary of "
        "State's income figure, which has no childcare deduction. Each cap "
        "depends on how many children in the family have relevant childcare "
        "charges paid in respect of them: the formula counts the children "
        "with positive childcare_expenses, and takes the two-or-more-children "
        "cap only where at least two of them have charges. Where the family's "
        "charges sit on an adult rather than on any child, the formula still "
        "deducts them, at the one-child cap. The formula does not model the "
        "incapacity, hospital and "
        "prison cases for couples."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/38",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/42",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/77",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/78",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/20",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/21",
    )

    def formula(benunit, period, parameters):
        gov = parameters(period).gov
        scot = gov.local_authorities.scotland.council_tax_reduction.working_age
        wales = gov.local_authorities.wales.council_tax_reduction.working_age
        scotland = is_scotland_scheme(benunit.household("country", period))
        person = benunit.members
        claimant_or_partner = working_age_applicant_or_partner(person, period)
        child = working_age_child(person, period)
        children = benunit.sum(child)
        # Each cap depends on the children "in respect of whom relevant
        # childcare charges are paid" (WSI 2013/3029 Sch 6 para 20(3); SSI
        # 2021/249 regs 38(4) and 42(4)), not on all the family's children.
        # Charges entered on an adult count towards the deduction at the
        # one-child cap.
        expenses = max_(person("childcare_expenses", period), 0)
        children_with_charges = benunit.sum(child & (expenses > 0))
        two_or_more = children_with_charges >= 2
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        # Without Universal Credit: charges paid, capped, where the lone parent
        # or both members of the couple are in remunerative work.
        hours_threshold = where(
            scotland,
            scot.earnings_disregard.remunerative_work_hours,
            wales.earnings_disregard.remunerative_work_hours,
        )
        in_work = person("weekly_hours", period) >= benunit.project(hours_threshold)
        all_claimants_in_work = benunit.sum(claimant_or_partner & ~in_work) == 0
        charges = benunit.sum(expenses)
        weekly_cap = where(
            scotland,
            where(
                two_or_more,
                scot.childcare.maximum_two_or_more_children,
                scot.childcare.maximum_one_child,
            ),
            where(
                two_or_more,
                wales.childcare.maximum_two_or_more_children,
                wales.childcare.maximum_one_child,
            ),
        )
        legacy = where(
            (children > 0) & all_claimants_in_work,
            min_(charges, weekly_cap * WEEKS_IN_YEAR),
            0,
        )
        expense_pence = benunit.sum(np.round(expenses.astype(np.float64) * 100))
        weekly_uc_charges = _weekly_uc_charges(
            benunit("uc_childcare_element", period),
            expense_pence.astype(np.int64),
            gov.dwp.universal_credit.elements.childcare.coverage_rate,
            scot.childcare.universal_credit_costs_covered,
            maximum=benunit("uc_maximum_childcare_element_amount", period),
        )
        ctr = parameters.gov.local_authorities.scotland.council_tax_reduction
        caps = ctr.working_age.childcare
        year = period.start.year
        scotland_uc = where(
            two_or_more,
            _uc_deduction(
                weekly_uc_charges,
                caps.universal_credit_maximum_two_or_more_children,
                year,
            ),
            _uc_deduction(
                weekly_uc_charges, caps.universal_credit_maximum_one_child, year
            ),
        )
        deduction = where(
            has_universal_credit,
            where(scotland, scotland_uc, 0),
            legacy,
        )
        return max_(deduction, 0)
