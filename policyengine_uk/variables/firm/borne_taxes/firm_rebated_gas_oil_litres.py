from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_rebated_gas_oil_litres(Variable):
    label = "Red diesel litres bought by the firm"
    documentation = (
        "Litres of rebated gas oil (red diesel) the firm buys in the year, "
        "for example for agriculture, rail or non-road machinery, on which "
        "it bears fuel duty at the rebated rate through the price "
        "(Hydrocarbon Oil Duties Act 1979 s.11). Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/11"
