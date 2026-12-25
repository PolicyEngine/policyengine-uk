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
        "separately. With a continuing limited capability decision but no current "
        "award, the person normally needs this input to qualify for a Council "
        "Tax Reduction component. A previous support award does not establish "
        "the current group."
    )
    reference = "https://www.legislation.gov.uk/uksi/2008/794/regulation/7"
