from policyengine_uk.model_api import *


class uc_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit childcare element"
    definition_period = YEAR
    unit = GBP
    defined_for = "uc_childcare_element_claimed"
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/34"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.childcare
        person = benunit.members
        eligible = person("is_eligible_for_uc_childcare_costs", period)
        # Charges entered on a claimant or partner represent family childcare.
        family_charges = person("is_uc_claimant", period)
        eligible_childcare_expenses = benunit.sum(
            where(eligible | family_charges, person("childcare_expenses", period), 0)
        )
        covered_expenses = eligible_childcare_expenses * p.coverage_rate
        max_childcare = benunit("uc_maximum_childcare_element_amount", period)
        return min_(max_childcare, covered_expenses)
