from policyengine_uk.model_api import *


class housing_benefit_carer_disregard_continues(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Housing Benefit carer earnings disregard continuation"
    documentation = "Whether current statutory carer premium protection or the preceding eight-week receipt rule continues the person’s carer earnings disregard."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/4/paragraph/9",
    )
