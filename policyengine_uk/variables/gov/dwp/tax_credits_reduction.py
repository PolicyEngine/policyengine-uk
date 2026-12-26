from calendar import isleap

import numpy as np

from policyengine_uk.model_api import *


def daily_rate_award(benunit, period, tc, income):
    """Full-year award in pence under SI 2002/2008 regs 7 and 8."""
    days = 365 + isleap(period.start.year + 1)
    w = tc.working_tax_credit.elements
    c = tc.child_tax_credit.elements

    def element(name, unit_rate):
        # Round each person's element before adding across the claim.
        if unit_rate == 0:
            return 0
        count = np.rint(benunit(name, period) / unit_rate)
        return count * np.ceil(unit_rate * 100 / days) * days

    wtc = (
        element("WTC_basic_element", w.basic)
        + element("WTC_couple_element", w.couple)
        + element("WTC_lone_parent_element", w.lone_parent)
        + element("WTC_worker_element", w.worker)
        + element("WTC_disabled_element", w.disabled)
        + element("WTC_severely_disabled_element", w.severely_disabled)
        # Childcare is a separate expense-based element, outside Step 1.
        + np.ceil(benunit("WTC_childcare_element", period) * 100)
    )
    ctc = (
        element("CTC_family_element", c.family_element)
        + element("CTC_child_element", c.child_element)
        + element("CTC_disabled_child_element", c.dis_child_element)
        + element("CTC_severely_disabled_child_element", c.severe_dis_child_element)
    )
    test = tc.means_test
    rate = test.income_reduction_rate
    pennies = np.floor(income.astype(float) * 100)
    threshold = np.ceil(test.income_threshold * 100)
    # Step 4 of reg 8: first penny of income at which WTC is exhausted.
    child_threshold = where(
        wtc > 0,
        max_(
            np.ceil(test.income_threshold_CTC_only * 100),
            threshold + np.ceil(wtc.astype(float) / rate),
        ),
        np.ceil(test.income_threshold_CTC_only * 100),
    )

    def tapered(maximum, start):
        return max_(0, maximum - np.floor(max_(0, pennies - start) * rate))

    return tapered(wtc, threshold) + tapered(ctc, child_threshold)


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
        CTC_amount = benunit("CTC_maximum_rate", period)
        WTC_amount = benunit("WTC_maximum_rate", period)
        CTC_only = (CTC_amount > 0) & (WTC_amount == 0)
        threshold = where(
            CTC_only,
            means_test.income_threshold_CTC_only,
            means_test.income_threshold,
        )
        income = benunit("tax_credits_applicable_income", period)
        overage = max_(0, income - threshold)
        rate = means_test.income_reduction_rate
        reduction = overage * rate
        # Reg 8(3) Step 4: CTC starts to taper after WTC runs out or at the
        # CTC-only threshold, whichever comes later.
        ctc_floor = (
            means_test.income_threshold_CTC_only - means_test.income_threshold
        ) * rate
        gap = min_(max_(0, reduction - WTC_amount), max_(0, ctc_floor - WTC_amount))
        reduction -= where((WTC_amount > 0) & (CTC_amount > 0), gap, 0)
        # Preserve the annual convention for payable awards. Before reg 9
        # extinguishes an award, check whether daily rounding saves it.
        tc = parameters(period).gov.dwp.tax_credits
        maximum = WTC_amount + CTC_amount
        below = (maximum > 0) & (maximum - reduction < tc.min_benefit)
        if period.start.year < 2015 or not tc.active or rate <= 0 or not below.any():
            return reduction
        # Only correct losses introduced by the year-to-year comparison.
        # The annual approximation on unchanged assessments is separate.
        changed = income != benunit("tax_credits_current_year_income", period)
        award = daily_rate_award(benunit, period, tc, income)
        return where(
            below & changed & (award >= tc.min_benefit * 100),
            maximum - award / 100,
            reduction,
        )
