from policyengine_uk.model_api import *


class firm_fit_export_kwh(Variable):
    value_type = float
    entity = Firm
    label = "Electricity exported or deemed exported under Feed-in Tariffs (kWh)"
    documentation = (
        "kWh the firm exported, or was deemed to export, from Feed-in Tariff "
        "installations in the year, paid at the export tariff. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kWh"
