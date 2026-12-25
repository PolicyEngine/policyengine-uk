from policyengine_uk.model_api import *


class had_main_phase_esa_claim(Variable):
    value_type = bool
    entity = Person
    label = "Past ESA claim reached the main phase"
    definition_period = YEAR
    default_value = False
    documentation = (
        "A previous Employment and Support Allowance claim passed the assessment "
        "phase or met an exception to it. National Insurance credits alone do "
        "not establish this history. Supply the continuing capability decision "
        "or credits separately and use esa_includes_support_component for the "
        "support group."
    )
    reference = "https://www.legislation.gov.uk/uksi/2008/794/regulation/7"
