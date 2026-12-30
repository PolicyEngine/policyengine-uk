from policyengine_uk.model_api import *


class lbtt_on_non_residential_property_rent(Variable):
    label = "LBTT on non-residential property"
    documentation = (
        "Tax on the net present value of non-residential rent over the "
        "whole term, less tax on the value already charged under the lease. "
        "Use the grant year for both values when the lease runs on."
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
        already_charged = household(
            "new_non_residential_lease_rent_net_present_value_already_charged", period
        )
        bands = lbtt.rent
        return max_(bands.calc(rent_value) - bands.calc(already_charged), 0)
