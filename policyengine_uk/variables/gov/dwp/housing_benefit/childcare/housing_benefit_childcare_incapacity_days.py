from policyengine_uk.model_api import *


class housing_benefit_childcare_incapacity_days(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "day"
    label = "Linked days of incapacity for work"
    documentation = (
        "Days in the current linked incapacity-for-work spell. Link periods "
        "separated by at most 56 days. Supply zero if the person is currently "
        "capable of work."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
