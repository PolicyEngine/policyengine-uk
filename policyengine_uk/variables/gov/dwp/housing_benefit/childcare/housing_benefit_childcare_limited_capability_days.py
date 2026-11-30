from policyengine_uk.model_api import *


class housing_benefit_childcare_limited_capability_days(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "day"
    label = "Linked days of limited capability for work"
    documentation = (
        "Days of current statutory incapacity or limited capability, linking spells "
        "separated by at most 84 days. Supply zero when the person is not currently "
        "incapacitated or has no current limited capability, respectively."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
