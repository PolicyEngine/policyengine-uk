from policyengine_uk.model_api import *


class FirstTreatedBy(Enum):
    NOT_KNOWN = "Not known"
    HOUSEHOLD_HEAD_FAMILY = "The household head's family"
    OTHER_JOINT_OCCUPIERS = "Other joint occupiers"


class uc_non_dependant_first_treated_by(Variable):
    value_type = Enum
    possible_values = FirstTreatedBy
    default_value = FirstTreatedBy.NOT_KNOWN
    entity = Person
    label = "Universal Credit claim that first treated this person as a non-dependant"
    documentation = (
        "Other joint occupiers means the first eligible joint tenant outside "
        "the household head's family, in input order. It never means a lodger "
        "or a family with its own separate rent. If the history is unknown or "
        "names a claim that cannot count the person, a lodger's or "
        "separate-rent claim keeps the adults in its own family. Otherwise the "
        "model assumes the head's family first, then the remaining tenants in "
        "input order. The regulations do not prescribe that order."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
    )
