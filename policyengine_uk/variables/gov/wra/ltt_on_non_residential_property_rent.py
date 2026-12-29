from policyengine_uk.model_api import *


class ltt_on_non_residential_property_rent(Variable):
    label = "LTT on non-residential property rent"
    documentation = (
        "Land Transaction Tax on the rent of a non-residential lease granted "
        "this year: the bands apply once, to the net present value of the rent "
        "over the term. The model "
        "charges nothing more in later years."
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
        return ltt.rent.calc(rent_value)
