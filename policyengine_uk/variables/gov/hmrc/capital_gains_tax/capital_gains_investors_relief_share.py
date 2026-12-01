from policyengine_uk.model_api import *


class capital_gains_investors_relief_share(Variable):
    label = "Investors' Relief share of qualifying capital gains"
    documentation = (
        "Share of the combined capital_gains_badr input that qualifies for "
        "Investors' Relief in the tax year. An omitted share treats all combined "
        "qualifying gains as BADR. Existing Investors' Relief inputs must supply "
        "1 for Investors' Relief only or the actual proportion for mixed gains. "
        "From 2027–28, omission applies the forecast £500,000 BADR limit."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "/1"
    reference = "Taxation of Chargeable Gains Act 1992 ss. 169N and 169VK"
