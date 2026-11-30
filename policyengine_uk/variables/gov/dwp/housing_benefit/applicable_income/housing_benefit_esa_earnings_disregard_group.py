from policyengine_uk.model_api import *


class housing_benefit_esa_earnings_disregard_group(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Housing Benefit earnings disregard ESA group"
    documentation = "Whether the person currently satisfies the support component conditions or belongs to the work-related activity group under the Housing Benefit earnings disregard rules."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/3",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/17",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/3",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/17",
    )
