from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_other_energy_climate_grants_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Other energy and climate grants received"
    documentation = (
        "An amount supplied, not a computed rule: energy and climate grants "
        "the firm received in the year that have no variable of their own. "
        "They include the Heat Network Efficiency Scheme, Green Heat Network "
        "Fund, Heat Pump Investment Accelerator Competition, Industrial "
        "Energy Transformation Fund, Great British Energy Supply Chain Fund, "
        "Ceramics Industry Support Scheme (which opens in February 2027), "
        "Advanced Fuels Fund and Low Carbon Fuels Fund, Invest Northern "
        "Ireland's Energy Efficiency Capital Grant and Scottish offshore wind "
        "supply chain grants. Leave out firm_boiler_upgrade_scheme_receipt, "
        "firm_business_energy_scotland_cashback_receipt, "
        "firm_eii_indirect_cost_compensation_receipt, "
        "firm_non_domestic_rhi_receipt and firm_ni_non_domestic_rhi_receipt. "
        "Each award is set case by case, so the firm enters the total it was "
        "paid. Enter a grant once, in the input for its purpose; where two "
        "fit, the paying department decides. Leave out loans, guarantees, "
        "share purchases and help in kind. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/industrial-energy-transformation-fund-ietf-competition-winners/ietf-phase-3-spring-2024-competition-winners"
