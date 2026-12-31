from policyengine_uk.model_api import *


class ltt_on_non_residential_property_rent(Variable):
    label = "LTT on non-residential property rent"
    documentation = (
        "Tax on the net present value of non-residential rent over the "
        "whole term, less tax on the value already charged under the lease. "
        "Use the grant year for both values when the lease runs on."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/29"

    def formula(household, period, parameters):
        if period.start.year < 2018:
            return household.filled_array(0)

        ltt = parameters(period).gov.wra.land_transaction_tax
        rent_value = household(
            "new_non_residential_lease_rent_net_present_value", period
        )
        already_charged = household(
            "new_non_residential_lease_rent_net_present_value_already_charged", period
        )
        bands = ltt.rent
        return max_(bands.calc(rent_value) - bands.calc(already_charged), 0)
