from policyengine_uk.model_api import *


class firm_rhi_eligible_heat_kwh(Variable):
    value_type = float
    entity = Firm
    label = "Eligible heat from non-domestic RHI installations (kWh)"
    documentation = (
        "kWh of eligible heat the firm's accredited non-domestic Renewable "
        "Heat Incentive installations in Great Britain generated and used for "
        "eligible purposes in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kWh"
