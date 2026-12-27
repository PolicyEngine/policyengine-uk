from policyengine_uk.model_api import *


class firm_fit_legacy_export_rate(Variable):
    value_type = bool
    entity = Firm
    label = "Feed-in Tariff installation is on the legacy export tariff"
    documentation = (
        "True when the installation's eligibility date is before 1 August "
        "2012 (solar PV) or 1 December 2012 (other technologies), so its "
        "export is paid at the legacy export tariff rather than the "
        "standard one. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
