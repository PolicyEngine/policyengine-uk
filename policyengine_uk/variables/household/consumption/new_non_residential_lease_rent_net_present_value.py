from policyengine_uk.model_api import *
from policyengine_uk.utils.lease_rent import lease_rent_net_present_value


class new_non_residential_lease_rent_net_present_value(Variable):
    label = (
        "Net present value of the rent under a non-residential lease granted this year"
    )
    documentation = (
        "The value the lease taxes charge: the rent payable over the term of a "
        "non-residential lease granted to the household this year, with "
        "each year's rent discounted to the grant. The formula takes this "
        "year's non_residential_rent as the rent for every year of "
        "the term. Enter the value itself if the lease sets a different rent "
        "for later years, or if this year's rent covers only part of a year "
        "or another tenancy as well."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/5/paragraph/3",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/6",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/31",
    )

    def formula(household, period, parameters):
        return lease_rent_net_present_value(
            annual_rent=household("non_residential_rent", period),
            term=household("new_non_residential_lease_term", period),
            discount_rate=parameters(period).gov.lease_rent_discount_rate,
        )
