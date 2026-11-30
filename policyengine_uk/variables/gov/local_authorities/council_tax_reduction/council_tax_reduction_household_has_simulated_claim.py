from policyengine_uk.model_api import *


class council_tax_reduction_household_has_simulated_claim(Variable):
    value_type = bool
    entity = Household
    label = (
        "Household has a liable family under a supported Council Tax Reduction scheme"
    )
    documentation = (
        "Whether any benefit unit can claim for a share of the household's "
        "council tax and falls under a scheme the model simulates. The flag "
        "depends on liability and scheme support, regardless of take-up or "
        "the amount awarded."
    )
    definition_period = YEAR

    def formula(household, period, parameters):
        person = household.members
        claimant = person.benunit("council_tax_reduction_claimant_benunit", period)
        supported = person.benunit("council_tax_reduction_scheme_supported", period)
        return household.any(claimant & supported)
