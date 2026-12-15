from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    is_reclaim_month,
    pence,
    tapered,
)


class uc_first_reclaim_surplus(Variable):
    value_type = float
    unit = GBP
    entity = BenUnit
    definition_period = MONTH
    defined_for = "uc_first_reclaim_supported"
    label = "Surplus earnings counting towards the first Universal Credit reclaim"
    documentation = (
        "For a supported first reclaim only, the excess from the preceding "
        "assessment period. No subsequent surplus calculation. Read one "
        "month at a time: a year's sum is not an award."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/54A/2022-07-01",
        "https://www.legislation.gov.uk/uksi/2015/345/regulation/5",
    )

    def formula(benunit, period, parameters):
        if not is_reclaim_month(period):
            return benunit.empty_array()
        previous = period.offset(-1)
        maximum = pence(benunit("uc_reclaim_maximum_amount", previous))
        allowance = pence(benunit("uc_reclaim_work_allowance", previous))
        earnings = pence(benunit("uc_reclaim_earnings", previous))
        # U = 0 in this scope. Reg. 54A(6) uses the old assessment's facts,
        # while SI 2015/345 reg. 5 keys the disregard to the new claim.
        rate = parameters(previous).gov.dwp.universal_credit.means_test.reduction_rate
        if rate <= 0:
            # Earnings never end an award, so no nil threshold exists.
            return benunit.empty_array()
        nil = tapered(maximum, rate, inverse=True) + allowance
        p = parameters(period).gov.dwp.universal_credit.means_test
        excess = max_(earnings - nil - round(p.surplus_earnings_disregard * 100), 0)
        stage = benunit("uc_reclaim_stage", period)
        return where(stage == stage.possible_values.FIRST_RECLAIM, excess / 100, 0)

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        self.dtype = np.float64
