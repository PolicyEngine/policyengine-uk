from policyengine_uk.model_api import *


class council_tax_reduction_household_has_simulated_claim(Variable):
    value_type = bool
    entity = Household
    label = (
        "Household has a potential Council Tax Reduction claim in a simulated scheme"
    )
    documentation = (
        "Whether the model identifies at least one potential claimant "
        "family in the household and supports that family's scheme. The flag "
        "can be true regardless of take-up or the amount of any award."
    )
    definition_period = YEAR

    def formula(household, period, parameters):
        person = household.members
        claimant = person.benunit("council_tax_reduction_claimant_benunit", period)
        supported = person.benunit("council_tax_reduction_scheme_supported", period)
        return household.any(claimant & supported)
