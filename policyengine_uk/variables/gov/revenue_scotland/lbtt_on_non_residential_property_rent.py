from policyengine_uk.model_api import *


class lbtt_on_non_residential_property_rent(Variable):
    label = "LBTT on non-residential property"
    documentation = (
        "LBTT on the rent of a non-residential lease granted this year: the "
        "bands apply once, to the net present value of the rent over the term. "
        "The model does not work out the further returns due every three years, "
        "which change the tax only if the rent or the term has changed."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    defined_for = "lbtt_liable"
    reference = "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/4"

    def formula(household, period, parameters):
        lbtt = parameters(period).gov.revenue_scotland.lbtt
        rent_value = household(
            "new_non_residential_lease_rent_net_present_value", period
        )
        return lbtt.rent.calc(rent_value)
