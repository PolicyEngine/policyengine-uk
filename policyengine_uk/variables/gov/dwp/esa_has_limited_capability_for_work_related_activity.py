from policyengine_uk.model_api import *


class esa_has_limited_capability_for_work_related_activity(Variable):
    value_type = bool
    entity = Person
    label = "ESA decision on limited capability for work-related activity"
    definition_period = YEAR
    documentation = "Supply the decision that the person has or is treated as having limited capability for work-related activity. A supplied Housing Benefit support qualification also establishes the decision for existing cases."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/2025-04-07",
    )

    def formula(person, period, parameters):
        return person("housing_benefit_esa_support_qualifies", period)
