from policyengine_uk.model_api import *


class housing_benefit_persecution_pension(Variable):
    value_type = float
    entity = Person
    label = (
        "Pension paid to a victim of National Socialist persecution for Housing Benefit"
    )
    definition_period = YEAR
    documentation = "Supply a qualifying pension for the weekly disregard and the working-age combined income disregard limit."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/2021-04-30",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/6/2021-04-30",
    )
