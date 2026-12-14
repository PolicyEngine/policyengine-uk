from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class FirmRatesReliefPropertyClass(Enum):
    NONE = "Not a retail, hospitality or leisure property"
    HOTEL_OR_HOSTEL = "Hotel or hostel"
    RESTAURANT = "Restaurant or café"
    PUB_OR_NIGHTCLUB = "Public house or nightclub"
    LIVE_MUSIC_VENUE = "Live music venue"
    OTHER_ACCOMMODATION = (
        "Other visitor accommodation (bed and breakfast, guest house, camping, "
        "caravans, chalets, self-catering, timeshare)"
    )
    RETAIL_LEISURE_OTHER = "Retail, leisure or other qualifying property"


class firm_rates_relief_property_class(Variable):
    value_type = Enum
    entity = Firm
    label = "Firm's property class for retail, hospitality and leisure rates relief"
    documentation = (
        "The use of the firm's property for the retail, hospitality and "
        "leisure rates reliefs in Scotland and Wales "
        "(firm_scotland_hospitality_rates_relief, "
        "firm_wales_rhl_rates_relief). In Scotland the classes follow the "
        "schedules of SSI 2025/40 and SSI 2026/69 as amended by SSI "
        "2026/135: hotels or hostels, live music venues, pubs or nightclubs "
        "and restaurants (including cafés) are Schedule 1A from 2026-27, and "
        "other accommodation and retail, leisure and service uses are "
        "Schedule 1. In Wales RETAIL_LEISURE_OTHER covers the retail, "
        "services and leisure uses of the 2025-26 scheme. A property in none "
        "of the classes, or one the schemes exclude (such as financial, "
        "medical or professional services), is NONE, the default. Ignored "
        "in England and Northern Ireland, where firm_is_rhl_property and "
        "firm_is_pub_or_live_music_venue apply. All the firm's properties "
        "take the same class."
    )
    definition_period = YEAR
    hidden_input = True
    possible_values = FirmRatesReliefPropertyClass
    default_value = FirmRatesReliefPropertyClass.NONE
    reference = (
        "https://www.legislation.gov.uk/ssi/2025/40/schedule/made",
        "https://www.legislation.gov.uk/ssi/2026/135/regulation/2/made",
        "https://businesswales.gov.wales/topics-and-guidance/business-tax-rates-and-premises/non-domestic-rates-retail-leisure-and-hospitality-rates-relief-2025-26",
        "https://businesswales.gov.wales/topics-and-guidance/business-tax-rates-and-premises/non-domestic-rates-food-and-drink-hospitality-rates-relief-2026-27",
    )
