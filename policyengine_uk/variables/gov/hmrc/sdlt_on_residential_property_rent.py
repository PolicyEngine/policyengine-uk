from policyengine_uk.model_api import *


class sdlt_on_residential_property_rent(Variable):
    label = "Stamp Duty on residential property"
    documentation = (
        "Stamp Duty Land Tax on the rent of a residential lease granted this "
        "year: the bands apply once, to the net present value of the rent over "
        "the term. The model "
        "charges nothing more in later years."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/schedule/5"

    def formula(household, period, parameters):
        stamp_duty = parameters(period).gov.hmrc.stamp_duty
        rent_value = household("new_residential_lease_rent_net_present_value", period)
        return stamp_duty.residential.rent.calc(rent_value)
