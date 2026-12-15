from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    set_assessment_input,
)


class uc_reclaim_minimum_income_floor(Variable):
    value_type = float
    default_value = -1
    unit = GBP
    entity = BenUnit
    definition_period = MONTH
    set_input = set_assessment_input
    label = "Applicable Universal Credit minimum income floor in the reclaim history"
    documentation = (
        "The minimum income floor applicable to this assessment period, "
        "even if actual earnings exceed it. Supply zero only to confirm "
        "that no floor applies. Negative means unknown."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/62/2022-07-01"

    def formula(benunit, period, parameters):
        # Do not carry another month's zero into a missing assessment.
        return -1
