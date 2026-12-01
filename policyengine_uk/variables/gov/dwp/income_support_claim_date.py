from policyengine_uk.model_api import *


class income_support_claim_date(Variable):
    value_type = date
    entity = BenUnit
    label = "Date of the original Income Support claim"
    documentation = (
        "Enter the original claim date as YYYY-MM-DD to use that tax year's "
        "Class 4 rate and profits limits. If the date is unknown or precedes "
        "the model’s Class 4 schedule, use the assessment year."
    )
    definition_period = YEAR
    unit = "date"
    default_value = date(9999, 1, 1)
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/39",
        "https://www.communities-ni.gov.uk/publications/decision-makers-guide-volume-5",
    )
