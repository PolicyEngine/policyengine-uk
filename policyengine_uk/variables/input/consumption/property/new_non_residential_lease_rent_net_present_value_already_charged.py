from policyengine_uk.model_api import *
from policyengine_uk.utils.entries_for_one_year import calculate_without_carrying_over


class new_non_residential_lease_rent_net_present_value_already_charged(Variable):
    label = "Net present value already charged under a non-residential lease"
    documentation = (
        "For a lease that runs on, enter the whole discounted rent value "
        "previously assessed, including any nil band. Use the grant year "
        "and enter the extended term or its full reported value for that "
        "same year. If the bands changed between the day the model reads "
        "(30 April, before 2015 1 January) and the grant, enter "
        "sdlt_lease_grant_date for SDLT from 2015-16. For LBTT, LTT and "
        "earlier grants use a year of the same tax whose reading day has the "
        "bands of the grant. If the tenant "
        "leaves during the added year, extend the term only to that day. "
        "Leave this at zero for a new lease."
    )
    entity = Household
    definition_period = YEAR
    calculate_output = calculate_without_carrying_over
    value_type = float
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/17A/paragraph/3",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/17A/paragraph/4",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/20",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/19/paragraph/22",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/3",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/6/paragraph/5",
    )
