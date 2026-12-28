from policyengine_uk.model_api import *


class PIPDressingAndUndressingDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Dresses and undresses unaided"
    B = "B. Needs an aid or appliance to dress or undress"
    C = "C. Needs prompting to dress, undress or know when to stay clothed, or prompting or assistance to choose suitable clothing"
    D = "D. Needs assistance to dress or undress their lower body"
    E = "E. Needs assistance to dress or undress their upper body"
    F = "F. Cannot dress or undress at all"


class pip_dl_dressing_and_undressing(Variable):
    label = "PIP daily living descriptor: dressing and undressing"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 6, dressing and undressing. Under regulation 7 it is the descriptor "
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
    possible_values = PIPDressingAndUndressingDescriptor
    default_value = PIPDressingAndUndressingDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
