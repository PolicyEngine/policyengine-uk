from policyengine_uk.model_api import *


class uc_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit childcare element"
    definition_period = YEAR
    unit = GBP
    defined_for = "uc_childcare_element_claimed"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.childcare
        expenses = max_(benunit.members("childcare_expenses", period), 0)
        covered_expenses = benunit.sum(expenses) * p.coverage_rate
        max_childcare = benunit("uc_maximum_childcare_element_amount", period)
        return min_(max_childcare, covered_expenses)
