from policyengine_uk.model_api import *


class housing_benefit_net_earnings_from_qualifying_occupation(Variable):
    value_type = float
    entity = Person
    label = "Housing Benefit net earnings from a qualifying occupation"
    definition_period = YEAR
    documentation = "Supply annualised net earnings from employments listed in the working-age Housing Benefit earnings schedule, for allocating a carer’s partner disregard."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/2025-04-30",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/2025-04-30",
    )
