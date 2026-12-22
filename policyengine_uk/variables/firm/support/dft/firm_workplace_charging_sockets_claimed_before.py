from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_workplace_charging_sockets_claimed_before(Variable):
    value_type = int
    entity = Firm
    label = "Workplace Charging Scheme sockets claimed in earlier years"
    documentation = "Number of sockets the firm has already claimed under the Workplace Charging Scheme in earlier years, which count towards the 40-socket lifetime limit. Read by firm_workplace_charging_scheme_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True

    reference = (
        "https://www.gov.uk/guidance/workplace-charging-scheme-guidance-for-installers"
    )
