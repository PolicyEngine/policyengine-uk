from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_other_housing_places_grants_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Other housing, building safety and local growth grants received"
    documentation = (
        "An amount supplied, not a computed rule: housing, building safety "
        "and local growth grants the firm received in the year that have no "
        "variable of their own. They include the Social and Affordable Homes "
        "Programme in England, the Affordable Housing Supply Programme in "
        "Scotland, Social Housing Grant in Wales, the Building Safety Fund "
        "and Cladding Safety Scheme, HS2 community and business funds, and "
        "business grants that councils pay from the UK Shared Prosperity "
        "Fund, the Welsh Local Growth Fund, Investment Zones or flood relief "
        "money. Enter money paid through a council only where the firm is the "
        "grant recipient; a firm that the council pays for work has a sale, "
        "not a grant. Each award is set case by case, so the firm enters the "
        "total it was paid. Enter a grant once, in the input for its purpose; "
        "where two fit, the input that names the scheme; if none does, the "
        "paying department decides. Leave out loans, guarantees, share "
        "purchases and help in kind. It is not netted off any tax. A revenue "
        "grant or payment is taxable income and is already inside the profit "
        "the firm supplies (firm_taxable_trading_profit), so do not add it "
        "there again. For a charity or other body not taxed on the grant, "
        "nothing is in taxable profit. Spending met by a public grant does "
        "not count for capital allowances (Capital Allowances Act 2001 "
        "s.532(1)); firm_capital_allowances is supplied, so the model does "
        "not adjust it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/uk-shared-prosperity-fund-prospectus/uk-shared-prosperity-fund-2025-26-technical-note",
        "https://www.monmouthshire.gov.uk/storm-claudia-business-support/",
    ]
