from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_workplace_charging_sockets(Variable):
    value_type = int
    entity = Firm
    label = "Workplace Charging Scheme sockets installed"
    documentation = "Number of chargepoint sockets (mode 3 or 4) the firm installed at staff or fleet parking in the year under a Workplace Charging Scheme voucher. Read by firm_workplace_charging_scheme_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True

    reference = (
        "https://www.gov.uk/guidance/workplace-charging-scheme-guidance-for-installers"
    )
