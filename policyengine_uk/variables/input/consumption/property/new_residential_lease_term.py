from policyengine_uk.model_api import *


class new_residential_lease_term(Variable):
    label = "Term of a residential lease granted this year"
    documentation = (
        "The number of years a lease of a home runs for, if the "
        "household was granted it this year. Zero means that no such lease was "
        "granted this year, whatever rent the household pays. "
        "Enter 1 for a tenancy with no fixed term, such as a periodic one: "
        "each tax first treats it as a lease for one year. Private assured "
        "tenancies in England have no fixed term from 1 May 2026 (Housing Act "
        "1988 s. 4A). The model takes this year's rent as a whole year's rent "
        "under the lease. If it covers less, as with a lease for under a year "
        "or one granted part way through the year, or if the rent changes "
        "during the term, enter "
        "new_residential_lease_rent_net_present_value_reported instead. "
        "The term belongs to the year it is entered for and "
        "doesn't carry into later years, so the lease is charged once."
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
