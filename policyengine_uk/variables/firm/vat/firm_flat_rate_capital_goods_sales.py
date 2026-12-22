from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_capital_goods_sales(Variable):
    label = "Sales of capital goods whose input VAT was claimed under the VAT flat rate scheme"
    documentation = (
        "The VAT-exclusive price of the firm's sales of capital expenditure "
        "goods on whose purchase it claimed input VAT outside the flat rate "
        "(reg 55E, firm_flat_rate_capital_goods_input_vat). Such a sale is "
        "not a relevant supply (reg 55C(4)): a member of the flat rate scheme "
        "pays VAT on it outside the flat rate, and it is not part of flat rate "
        "turnover, so it is also left out of the leaving test (reg 55M(3)). "
        "VAT on it is taken at the standard rate here, under the flat rate "
        "scheme or normal accounting (firm_vat_on_capital_goods_sales). "
        "Always supply it apart from firm_standard_rated_supplies, not as "
        "part of them. Defaults to 0; negative values are read as 0."
    )
    entity = Firm
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55C",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55M",
        "https://www.gov.uk/guidance/flat-rate-scheme-for-small-businesses-vat-notice-733--2#section15",
    )
