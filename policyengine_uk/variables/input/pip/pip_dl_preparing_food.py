from policyengine_uk.model_api import *


class PIPPreparingFoodDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Prepares and cooks a simple meal unaided"
    B = "B. Needs an aid or appliance to prepare or cook a simple meal"
    C = "C. Can cook a simple meal with a microwave but not a conventional cooker"
    D = "D. Needs prompting to prepare or cook a simple meal"
    E = "E. Needs supervision or assistance to prepare or cook a simple meal"
    F = "F. Cannot prepare and cook food"


class pip_dl_preparing_food(Variable):
    label = "PIP daily living descriptor: preparing food"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 1, preparing food. Under regulation 7 it is the descriptor met on "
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
    possible_values = PIPPreparingFoodDescriptor
    default_value = PIPPreparingFoodDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
