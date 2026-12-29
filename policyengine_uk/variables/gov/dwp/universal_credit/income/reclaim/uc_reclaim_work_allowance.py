from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    set_assessment_input,
)


class uc_reclaim_work_allowance(Variable):
    value_type = float
    default_value = -1
    unit = GBP
    entity = BenUnit
    definition_period = MONTH
    set_input = set_assessment_input
    label = "Universal Credit work allowance in the reclaim history"
    documentation = (
        "Work allowance for this assessment period. Supply pounds and pence "
        "for each month, including explicit zeros. Negative means unknown."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/22/2022-07-01"

    def formula(benunit, period, parameters):
        # A missing assessment cannot inherit an earlier month's amount.
        return -1
