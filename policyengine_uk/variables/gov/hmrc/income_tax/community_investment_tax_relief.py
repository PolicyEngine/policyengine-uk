from policyengine_uk.model_api import *


class community_investment_tax_relief(Variable):
    value_type = float
    entity = Person
    label = "Community investment tax relief included in other tax credits"
    documentation = (
        "The part of other_tax_credits attributable to community investment "
        "tax relief. Include it in the total as well. This breakdown lets "
        "the low earner's pension payment comparison exclude only that part."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/193A"
