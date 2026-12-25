from policyengine_uk.model_api import *


class foster_parent_work_agreed_for_free_hours(Variable):
    value_type = bool
    entity = Person
    label = "Foster parent's work agreed for free childcare hours"
    documentation = (
        "Set for a child placed with a foster parent who works outside fostering "
        "and whose local authority has confirmed that this work fits the child's "
        "care plan. The model treats the benefit unit head as the foster parent "
        "and any partner as a non-fostering partner. Keep "
        "is_looked_after_by_local_authority set for other schemes."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2016/1257/regulation/4A/2018-09-01",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/14",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/15",
    )
