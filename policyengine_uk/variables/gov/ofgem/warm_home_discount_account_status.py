from policyengine_uk.model_api import *


class WarmHomeDiscountAccountStatus(Enum):
    UNKNOWN = "Unknown"
    NAMED = "Named on the electricity account"
    NOT_NAMED = "Not named on the electricity account"


class warm_home_discount_account_status(Variable):
    value_type = Enum
    possible_values = WarmHomeDiscountAccountStatus
    default_value = WarmHomeDiscountAccountStatus.UNKNOWN
    entity = Person
    label = "Warm Home Discount electricity account status"
    definition_period = YEAR
    documentation = (
        "Whether the person is named on the household’s electricity account "
        "on the Warm Home Discount qualifying date. When account status is "
        "known for the household, supply NAMED for each account holder. "
        "Supply NOT_NAMED to record that a person is not named."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/772/regulation/8/2025-07-31",
        "https://www.legislation.gov.uk/uksi/2026/389/regulation/9/made",
    )
