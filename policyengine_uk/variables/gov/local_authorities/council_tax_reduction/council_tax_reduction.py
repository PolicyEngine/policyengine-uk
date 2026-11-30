from policyengine_uk.model_api import *


class council_tax_reduction(Variable):
    value_type = float
    entity = Household
    label = "Council Tax Reduction"
    documentation = (
        "The household's annual Council Tax Reduction. The model adds each "
        "benefit unit's council_tax_benefit once. That variable selects the "
        "simulated or reported reduction."
    )
    definition_period = YEAR
    unit = GBP

    def formula(household, period, parameters):
        person = household.members
        return household.sum(
            person.benunit("council_tax_benefit", period)
            * person("is_benunit_head", period)
        )
