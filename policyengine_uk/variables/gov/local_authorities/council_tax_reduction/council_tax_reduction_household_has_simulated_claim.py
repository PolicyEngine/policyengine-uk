from policyengine_uk.model_api import *


class council_tax_reduction_household_has_simulated_claim(Variable):
    value_type = bool
    entity = Household
    label = "A Council Tax Reduction claim in the household is simulated"
    documentation = (
        "Whether any family claiming Council Tax Reduction for the household "
        "falls under a scheme the model simulates in the current simulation. "
        "Council Tax Benefit source selection in a reform comparison can use "
        "baseline scheme coverage instead. It uses an explicitly supplied "
        "household value in either case."
    )
    definition_period = YEAR

    def formula(household, period, parameters):
        person = household.members
        claimant = person.benunit("council_tax_reduction_claimant_benunit", period)
        supported = person.benunit("council_tax_reduction_scheme_supported", period)
        return household.any(claimant & supported)
