from policyengine_uk.model_api import *


class PIPWashingAndBathingDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Washes and bathes unaided"
    B = "B. Needs an aid or appliance to wash or bathe"
    C = "C. Needs supervision or prompting to wash or bathe"
    D = "D. Needs assistance to wash their hair or their body below the waist"
    E = "E. Needs assistance to get in or out of a bath or shower"
    F = "F. Needs assistance to wash their body between the shoulders and waist"
    G = "G. Needs another person to wash their entire body"


class pip_dl_washing_and_bathing(Variable):
    label = "PIP daily living descriptor: washing and bathing"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 4, washing and bathing. Under regulation 7 it is the descriptor met "
        "on over half the days of the required period or, where several are, the one "
        "that scores the most points. Where none is, but descriptors that score "
        "points together cover over half the days, it is the one met on the most "
        "days, or the one of those that scores the most points if they tie. With no "
        "descriptor given, the activity scores nothing if another daily living "
        "activity has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPWashingAndBathingDescriptor
    default_value = PIPWashingAndBathingDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
