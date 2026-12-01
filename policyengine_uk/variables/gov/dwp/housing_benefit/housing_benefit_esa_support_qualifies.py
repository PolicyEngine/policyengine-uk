from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.esa_in_receipt_of_main_phase import (
    current_support_award,
)


class housing_benefit_esa_support_qualifies(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies for the Housing Benefit ESA support component"
    definition_period = YEAR
    documentation = (
        "The model uses a current ESA award with a supplied support component "
        "status. Supply the Housing Benefit qualification directly for a "
        "credits-only case."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/2025-04-07",
    )

    def formula_2021(person, period, parameters):
        return current_support_award(person, period)
