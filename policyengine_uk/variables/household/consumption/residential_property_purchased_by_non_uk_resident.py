from policyengine_uk.model_api import *


class residential_property_purchased_by_non_uk_resident(Variable):
    label = "Residential property bought by a non-UK resident"
    documentation = (
        "Whether any buyer of the residential property that the household "
        "bought this year, main or additional, is not resident in the United "
        "Kingdom for that purchase, so that Stamp Duty Land Tax is 2 "
        "percentage points higher. This is a test of its own, not residence "
        "for Income Tax: an individual is resident if present in the UK on at "
        "least 183 days in any 365-day period between 364 days before the "
        "purchase and 365 days after it. Someone who buys jointly with a "
        "spouse or civil partner they live with counts as resident if the "
        "other one is, so leave this false for such a couple. No survey "
        "records it."
    )
    entity = Household
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/schedule/9A"
