from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_other_innovation_industry_grants_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Other innovation, industry and digital network grants received"
    documentation = (
        "An amount supplied, not a computed rule: innovation, industry, "
        "skills and digital network grants the firm received in the year that "
        "have no variable of their own. They include Innovate UK grants other "
        "than the Farming Innovation Programme, Knowledge Transfer "
        "Partnerships (entered by the partner whose costs the grant pays, not "
        "the company that contributes), DRIVE35, the Aerospace Technology "
        "Institute Programme, UK SHORE, the Life Sciences Innovative "
        "Manufacturing Fund, Catapult core funding, Made Smarter Adoption, "
        "Project Gigabit, broadband vouchers (closing; paid to the supplier), "
        "the Shared Rural Network, Regional Selective Assistance, Invest "
        "Northern Ireland and Scottish Enterprise assistance not named in "
        "another input, the Welsh Economy Futures Fund, the Welsh Flexible "
        "Skills Programme (terms seen for 2025-26), and Horizon Europe "
        "grants, which the European Commission pays. Leave out "
        "firm_research_block_grant_receipt. Each award is set case by case, "
        "so the firm enters the total it was paid. Enter a grant once, in the "
        "input for its purpose; where two fit, use the input that names the "
        "scheme; if none does, the paying department decides. Leave out "
        "loans, guarantees, share purchases and help in kind. It is not "
        "netted off any tax. A revenue grant or payment is taxable income and "
        "is already inside the profit the firm supplies "
        "(firm_taxable_trading_profit), so do not add it there again. "
        "Spending met by a public grant does not count for capital allowances "
        "(Capital Allowances Act 2001 s.532(1)), so leave it out of the "
        "spending inputs that firm_capital_allowances is computed from; the "
        "model does not adjust them. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.investni.com/media-centre/news/invest-ni-support-secures-ps764m-investment-highest-over-decade",
        "https://media.service.gov.wales/news/40-000-jobs-supported-by-gbp-600m-this-government-term",
        "https://www.gov.uk/business-finance-support/horizon-europe-funding",
    ]
