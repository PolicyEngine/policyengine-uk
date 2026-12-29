from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    set_assessment_input,
)


class uc_reclaim_earnings(Variable):
    value_type = float
    default_value = -1
    unit = GBP
    entity = BenUnit
    definition_period = MONTH
    set_input = set_assessment_input
    label = "Actual Universal Credit earnings in the reclaim history"
    documentation = (
        "Net earned income for this assessment period before any work "
        "allowance, surplus or minimum income floor. Supply pounds and pence "
        "for each month, including explicit zeros. Negative means unknown."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/54A/2022-07-01"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Large one-off bonuses can lose pennies in float32.
        self.dtype = np.float64

    def formula(benunit, period, parameters):
        # A missing assessment cannot inherit an earlier month's amount.
        return -1
