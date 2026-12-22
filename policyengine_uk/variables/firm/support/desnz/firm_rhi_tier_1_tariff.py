from policyengine_uk.model_api import *


class firm_rhi_tier_1_tariff(Variable):
    value_type = float
    entity = Firm
    label = "Non-domestic RHI tier 1 tariff for the year (£ per kWh)"
    documentation = (
        "The tier 1 tariff, in pounds per kWh, that Ofgem's table for the "
        "year gives the firm's installation, by technology, size and date "
        "of accreditation, after indexation. The firm supplies it: the model "
        "does not look it up in the table. An untiered installation supplies "
        "its single tariff here and a tier 2 tariff of 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
