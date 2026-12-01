from policyengine_uk.model_api import *


class is_housing_benefit_claimant(Variable):
    value_type = bool
    entity = Person
    label = "Is the Housing Benefit claimant"
    definition_period = YEAR
    documentation = "Supply true for the person who claims Housing Benefit when the reported recipient, benefit-unit head or eldest partner would be the wrong proxy. Mark that person as a claimant or partner."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
    )
