from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence, whole_pence
from policyengine_uk.variables.gov.dwp._tax_credit_rates import (
    rounded_down,
    rounded_up,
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
        return pence / 100
