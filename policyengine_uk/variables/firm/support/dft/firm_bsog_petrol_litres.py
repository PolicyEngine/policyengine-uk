from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bsog_petrol_litres(Variable):
    value_type = float
    entity = Firm
    label = "Petrol used on BSOG-eligible bus services"
    documentation = "Litres of unleaded petrol the firm used in the year on commercial local bus services eligible for the Bus Service Operators Grant in England. Read by firm_bsog_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/bus-service-operators-grant-guidance-for-commercial-transport-operators/bus-service-operators-grant-guidance-for-commercial-transport-operators"
