from policyengine_uk.model_api import *


class lbtt_on_residential_property_rent(Variable):
    label = "LBTT on residential property rent"
    documentation = (
        "LBTT charge on rental of residential property. Residential leases are "
        "exempt transactions, so this is zero under current law."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    defined_for = "lbtt_liable"
    reference = "https://www.legislation.gov.uk/asp/2013/11/schedule/1/paragraph/3"

    def formula(household, period, parameters):
        lbtt = parameters(period).gov.revenue_scotland.lbtt
        rent_value = household("new_residential_lease_rent_net_present_value", period)
        already_charged = household(
            "new_residential_lease_rent_net_present_value_already_charged", period
        )
        bands = lbtt.rent
        charge = max_(bands.calc(rent_value) - bands.calc(already_charged), 0)
        return where(lbtt.residential_lease_exempt, 0, charge)
