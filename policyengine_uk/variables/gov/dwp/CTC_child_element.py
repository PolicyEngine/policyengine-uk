from policyengine_uk.model_api import *
from policyengine_uk.utils.parameters import tax_credit_parameter_instant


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
        child_tax_credit = parameters(
            tax_credit_parameter_instant(period)
        ).gov.dwp.tax_credits.child_tax_credit
        children = benunit.sum(person("is_CTC_child_element_included", period))
        return child_tax_credit.elements.child_element * children
