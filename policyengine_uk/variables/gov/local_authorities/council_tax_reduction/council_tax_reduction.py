from policyengine_uk.model_api import *


class council_tax_reduction(Variable):
    value_type = float
    entity = Household
    label = "Council Tax Reduction"
    documentation = (
        "The annual sum of the household's benefit-unit reductions. Each "
        "benefit unit contributes its council_tax_benefit amount, which uses "
        "a simulated award or the retained reported amount."
    )
    definition_period = YEAR
    unit = GBP

    def formula(household, period, parameters):
        person = household.members
        return household.sum(
            person.benunit("council_tax_benefit", period)
            * person("is_benunit_head", period)
        )
