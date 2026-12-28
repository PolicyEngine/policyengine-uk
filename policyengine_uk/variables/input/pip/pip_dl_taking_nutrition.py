from policyengine_uk.model_api import *


class PIPTakingNutritionDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Takes nutrition unaided"
    B = "B. Needs an aid or appliance or supervision to take nutrition, or assistance to cut up food"
    C = "C. Needs a therapeutic source, such as tube feeding, to take nutrition"
    D = "D. Needs prompting to take nutrition"
    E = "E. Needs assistance to manage a therapeutic source"
    F = "F. Needs another person to convey food and drink to their mouth"


class pip_dl_taking_nutrition(Variable):
    label = "PIP daily living descriptor: taking nutrition"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 2, taking nutrition. Under regulation 7 it is the descriptor met on "
        "over half the days of the required period or, where several are, the one "
        "that scores the most points. Where none is, but descriptors that score "
        "points together cover over half the days, it is the one met on the most "
        "days, or the one of those that scores the most points if they tie. With no "
        "descriptor given, the activity scores nothing if another daily living "
        "activity has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPTakingNutritionDescriptor
    default_value = PIPTakingNutritionDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
