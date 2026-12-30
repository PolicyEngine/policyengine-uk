from policyengine_uk.model_api import *


class is_foster_parent(Variable):
    value_type = bool
    entity = Person
    label = "Foster parent of a child placed in this family"
    documentation = (
        "Set on each foster parent, including a partner who also fosters. "
        "Record approval of outside work separately on each foster child."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.legislation.gov.uk/uksi/2022/1134/regulation/8"
