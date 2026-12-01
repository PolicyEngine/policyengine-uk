from policyengine_uk.model_api import *


class capital_gains_badr(Variable):
    label = "capital gains qualifying for Business Asset Disposal Relief"
    documentation = (
        "Combined gains qualifying for Business Asset Disposal Relief or "
        "Investors' Relief before any behavioural response. Include these gains "
        "in the capital_gains total. Set capital_gains_investors_relief_share "
        "to the share that qualifies for Investors' Relief. "
        "An omitted share treats all combined qualifying gains as BADR. "
        "Existing Investors' Relief inputs must supply 1 for Investors' Relief "
        "only or the actual proportion for mixed gains. From 2027–28, omission "
        "applies the forecast £500,000 BADR limit."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = FLOW
    reference = "Taxation of Chargeable Gains Act 1992 Part 5 Ch. 3, s. 169N"
    uprating = "gov.economic_assumptions.indices.capital_gains"
