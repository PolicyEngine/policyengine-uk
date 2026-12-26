from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    set_assessment_input,
)


class uc_reclaim_unearned_income(Variable):
    value_type = float
    default_value = -1
    unit = GBP
    entity = BenUnit
    definition_period = MONTH
    set_input = set_assessment_input
    label = "Universal Credit unearned income in the reclaim history"
    documentation = (
        "Countable unearned income for this assessment period. Supply zero "
        "explicitly when there is none. Negative means unknown."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22/2022-07-01",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/54A/2022-07-01",
    )

    def formula(benunit, period, parameters):
        # Do not carry another month's zero into a missing assessment.
        return -1
