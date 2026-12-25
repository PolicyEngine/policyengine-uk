from policyengine_uk.model_api import *


class new_non_residential_lease_term(Variable):
    label = "Term of a non-residential lease granted this year"
    documentation = (
        "The number of years a lease of non-residential property runs for, if the "
        "household was granted it this year. Zero means that no such lease was "
        "granted this year, whatever rent the household pays. "
        "A lease of both a home and other property counts here. "
        "Enter 1 for a tenancy with no fixed term, such as a periodic one: "
        "each tax first treats it as a lease for one year. The model takes this "
        "year's non_residential_rent as a whole year's rent under the lease. If "
        "it covers less, as with a lease for under a year or one granted part "
        "way through the year, or if the rent changes during the term, enter "
        "new_non_residential_lease_rent_net_present_value_reported instead. "
        "The term belongs to "
        "the year it is entered for and doesn't carry into later years, so "
        "the lease is charged once."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "year"
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/5",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/17A",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/6",
    )

    def formula(household, period, parameters):
        # No lease, not a term carried over from an earlier year's input.
        return household.empty_array()
