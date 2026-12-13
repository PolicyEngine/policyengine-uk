from policyengine_uk.model_api import *
from policyengine_uk.utils.qualifying_rent import RentLiabilityStatus


class housing_benefit_rent_liability_status(Variable):
    value_type = Enum
    possible_values = RentLiabilityStatus
    default_value = RentLiabilityStatus.INFERRED
    entity = Person
    label = "Housing Benefit rent liability status"
    documentation = (
        "An adjudicated liability decision under regulations 8 and 9. "
        "LIABLE means the person has qualifying actual liability. Use "
        "TREATED_AS_LIABLE when regulation 8 treats the person as liable "
        "and regulation 9 does not exclude them, and TREATED_AS_NOT_LIABLE "
        "when regulation 9 applies or the person has no qualifying liability. "
        "In the absence of a decision, household-rent liability and "
        "qualifying board or lodging payments approximate the statutory tests."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/8",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/8",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/8",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/8",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/9",
    )
