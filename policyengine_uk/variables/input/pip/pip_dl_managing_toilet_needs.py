from policyengine_uk.model_api import *


class PIPManagingToiletNeedsDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Manages toilet needs or incontinence unaided"
    B = "B. Needs an aid or appliance to manage toilet needs or incontinence"
    C = "C. Needs supervision or prompting to manage toilet needs"
    D = "D. Needs assistance to manage toilet needs"
    E = "E. Needs assistance to manage incontinence of the bladder or the bowel"
    F = "F. Needs assistance to manage incontinence of both the bladder and the bowel"


class pip_dl_managing_toilet_needs(Variable):
    label = "PIP daily living descriptor: managing toilet needs or incontinence"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 5, managing toilet needs or incontinence. Under regulation 7 it is "
        "the descriptor met on over half the days of the required period or, where "
        "several are, the one that scores the most points. Where none is, but "
        "descriptors that score points together cover over half the days, it is the "
        "one met on the most days, or the one of those that scores the most points if "
        "they tie. With no descriptor given, the activity scores nothing if another "
        "daily living activity has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPManagingToiletNeedsDescriptor
    default_value = PIPManagingToiletNeedsDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
