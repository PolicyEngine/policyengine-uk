from policyengine_uk.model_api import *


class new_non_residential_lease_rent_net_present_value_reported(Variable):
    label = "Reported net present value of the rent under a non-residential lease granted this year"
    documentation = (
        "The net present value of the rent under a non-residential lease "
        "granted to the household this year, where it is known. It replaces "
        "the value worked out from non_residential_rent and the term. Give it if "
        "the lease sets a different rent for later years, or if this year's "
        "rent covers only part of a year or another tenancy as well. Add up "
        "the rent for each year of the term, divided by 1.035 once for the "
        "first year, twice for the second, and so on. For example, a "
        "six-month lease with £200,000 of rent in all is worth "
        "£200,000 / 1.035 = £193,236.72. Zero is a reported value. The "
        "default of -1, like any negative amount, means that none is "
        "reported. The value belongs to the year it is entered for and "
        "doesn't carry into later years, so the lease is charged once."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    default_value = -1
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/5/paragraph/3",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/6",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/31",
    )

    def formula(household, period, parameters):
        # None reported, not a value carried over from an earlier year's input.
        return household.filled_array(-1)
