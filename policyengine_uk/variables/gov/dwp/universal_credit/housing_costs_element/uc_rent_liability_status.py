from policyengine_uk.model_api import *
from policyengine_uk.utils.qualifying_rent import RentLiabilityStatus


class uc_rent_liability_status(Variable):
    value_type = Enum
    possible_values = RentLiabilityStatus
    default_value = RentLiabilityStatus.INFERRED
    entity = Person
    label = "Universal Credit rent liability status"
    documentation = (
        "An adjudicated rent liability decision under regulation 25(3) and "
        "Schedule 2. LIABLE means actual commercial liability. "
        "TREATED_AS_LIABLE includes a decision under Part 1. Use "
        "TREATED_AS_NOT_LIABLE for exclusions under Part 2 or any other "
        "decision that no qualifying liability exists. In the absence of "
        "a decision, household-rent liability and qualifying board or "
        "lodging payments approximate these statutory tests."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2",
    )
