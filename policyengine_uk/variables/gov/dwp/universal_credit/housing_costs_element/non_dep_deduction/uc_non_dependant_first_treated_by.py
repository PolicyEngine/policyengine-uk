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
        "non-dependant. Candidates are eligible Universal Credit claims "
        "in rental tenure with household-rent liability and "
        "would_claim_uc_housing_costs_element set, outside specified or "
        "temporary accommodation. These criteria apply even if the "
        "calculated element is zero. "
        "OTHER_JOINT_OCCUPIERS selects the first eligible non-head sharer "
        "in input order. The input cannot identify a later sharer who treated "
        "the person first. "
        "For an older foster child, the formula excludes the foster "
        "family's claim (paragraph 9(2)(c) and (3)) and selects the first "
        "eligible non-head sharer outside that family for OTHER_JOINT_OCCUPIERS. "
        "Paragraph 9(2)(f) excludes a person already treated as a "
        "non-dependant in the claim of another person liable for the same "
        "accommodation. "
        "When nobody knows who treated the person first or the chosen family "
        "cannot count them, the model's default order is the household "
        "head's family, then the first eligible sharer in input order."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9"
