from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_aviation_gasoline_litres(Variable):
    label = "Aviation gasoline bought by the firm"
    documentation = (
        "Litres of aviation gasoline (avgas) the firm buys in the year, on "
        "which it bears fuel duty at the avgas rate through the price "
        "(Hydrocarbon Oil Duties Act 1979 s.6(1A)(aa)). Leave it out of "
        "firm_petrol_diesel_litres. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/6"
