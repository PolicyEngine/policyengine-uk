from policyengine_uk.model_api import *


class housing_benefit_carer_benefit_received_in_preceding_eight_weeks(Variable):
    value_type = bool
    entity = Person
    label = "Received a carer benefit in the preceding eight weeks"
    definition_period = YEAR
    documentation = "Supply statutory receipt in the preceding eight weeks or deemed receipt under the working-age Housing Benefit carer premium. Supply any continuing carer premium for the claim separately."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/2025-04-30",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/2025-04-30",
    )
