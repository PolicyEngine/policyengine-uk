from policyengine_uk.model_api import *


class foster_parent_work_agreed_for_free_hours(Variable):
    value_type = bool
    entity = Person
    label = "Foster parent's work agreed for free childcare hours"
    documentation = (
        "Set for each foster parent who works outside fostering and whose "
        "local authority has confirmed that this work fits the child's care "
        "plan. Set it too for a foster parent who doesn't work, but has "
        "limited capability for work or a specified benefit and a working "
        "partner: SI 2022/1134 reg 14(4) asks for no confirmation. An adult "
        "without it is taken not to foster, so if a couple both foster and "
        "work, set it only when the authority has confirmed the work of both. "
        "It counts only if the family includes a child with "
        "is_looked_after_by_local_authority set, as a foster parent is "
        "someone with a child placed with them (reg 8)."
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
