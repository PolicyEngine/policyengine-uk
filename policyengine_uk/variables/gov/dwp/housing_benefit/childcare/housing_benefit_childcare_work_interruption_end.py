from policyengine_uk.model_api import *


class housing_benefit_childcare_work_interruption_end(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "date"
    label = "End date of the childcare work interruption"
    documentation = (
        "First day outside the qualifying sickness payment or credit or the listed "
        "parental leave, as YYYYMMDD. Zero means the period is open-ended."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
