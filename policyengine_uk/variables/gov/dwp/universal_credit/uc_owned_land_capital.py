from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import exact_amount, secured_capital


class uc_owned_land_capital(Variable):
    value_type = float
    entity = Household
    label = "Universal Credit net directly owned land capital"
    documentation = (
        "Under regulations 46 and 49 of the Universal Credit Regulations 2013 "
        "and their Northern Ireland equivalents, count eligible UK land at "
        "market value less sale expenses and secured debt, floored at zero. "
        "The input must exclude land disregarded under Schedule 10, unless "
        "uc_reported_capital gives the family's whole capital."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/46",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/49",
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK

    def formula(household, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test.capital
        rate = getattr(p, "property_sale_cost_rate", p.sale_expenses.rate)
        market_value = exact_amount(household("owned_land", period))
        debt = household("owned_land_secured_debt", period)
        return secured_capital(max_(0, market_value), rate, debt, p.round_down)
