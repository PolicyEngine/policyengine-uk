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
        "The Universal Credit claim that first treated the person as a "
        "non-dependant. A family can count them if it shares liability for "
        "the household's rent, qualifies for Universal Credit and claims "
        "it with a housing costs element. "
        "OTHER_JOINT_OCCUPIERS selects the first eligible non-head sharer "
        "in input order. The input cannot identify a later sharer who treated "
        "the person first. "
        "For an older foster child, the formula excludes the foster "
        "family's claim (paragraph 9(2)(c) and (3)) and selects the first "
        "eligible non-head sharer outside that family for OTHER_JOINT_OCCUPIERS. "
        "When nobody knows who treated the person first or the chosen family "
        "cannot count them, the formula tries the household head's family, "
        "then the first eligible sharer in input order."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9"
