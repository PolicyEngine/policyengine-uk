from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    set_assessment_input,
)


class uc_reclaim_maximum_amount(Variable):
    value_type = float
    default_value = -1
    unit = GBP
    entity = BenUnit
    definition_period = MONTH
    set_input = set_assessment_input
    label = "Maximum Universal Credit amount in the reclaim history"
    documentation = (
        "Maximum award before the income test for this assessment period. "
        "Supply pounds and pence for each month. Negative means unknown."
    )
    reference = "https://www.legislation.gov.uk/ukpga/2012/5/section/8"

    def formula(benunit, period, parameters):
        # A missing assessment cannot inherit an earlier month's amount.
        return -1
