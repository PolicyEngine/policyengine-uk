from policyengine_uk.model_api import *


class sdlt_on_non_residential_property_rent(Variable):
    label = "Stamp Duty on non-residential property"
    documentation = (
        "Tax on the net present value of non-residential rent over the "
        "whole term, less tax on the value already charged under the lease. "
        "Use the grant year for both values when the lease runs on."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/schedule/5"

    def formula(household, period, parameters):
        stamp_duty = parameters(period).gov.hmrc.stamp_duty
        rent_value = household(
            "new_non_residential_lease_rent_net_present_value", period
        )
        already_charged = household(
            "new_non_residential_lease_rent_net_present_value_already_charged", period
        )
        bands = stamp_duty.non_residential.rent
        return max_(bands.calc(rent_value) - bands.calc(already_charged), 0)
