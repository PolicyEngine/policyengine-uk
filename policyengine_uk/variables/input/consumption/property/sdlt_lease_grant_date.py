from policyengine_uk.model_api import *
from policyengine_uk.utils.entries_for_one_year import calculate_without_carrying_over


class sdlt_lease_grant_date(Variable):
    label = "Effective date of the lease grant for SDLT on rent"
    documentation = (
        "Enter the original effective date as YYYYMMDD, for example 20211101, "
        "in the grant tax year (6 April to 5 April) from 2015 onwards. Earlier "
        "years use annual bands. It applies to residential and non-residential "
        "rent, including any value already charged. Zero or an omitted date "
        "uses the annual bands."
    )
    entity = Household
    definition_period = YEAR
    calculate_output = calculate_without_carrying_over
    value_type = int
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2021/26/section/87/enacted"
