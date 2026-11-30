from policyengine_uk.model_api import *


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
        return reduction - where((WTC_amount > 0) & (CTC_amount > 0), gap, 0)
