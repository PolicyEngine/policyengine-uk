from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cps_gas_kwh(Variable):
    value_type = float
    entity = Firm
    label = "Gas used to generate electricity bearing carbon price support"
    documentation = (
        "Kilowatt hours of gas arriving in the year at the firm's generating "
        "stations in Great Britain to be used to produce electricity, on which "
        "the station owner makes a deemed supply to itself at the carbon price "
        "support rate (Finance Act 2000 Sch. 6 paras. 24A, 24B and 42A). Leave "
        "out small generating stations, stand-by generators and output exempt "
        "as good quality combined heat and power. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kWh"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/24A"
