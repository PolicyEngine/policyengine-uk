from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_other_farming_fishing_grants_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Other farming, woodland, peatland, food and fishing grants received"
    documentation = (
        "An amount supplied, not a computed rule: grants for farming, "
        "woodland, peatland, food processing and fishing that the firm "
        "received in the year and that have no variable of their own. In "
        "England they include Landscape Recovery, Farming in Protected "
        "Landscapes, Water Management grants, slurry infrastructure and "
        "laying hen housing grants, the Farming Innovation Programme, "
        "peatland grants, the Fisheries and Seafood Scheme, and fruit and "
        "vegetable aid for producer organisations, which closed on 31 "
        "December 2025. In Scotland: the Future Farming Investment Scheme, "
        "Agritourism Investment Scheme, Marine Fund Scotland, Peatland ACTION "
        "and the Food and Drink Processing Scheme. In Wales: the woodland "
        "creation grants, the Marine and Fisheries Scheme, the Food Business "
        "Accelerator and the Agricultural Diversification and Horticulture "
        "Scheme. In Northern Ireland: the Horticulture Pilot and the Marine "
        "Environment and Fisheries Fund. Leave out every farm, woodland, "
        "fruit and vegetable, and animal disease payment that has its own "
        "firm_*_receipt variable, such as firm_sfi_receipt, "
        "firm_capital_grants_receipt, "
        "firm_england_woodland_creation_offer_receipt, "
        "firm_farming_equipment_and_technology_fund_receipt, "
        "firm_welsh_sfs_optional_collaborative_receipt or "
        "firm_scotland_agri_environment_climate_receipt. Each award is set "
        "case by case, so the firm enters the total it was paid. Enter a "
        "grant once, in the input for its purpose; where two fit, the input "
        "that names the scheme; if none does, the paying department decides. "
        "Leave out loans, guarantees, share purchases and help in kind. It is "
        "not netted off any tax. A revenue grant or payment is taxable income "
        "and is already inside the profit the firm supplies "
        "(firm_taxable_trading_profit), so do not add it there again. "
        "Spending met by a public grant does not count for capital allowances "
        "(Capital Allowances Act 2001 s.532(1)); firm_capital_allowances is "
        "supplied, so the model does not adjust it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/farming-annual-report-2025-to-2026/farming-annual-report-2025-to-2026-html-version",
        "https://www.gov.uk/guidance/funding-for-farmers-in-protected-landscapes",
        "https://www.gov.uk/government/collections/farming-investment-fund-fif",
    ]
