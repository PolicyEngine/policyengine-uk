from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_rural_relief_litres(Variable):
    label = "Road fuel bought in a rural fuel duty relief area"
    documentation = (
        "Litres of unleaded petrol and fully duty-paid diesel the firm buys in "
        "the year from registered retailers in a rural fuel duty relief area "
        "(the Inner and Outer Hebrides, the Northern Isles, the islands in the "
        "Clyde, the Isles of Scilly and the named postcode districts and post "
        "town). The retailer claims 5p a litre and must pass it on in the pump "
        "price (Hydrocarbon Oil and Biofuels (Road Fuel in Defined Areas) "
        "(Reliefs) Regulations 2011; HMRC Notice 2001), so it lowers the duty "
        "the firm bears: firm_fuel_duty_rural_relief. These litres are part of "
        "firm_petrol_diesel_litres, not added to it; the relief counts at most "
        "those litres. Bulk fuel bought for the firm's own use is not eligible. "
        "Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.gov.uk/guidance/rural-duty-relief-scheme-notice-2001"
