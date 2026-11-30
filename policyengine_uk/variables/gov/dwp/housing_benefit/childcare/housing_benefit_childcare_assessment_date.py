from policyengine_uk.model_api import *


class housing_benefit_childcare_assessment_date(Variable):
    value_type = int
    entity = BenUnit
    definition_period = YEAR
    unit = "date"
    label = "Housing Benefit childcare assessment date"
    documentation = (
        "Date at which the annual childcare calculation assesses the family, as YYYYMMDD. "
        "Zero uses 6 October of the fiscal year. Supply average weekly charges "
        "annualised over the appropriate estimation period."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
