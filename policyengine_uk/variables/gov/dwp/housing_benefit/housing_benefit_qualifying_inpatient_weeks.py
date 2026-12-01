from policyengine_uk.model_api import *


class housing_benefit_qualifying_inpatient_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of qualifying inpatient treatment for Housing Benefit"
    definition_period = YEAR
    documentation = "Supply the qualifying inpatient period under the applicable patient definition, including any linked periods."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/2025-04-07",
    )
