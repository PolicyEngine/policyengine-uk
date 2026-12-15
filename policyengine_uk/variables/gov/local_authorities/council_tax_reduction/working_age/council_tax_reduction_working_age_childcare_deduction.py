from datetime import date

import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import round_half_up
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
    working_age_child,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)


def _weekly_uc_charges(element, coverage):
    """Gross up the annual UC element and round weekly charges (reg 78(3))."""
    weekly = element.astype(float) / coverage / WEEKS_IN_YEAR
    # Core stores each person's expenses and the element as float32, which can
    # put an exact half penny below the tie. Storing the expenses lowers the
    # element by less than one spacing, and storing the element by at most half.
    # The spacing at zero is subnormal, which numpy reports as an underflow.
    with np.errstate(under="ignore"):
        spacing = np.spacing(np.abs(element).astype(np.float32))
        tolerance = 1.5 * spacing.astype(float) / coverage / WEEKS_IN_YEAR
    next_penny = np.ceil(weekly * 100) / 100
    return round_half_up(min_(weekly + tolerance, next_penny))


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
        p = parameters(period).gov.local_authorities
        scot = p.scotland.council_tax_reduction.working_age
        wales = p.wales.council_tax_reduction.working_age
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
        expenses = person("childcare_expenses", period)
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
        weekly_uc_charges = _weekly_uc_charges(
            benunit("uc_childcare_element", period),
            scot.childcare.universal_credit_costs_covered,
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
