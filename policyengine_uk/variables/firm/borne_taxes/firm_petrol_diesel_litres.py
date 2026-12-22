from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_petrol_diesel_litres(Variable):
    label = "Road petrol and diesel litres bought by the firm"
    documentation = (
        "Litres of road petrol and diesel the firm buys in the year, on "
        "which it bears fuel duty at the full rate through the price "
        "(Hydrocarbon Oil Duties Act 1979 s.6). Litres, not spend: divide "
        "spend by a pump price before supplying it. Litres bought in a rural "
        "fuel duty relief area stay here and are also given in "
        "firm_fuel_duty_rural_relief_litres. Aviation gasoline and aqua "
        "methanol have their own inputs. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/6"
