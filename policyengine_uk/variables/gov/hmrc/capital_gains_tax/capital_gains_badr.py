from policyengine_uk.model_api import *


class capital_gains_badr(Variable):
    label = "capital gains qualifying for Business Asset Disposal Relief"
    documentation = (
        "Combined gains qualifying for Business Asset Disposal Relief or "
        "Investors' Relief before any behavioural response. Include these gains "
        "in the capital_gains total. Set capital_gains_investors_relief_share "
        "to the share that qualifies for Investors' Relief. "
        "capital_gains_tax applies each lifetime limit to its share of the "
        "year's gains as if the taxpayer had made no earlier claims."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = FLOW
    reference = "Taxation of Chargeable Gains Act 1992 Part 5 Ch. 3, s. 169N"
    uprating = "gov.economic_assumptions.indices.capital_gains"
