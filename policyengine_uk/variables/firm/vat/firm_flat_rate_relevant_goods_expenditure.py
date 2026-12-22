from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_relevant_goods_expenditure(Variable):
    label = "Spending on relevant goods for the VAT limited cost trader test"
    documentation = (
        "The firm's spending in the year on relevant goods, including VAT: "
        "goods used only for the business, leaving out vehicles, vehicle "
        "parts and fuel (except for a transport business with its own "
        "vehicle), food and drink for the trader or staff, capital "
        "expenditure goods, goods for resale, leasing or hire (unless that "
        "is the main business) and promotional items, gifts and donations "
        "(reg 55A(4)(a)). Services do not count. Used only when "
        "firm_flat_rate_relevant_goods_supplied is true."
    )
    entity = Firm
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55A",
        "https://www.gov.uk/guidance/flat-rate-scheme-for-small-businesses-vat-notice-733--2",
    )
