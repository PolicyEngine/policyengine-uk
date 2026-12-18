from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_capital_goods_input_vat(Variable):
    label = "Input VAT on capital goods claimed under the VAT flat rate scheme"
    documentation = (
        "Input VAT on the firm's single purchases of capital expenditure "
        "goods worth more than £2,000 including VAT, which a flat rate "
        "trader claims outside the flat rate (reg 55E; VAT Notice 733 "
        "sections 15.1 to 15.3). Supply only qualifying purchases: the "
        "model has no data on single purchases. It is part of "
        "firm_input_vat. Negative values are read as 0."
    )
    entity = Firm
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55E",
        "https://www.gov.uk/guidance/flat-rate-scheme-for-small-businesses-vat-notice-733--2",
    )
