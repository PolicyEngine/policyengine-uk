from policyengine_uk.model_api import *


class housing_benefit_permitted_work_supervised(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Housing Benefit permitted work under statutory supervision"
    documentation = "Whether the exempt work takes place under the specified medical or disability-employment supervision."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/10A",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5A",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/10A",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5A",
    )
