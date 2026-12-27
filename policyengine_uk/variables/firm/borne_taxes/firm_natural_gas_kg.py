from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_natural_gas_kg(Variable):
    label = "Road fuel natural gas kilograms bought by the firm"
    documentation = (
        "Kilograms of natural gas the firm buys in the year as road fuel, on "
        "which it bears fuel duty through the price (Hydrocarbon Oil Duties "
        "Act 1979 s.8). Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "kilogram"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/8"
