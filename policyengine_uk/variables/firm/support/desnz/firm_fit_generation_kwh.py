from policyengine_uk.model_api import *


class firm_fit_generation_kwh(Variable):
    value_type = float
    entity = Firm
    label = "Electricity generated under Feed-in Tariff accreditation (kWh)"
    documentation = (
        "kWh the firm generated in the year from installations accredited "
        "under the Feed-in Tariffs scheme, as metered for generation "
        "payments. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kWh"
