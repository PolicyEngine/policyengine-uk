from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import worker_days
from policyengine_uk.variables.gov.dwp._tax_credit_rates import element_for_year


class WTC_couple_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Working Tax Credit couple element"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2002/2005/regulation/11"
    unit = GBP
    defined_for = "is_WTC_eligible"

    def formula(benunit, period, parameters):
        WTC = parameters(period).gov.dwp.tax_credits.working_tax_credit
        relation_type = benunit("relation_type", period)
        relations = relation_type.possible_values
        return (relation_type == relations.COUPLE) * element_for_year(
            WTC.elements.couple, period, worker_days(benunit, period, parameters)
        )
