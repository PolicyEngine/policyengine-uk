from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_rebated_gas_oil_litres(Variable):
    label = "Red diesel litres bought by the firm"
    documentation = (
        "Litres of rebated gas oil (red diesel) the firm buys in the year, "
        "for example for agriculture, rail or non-road machinery, on which "
        "it bears fuel duty at the rebated rate through the price "
        "(Hydrocarbon Oil Duties Act 1979 s.11). Include rebated kerosene "
        "used in an excepted machine other than for heating, which bears "
        "the same rate (s.13AA(1) and (6)). Kerosene burned for heating goes "
        "in firm_fuel_duty_heating_kerosene_litres. Leave out litres used "
        "for horticultural heating or on marine voyages, whose duty is "
        "repaid: give them in firm_fuel_duty_horticultural_relief_litres or "
        "firm_fuel_duty_marine_voyage_litres. Leave out oil used to "
        "generate electricity, whose duty is repaid less a carbon price "
        "support amount (HMRC Excise Notice 175); the model does not hold "
        "it. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/11"
