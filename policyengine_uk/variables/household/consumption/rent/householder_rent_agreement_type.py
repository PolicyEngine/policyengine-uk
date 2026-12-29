from policyengine_uk.model_api import *


class HouseholderRentAgreementType(Enum):
    UNKNOWN = "Unknown"
    COMMERCIAL = "Commercial"
    NON_COMMERCIAL = "Non-commercial"


class householder_rent_agreement_type(Variable):
    value_type = Enum
    possible_values = HouseholderRentAgreementType
    default_value = HouseholderRentAgreementType.UNKNOWN
    entity = Person
    label = "Householder rent agreement type"
    definition_period = YEAR
    documentation = "Whether this person's agreement to pay the resident householder for occupation is on a commercial basis. UNKNOWN preserves the existing commercial-agreement assumption for boarders and lodgers. A payment amount does not establish commerciality. This input does not change the gross amount actually paid."
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
    )
