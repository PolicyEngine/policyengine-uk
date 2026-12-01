from policyengine_uk.model_api import *


class housing_benefit_rent_payable_weekly_or_multiple(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit rent payable weekly or at a multiple of a week"
    definition_period = YEAR
    documentation = "Supply true when rent is payable weekly or at intervals of a whole number of weeks. The default uses the other-rent calendar for a supplied rate date."
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/292/article/1/made",
        "https://www.legislation.gov.uk/nisr/2022/143/article/1/made",
    )
