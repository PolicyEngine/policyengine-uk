from policyengine_uk.model_api import *


class firm_rhi_installation_capacity_kwth(Variable):
    value_type = float
    entity = Firm
    label = "Installation capacity of non-domestic RHI installations (kWth)"
    documentation = (
        "Total installed peak heat output capacity, in kWth, of the firm's "
        "tiered non-domestic RHI installations. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kW"
