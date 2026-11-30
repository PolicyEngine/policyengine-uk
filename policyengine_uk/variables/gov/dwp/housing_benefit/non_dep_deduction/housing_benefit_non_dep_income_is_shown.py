from policyengine_uk.model_api import *


class housing_benefit_non_dep_income_is_shown(Variable):
    value_type = bool
    entity = Person
    label = "Housing Benefit non-dependant income is shown"
    definition_period = YEAR
    default_value = True
    documentation = (
        "Whether the council has evidence of the non-dependant's normal "
        "weekly gross income, including their partner's income if assessed "
        "jointly. The model treats the income it calculates as shown unless "
        "the user supplies false."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74/2025-04-07",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53/2025-04-07",
    )
