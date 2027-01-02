from policyengine_uk.model_api import *
from policyengine_uk.utils.lease_rent import sdlt_rent_due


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
        grant_dates = household("sdlt_lease_grant_date", period)
        rent_value = household(
            "new_non_residential_lease_rent_net_present_value", period
        )
        already_charged = household(
            "new_non_residential_lease_rent_net_present_value_already_charged", period
        )
        stamp_duty = (
            household.simulation.tax_benefit_system.parameters.gov.hmrc.stamp_duty
        )
        return sdlt_rent_due(
            stamp_duty.non_residential.rent,
            period,
            grant_dates,
            rent_value,
            already_charged,
        )
