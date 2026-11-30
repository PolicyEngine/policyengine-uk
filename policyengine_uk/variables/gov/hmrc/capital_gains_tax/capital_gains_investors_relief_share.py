from policyengine_uk.model_api import *


class capital_gains_investors_relief_share(Variable):
    label = "Investors' Relief share of qualifying capital gains"
    documentation = (
        "Share of the combined capital_gains_badr input that qualifies for "
        "Investors' Relief in the tax year. Enter 1 for Investors' Relief only "
        "and 0 for Business Asset Disposal Relief only. The calculation "
        "defaults to 0 and applies the separate lifetime limits to the two "
        "shares of the qualifying gains."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "/1"
    reference = "Taxation of Chargeable Gains Act 1992 ss. 169N and 169VK"
