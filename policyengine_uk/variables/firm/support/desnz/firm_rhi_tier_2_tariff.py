from policyengine_uk.model_api import *


class firm_rhi_tier_2_tariff(Variable):
    value_type = float
    entity = Firm
    label = "Non-domestic RHI tier 2 tariff for the year (£ per kWh)"
    documentation = (
        "The tier 2 tariff, in pounds per kWh, for heat above the initial "
        "heat, from Ofgem's table for the year. 0 for an untiered "
        "installation, whose heat is then all paid at the tier 1 tariff. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
