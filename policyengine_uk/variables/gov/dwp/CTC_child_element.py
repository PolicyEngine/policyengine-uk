from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import (
    child_days,
    child_element_days,
)
from policyengine_uk.variables.gov.dwp._tax_credit_rates import element_for_year


class CTC_child_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Child Tax Credit child element"
    definition_period = YEAR
    reference = "Tax Credits Act 2002 s. 9"
    unit = GBP
    defined_for = "is_CTC_eligible"

    def formula(benunit, period, parameters):
        person = benunit.members
        child_tax_credit = parameters(period).gov.dwp.tax_credits.child_tax_credit
        durations = child_days(person, period, parameters)
        days = child_element_days(benunit, period, parameters, durations)
        return element_for_year(child_tax_credit.elements.child_element, period, days)
