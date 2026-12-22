from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class FirmRuralRateReliefUse(Enum):
    NONE = "Not a qualifying sole rural business"
    GENERAL_STORE_FOOD_STORE_OR_POST_OFFICE = (
        "Only general store, food store or post office"
    )
    PUB_OR_PETROL_STATION = "Only public house or petrol filling station"
    SMALL_HOTEL = "Only small hotel (Scotland)"


class firm_rural_rate_relief_use(Variable):
    value_type = Enum
    entity = Firm
    label = "Firm's use for rural rate relief"
    documentation = (
        "The firm's use for rural rate relief, where its property is in a "
        "settlement on the council's rural settlement list and is the only "
        "business of that kind there (England: LGFA 1988 Schedule 4ZA "
        "paragraph 8, population below 3,000; Scotland: Local Government "
        "and Rating Act 1997 Schedule 2). NONE, the default, where it is "
        "not. A small hotel qualifies in Scotland only. The rateable value "
        "limits are in the parameters."
    )
    definition_period = YEAR
    hidden_input = True
    possible_values = FirmRuralRateReliefUse
    default_value = FirmRuralRateReliefUse.NONE
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.gov.uk/apply-for-business-rate-relief/rural-rate-relief",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )
