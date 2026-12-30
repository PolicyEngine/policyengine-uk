from policyengine_uk.model_api import *


class ltt_on_residential_property_rent(Variable):
    label = "LTT on residential property rent"
    documentation = (
        "Land Transaction Tax charge on residential property rental agreements. "
        "No tax is chargeable on residential lease rent, so this is zero under "
        "current law."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/27"

    def formula(household, period, parameters):
        if period.start.year < 2018:
            return household.filled_array(0)

        ltt = parameters(period).gov.wra.land_transaction_tax
        rent_value = household("new_residential_lease_rent_net_present_value", period)
        already_charged = household(
            "new_residential_lease_rent_net_present_value_already_charged", period
        )
        bands = ltt.rent
        charge = max_(bands.calc(rent_value) - bands.calc(already_charged), 0)
        return where(ltt.residential_lease_rent_exempt, 0, charge)
