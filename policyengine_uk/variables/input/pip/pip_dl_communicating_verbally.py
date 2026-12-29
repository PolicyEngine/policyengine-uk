from policyengine_uk.model_api import *


class PIPCommunicatingVerballyDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Expresses and understands verbal information unaided"
    B = "B. Needs an aid or appliance to speak or hear"
    C = "C. Needs communication support to express or understand complex verbal information"
    D = "D. Needs communication support to express or understand basic verbal information"
    E = "E. Cannot express or understand verbal information even with communication support"


class pip_dl_communicating_verbally(Variable):
    label = "PIP daily living descriptor: communicating verbally"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 7, communicating verbally. Under regulation 7 it is the descriptor "
        "met on over half the days of the required period or, where several are, the "
        "one that scores the most points. Where none is, but descriptors that score "
        "points together cover over half the days, it is the one met on the most "
        "days, or the one of those that scores the most points if they tie. With no "
        "descriptor given, the activity scores nothing if another daily living "
        "activity has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPCommunicatingVerballyDescriptor
    default_value = PIPCommunicatingVerballyDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
