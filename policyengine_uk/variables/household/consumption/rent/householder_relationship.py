from policyengine_uk.model_api import *


class HouseholderRelationship(Enum):
    UNKNOWN = "Unknown"
    CLOSE_RELATIVE = "Close relative"
    NOT_CLOSE_RELATIVE = "Not a close relative"


class householder_relationship(Variable):
    value_type = Enum
    possible_values = HouseholderRelationship
    default_value = HouseholderRelationship.UNKNOWN
    entity = Person
    label = "Householder relationship"
    definition_period = YEAR
    documentation = "Whether the resident householder receiving this person's rent is their statutory close relative. A claimant's or partner's relationship also applies to the other member of that couple. UNKNOWN preserves the existing unrelated-payer assumption, without establishing a relationship. Supply known facts rather than inferring them from benefit-unit membership."
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
    )
