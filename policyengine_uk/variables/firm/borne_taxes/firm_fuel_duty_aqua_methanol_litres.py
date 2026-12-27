from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_aqua_methanol_litres(Variable):
    label = "Aqua methanol bought by the firm"
    documentation = (
        "Litres of aqua methanol the firm buys in the year for use as fuel, on "
        "which it bears fuel duty at the aqua methanol rate through the price "
        "(Hydrocarbon Oil Duties Act 1979 s.6AG(3)(a)). Leave it out of "
        "firm_petrol_diesel_litres. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/6AG"
