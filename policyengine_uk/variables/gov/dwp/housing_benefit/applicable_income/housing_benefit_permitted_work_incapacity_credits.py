from policyengine_uk.model_api import *


class housing_benefit_permitted_work_incapacity_credits(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Housing Benefit permitted work with incapacity credits"
    documentation = "Whether the person receives earnings credits for incapacity for work or limited capability for work under regulation 8B."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/10A",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5A",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/10A",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5A",
    )
