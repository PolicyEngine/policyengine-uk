from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_other_culture_media_sport_grants_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Other culture, media and sport grants received"
    documentation = (
        "An amount supplied, not a computed rule: culture, media and sport "
        "grants the firm received in the year that have no variable of their "
        "own. They include Arts Council England grants, the Creative "
        "Foundations Fund, the UK Global Screen Fund, the Local News Fund and "
        "grassroots sports facilities grants. Each award is set case by case, "
        "so the firm enters the total it was paid. Enter a grant once, in the "
        "input for its purpose; where two fit, the input that names the "
        "scheme; if none does, the paying department decides. Leave out "
        "loans, guarantees, share purchases and help in kind. It is not "
        "netted off any tax. A revenue grant or payment is taxable income and "
        "is already inside the profit the firm supplies "
        "(firm_taxable_trading_profit), so do not add it there again. For a "
        "charity or other body not taxed on the grant, nothing is in taxable "
        "profit. Spending met by a public grant does not count for capital "
        "allowances (Capital Allowances Act 2001 s.532(1)); "
        "firm_capital_allowances is supplied, so the model does not adjust "
        "it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.artscouncil.org.uk/our-strategy/delivery-plan-update-202627",
        "https://www.bfi.org.uk/news/latest-uk-global-screen-fund-international-business-development-awards-may-2026",
        "https://www.gov.uk/government/news/new-and-upgraded-grassroots-sport-facilities-to-get-the-uk-active",
    ]
