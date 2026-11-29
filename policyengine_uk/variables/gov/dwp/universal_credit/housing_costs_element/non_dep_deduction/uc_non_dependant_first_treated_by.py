from policyengine_uk.model_api import *


class UCNonDependantFirstTreatment(Enum):
    NOT_KNOWN = "Not known"
    HOUSEHOLD_HEAD_FAMILY = "The household head's family"
    OTHER_JOINT_OCCUPIERS = "The first other claiming family liable for the rent"


class uc_non_dependant_first_treated_by(Variable):
    value_type = Enum
    possible_values = UCNonDependantFirstTreatment
    default_value = UCNonDependantFirstTreatment.NOT_KNOWN
    entity = Person
    label = "Universal Credit claim that first treated this person as a non-dependant"
    documentation = (
        "For an adult who normally lives with the families liable for the "
        "household's rent, the Universal Credit claim that first treated them "
        "as a non-dependant. Only a family liable for the rent and eligible for "
        "and claiming Universal Credit can count them. Of the other joint "
        "occupiers, the first such family in input order counts them. If "
        "the first treatment is unknown or the selected family cannot count "
        "them, the household head's family takes priority, then the first "
        "claiming sharer in input order."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9"
