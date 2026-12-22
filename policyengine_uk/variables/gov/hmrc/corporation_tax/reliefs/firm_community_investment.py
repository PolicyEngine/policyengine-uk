from policyengine_uk.model_api import *


class firm_community_investment(Variable):
    value_type = float
    entity = Firm
    label = "Firm invested amount for community investment tax relief"
    documentation = (
        "Sum, over the company's qualifying investments in accredited "
        "community development finance institutions whose 5-year period "
        "includes the year, of the invested amount for the year (CTA 2010 "
        "s.222): for a loan, its average capital balance over the relevant "
        "12 months (from the third year, no more than the average over the "
        "6 months from 18 months after the investment date); for securities "
        "or shares, the amount subscribed. The general conditions of Part 7 "
        "Chapter 3 are taken as met. Amount supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/219",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/222",
    )
