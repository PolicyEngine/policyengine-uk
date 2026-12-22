from policyengine_uk.model_api import *


class firm_rhi_long_initial_heat_hours(Variable):
    value_type = bool
    entity = Firm
    label = "Non-domestic RHI installation uses the 3,066-hour initial heat"
    documentation = (
        "True for solid biomass under 1 MWth with a tariff start date on or "
        "after 20 September 2017, or solid biomass of 1 MWth or more with a "
        "tariff start date on or after 14 December 2016, whose initial heat "
        "is 3,066 hours at capacity. False for the 1,314 hours of ground "
        "source heat pumps and older small biomass. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
