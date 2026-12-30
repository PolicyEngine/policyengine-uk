from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import worker_days
from policyengine_uk.variables.gov.dwp._tax_credit_rates import element_for_year


class WTC_basic_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Working Tax Credit basic element"
    definition_period = YEAR
    reference = "Tax Credits Act 2002 s. 11"
    unit = GBP
    defined_for = "is_WTC_eligible"

    def formula(benunit, period, parameters):
        WTC = parameters(period).gov.dwp.tax_credits.working_tax_credit
        return element_for_year(
            WTC.elements.basic, period, worker_days(benunit, period, parameters)
        )
