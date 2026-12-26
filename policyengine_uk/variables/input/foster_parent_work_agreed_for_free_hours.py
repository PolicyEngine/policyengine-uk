from policyengine_uk.model_api import *


class foster_child_work_agreed_for_free_hours(Variable):
    value_type = bool
    entity = Person
    label = "Outside work agreed in this foster child's care plan"
    documentation = (
        "Set on each looked-after child whose placing authority agrees "
        "that all required outside work fits this child's care plan. "
        "Identify the adults separately with is_foster_parent."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2016/1257/regulation/4A/2018-09-01",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/8",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/14",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/15",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/16",
    )
