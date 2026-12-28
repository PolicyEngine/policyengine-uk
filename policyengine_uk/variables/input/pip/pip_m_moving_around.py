from policyengine_uk.model_api import *


class PIPMovingAroundDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Can stand and then move more than 200 metres, aided or unaided"
    B = "B. Can stand and then move over 50 and up to 200 metres, aided or unaided"
    C = "C. Can stand and then move unaided over 20 and up to 50 metres"
    D = "D. Can stand and then move over 20 and up to 50 metres using an aid or appliance"
    E = "E. Can stand and then move over 1 and up to 20 metres, aided or unaided"
    F = "F. Cannot stand, or cannot move more than 1 metre, aided or unaided"


class pip_m_moving_around(Variable):
    label = "PIP mobility descriptor: moving around"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for mobility "
        "activity 2, moving around. Under regulation 7 it is the descriptor met on "
        "over half the days of the required period or, where several are, the one "
        "that scores the most points. Where none is, but descriptors that score "
        "points together cover over half the days, it is the one met on the most "
        "days, or the one of those that scores the most points if they tie. With no "
        "descriptor given, the activity scores nothing if another mobility activity "
        "has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPMovingAroundDescriptor
    default_value = PIPMovingAroundDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
