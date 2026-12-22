from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_workplace_charging_cost(Variable):
    value_type = float
    entity = Firm
    label = "Workplace Charging Scheme installation cost"
    documentation = "Cost, VAT included, of buying and installing the sockets in firm_workplace_charging_sockets. Read by firm_workplace_charging_scheme_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.gov.uk/guidance/workplace-charging-scheme-guidance-for-installers"
    )
