from policyengine_uk.model_api import *


class firm_ggss_biomethane_injected_mwh(Variable):
    value_type = float
    entity = Firm
    label = "Biomethane injected under the Green Gas Support Scheme"
    documentation = (
        "Eligible biomethane, in MWh, that the firm's plant injected into the "
        "gas grid in the year under the Green Gas Support Scheme, within its "
        "15-year tariff lifetime. Read by "
        "firm_green_gas_support_scheme_receipt with "
        "firm_ggss_tariff_guarantee_cohort. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "MWh"
    reference = (
        "https://www.gov.uk/government/publications/green-gas-support-scheme-ggss"
    )
