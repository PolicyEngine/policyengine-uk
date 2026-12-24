from policyengine_uk.model_api import *


class PIPManagingTherapyDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Has no medication, therapy or condition to manage, or manages it unaided"
    B = "B. Needs an aid or appliance to manage medication, or help to manage medication or monitor a health condition"
    C = "C. Needs help with therapy that takes up to 3.5 hours a week"
    D = "D. Needs help with therapy that takes over 3.5 and up to 7 hours a week"
    E = "E. Needs help with therapy that takes over 7 and up to 14 hours a week"
    F = "F. Needs help with therapy that takes over 14 hours a week"


class pip_dl_managing_therapy(Variable):
    label = (
        "PIP daily living descriptor: managing therapy or monitoring a health condition"
    )
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 3, managing therapy or monitoring a health condition. Under "
        "regulation 7 it is the descriptor met on over half the days of the required "
        "period or, where several are, the one that scores the most points. Where "
        "none is, but descriptors that score points together cover over half the "
        "days, it is the one met on the most days, or the one of those that scores "
        "the most points if they tie. With no descriptor given, the activity scores "
        "nothing if another daily living activity has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPManagingTherapyDescriptor
    default_value = PIPManagingTherapyDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
