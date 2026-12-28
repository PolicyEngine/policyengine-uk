from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_low_carbon_business_model_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Low carbon business model payments received by the firm"
    documentation = (
        "An amount supplied, not a computed rule: payments the firm received "
        "in the year from the Low Carbon Contracts Company under a low carbon "
        "support model that is funded by a levy on energy suppliers, other "
        "than Contracts for Difference. It now holds one: the nuclear "
        "regulated asset base payments to Sizewell C, funded by a levy which "
        "was collected from suppliers in 2025-26 (DESNZ annual report and "
        "accounts 2025 to 2026, note 5.1). The suppliers' side is "
        "firm_nuclear_rab_supplier_obligation_borne. The amount follows from "
        "the project's own licence, so the firm supplies it. Leave out "
        "firm_contracts_for_difference_receipt and "
        "firm_capacity_market_receipt. Leave out hydrogen contracts too: the "
        "government funds them directly, not by a levy, and if one is paid, "
        "it is Exchequer support and goes in "
        "firm_other_energy_climate_grants_receipt. Not netted off any tax. A "
        "revenue grant or payment is taxable income and is already inside the "
        "profit the firm supplies (firm_taxable_trading_profit), so do not "
        "add it there again. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/desnz-annual-report-and-accounts-2025-to-2026/financial-statements",
        "https://www.gov.uk/government/publications/hydrogen-policy-update-december-2026/backing-uk-industry-a-focused-approach-to-hydrogen",
    ]
