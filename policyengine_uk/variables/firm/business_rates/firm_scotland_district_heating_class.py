from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class FirmScotlandDistrictHeatingClass(Enum):
    NONE = "Not a district heating network"
    DISTRICT_HEATING = "District heating network"
    RENEWABLE_DISTRICT_HEATING = (
        "District heating network with at least 80% renewable heat"
    )


class firm_scotland_district_heating_class(Variable):
    value_type = Enum
    entity = Firm
    label = "Firm's class for Scottish district heating relief"
    documentation = (
        "Whether the firm's property in Scotland is used wholly or mainly "
        "for the purposes of a district heating network (the Non-Domestic "
        "Rates (District Heating Relief) (Scotland) Regulations 2017), and "
        "whether it is powered by renewable sources with at least 80% of "
        "the thermal energy it generates in the year from renewable "
        "sources. NONE, the default, where it is not a network."
    )
    definition_period = YEAR
    hidden_input = True
    possible_values = FirmScotlandDistrictHeatingClass
    default_value = FirmScotlandDistrictHeatingClass.NONE
    reference = "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/"
