from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_petrol_diesel_litres(Variable):
    label = "Road petrol and diesel litres bought by the firm"
    documentation = (
        "Litres of road petrol and diesel the firm buys in the year, on "
        "which it bears fuel duty at the full rate through the price "
        "(Hydrocarbon Oil Duties Act 1979 s.6). Litres, not spend: divide "
        "spend by a pump price before supplying it. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.obr.road_fuel_volume"
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/6"
