from policyengine_uk.model_api import *


class support_for_mortgage_interest_higher_limit_override(Variable):
    value_type = int
    default_value = -1
    entity = BenUnit
    definition_period = YEAR
    label = "Support for Mortgage Interest capital limit override"
    documentation = (
        "Leave at -1 to use the limit for the qualifying benefit. Enter 1 "
        "to retain the higher limit on moving to Pension Credit within 12 "
        "weeks, or 0 for the lower limit on a pre-2009 legacy claim."
    )
    reference = "https://www.legislation.gov.uk/uksi/2017/725/regulation/11"
