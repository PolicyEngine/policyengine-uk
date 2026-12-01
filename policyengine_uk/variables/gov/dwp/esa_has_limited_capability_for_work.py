from policyengine_uk.model_api import *


class esa_has_limited_capability_for_work(Variable):
    value_type = bool
    entity = Person
    label = "ESA limited capability for work"
    definition_period = YEAR
    documentation = "Supply whether the person has or is treated as having limited capability for work, including during assessment. A work-related activity group or limited capability for work-related activity supplies the default where known."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/2025-04-07",
    )

    def formula(person, period, parameters):
        return person(
            "housing_benefit_esa_work_related_activity_group", period
        ) | person("esa_has_limited_capability_for_work_related_activity", period)
