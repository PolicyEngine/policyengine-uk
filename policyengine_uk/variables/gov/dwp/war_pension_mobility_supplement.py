from policyengine_uk.model_api import *


class war_pension_mobility_supplement(Variable):
    value_type = float
    entity = Person
    label = "War pension mobility supplement"
    documentation = "Enter the exempt mobility supplement included in afcs. Income Support assumes no supplement if omitted."
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/8"
