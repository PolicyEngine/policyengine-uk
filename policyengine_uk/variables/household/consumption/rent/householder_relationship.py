from policyengine_uk.model_api import *


class HouseholderRelationship(Enum):
    UNKNOWN = "Unknown"
    CLOSE_RELATIVE = "Close relative"
    NOT_CLOSE_RELATIVE = "Not a close relative"
    PARENT = "Householder is this person’s parent"


class householder_relationship(Variable):
    value_type = Enum
    possible_values = HouseholderRelationship
    default_value = HouseholderRelationship.UNKNOWN
    entity = Person
    label = "Householder relationship"
    definition_period = YEAR
    documentation = (
        "Whether the resident householder receiving rent for the family's "
        "occupation is this person's statutory close relative: a parent, son, "
        "daughter, brother or sister, a parent-in-law, son-in-law or "
        "daughter-in-law, a step-parent, stepson or stepdaughter, or the "
        "partner of one of these. A grandparent, grandchild, aunt, uncle, "
        "niece, nephew or cousin is not one. A claimant's "
        "or partner's relationship also applies to the other member of that "
        "couple. Supply PARENT on a child when the householder is their "
        "parent (HB regulation 9(1)(d)). PARENT also identifies a close "
        "relative. UC considers the close relatives of each child or "
        "qualifying young person the claimant or partner is responsible for, "
        "even when that person pays no rent. UNKNOWN preserves the existing "
        "unrelated-payer assumption, without establishing a relationship. "
        "Pension Credit housing costs take the rent of a close relative as paid "
        "to the householder, so leave UNKNOWN for a relative who rents from "
        "somebody else. "
        "Supply known facts rather than inferring them from benefit-unit "
        "membership."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
    )
