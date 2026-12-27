from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_electric_car_grant_band_1_cars(Variable):
    value_type = int
    entity = Firm
    label = "New Electric Car Grant band 1 cars bought by the firm"
    documentation = "Number of new cars in Electric Car Grant band 1 (recommended retail price up to £37,000) that the firm bought or leased in the year as the named end customer. Read by firm_electric_car_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/plug-in-vehicle-grants/cars"
