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
        "Fund, Industrial Energy Transformation Fund, Advanced Fuels Fund, "
        "Invest Northern Ireland's Energy Efficiency Capital Grant and "
        "Scottish offshore wind supply chain grants. Leave out "
        "firm_boiler_upgrade_scheme_receipt, "
        "firm_business_energy_scotland_cashback_receipt, "
        "firm_eii_indirect_cost_compensation_receipt, "
        "firm_non_domestic_rhi_receipt and firm_ni_non_domestic_rhi_receipt. "
        "Each award is set case by case, so the firm enters the total it was "
        "paid. Enter a grant once, in the input for its purpose; where two "
        "fit, use the input that names the scheme; if none does, the paying "
        "department decides. Leave out loans, guarantees, share purchases and "
        "help in kind. It is not netted off any tax. A revenue grant or "
        "payment is taxable income and is already inside the profit the firm "
        "supplies (firm_taxable_trading_profit), so do not add it there "
        "again. Spending met by a public grant does not count for capital "
        "allowances (Capital Allowances Act 2001 s.532(1)), so leave it out "
        "of the spending inputs that firm_capital_allowances is computed "
        "from; the model does not adjust them. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/heat-network-efficiency-scheme-hnes",
        "https://www.gov.uk/government/publications/green-heat-network-fund-ghnf",
        "https://www.gov.uk/government/publications/industrial-energy-transformation-fund-ietf-competition-winners/ietf-phase-3-spring-2024-competition-winners",
        "https://www.gov.uk/government/publications/advanced-fuels-fund-competition-winners/advanced-fuels-fund-aff-competition-winners",
        "https://www.investni.com/support-for-business/reduce-waste-and-save-energy/energy-efficiency-capital-grant",
        "https://www.hie.co.uk/news-and-blogs/news/2026/march/23/6m-approved-for-offshore-wind-sites-in-highland-and-lewis/",
    ]
