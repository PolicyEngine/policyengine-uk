from policyengine_uk.model_api import *


class PIPMakingBudgetingDecisionsDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Manages complex budgeting decisions unaided"
    B = "B. Needs prompting or assistance to make complex budgeting decisions"
    C = "C. Needs prompting or assistance to make simple budgeting decisions"
    D = "D. Cannot make any budgeting decisions at all"


class pip_dl_making_budgeting_decisions(Variable):
    label = "PIP daily living descriptor: making budgeting decisions"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 10, making budgeting decisions. Under regulation 7 it is the "
        "descriptor met on over half the days of the required period or, where "
        "several are, the one that scores the most points. Where none is, but "
        "descriptors that score points together cover over half the days, it is the "
        "one met on the most days, or the one of those that scores the most points if "
        "they tie. With no descriptor given, the activity scores nothing if another "
        "daily living activity has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPMakingBudgetingDecisionsDescriptor
    default_value = PIPMakingBudgetingDecisionsDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
