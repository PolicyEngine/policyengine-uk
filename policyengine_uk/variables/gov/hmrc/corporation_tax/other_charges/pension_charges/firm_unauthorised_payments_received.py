from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_unauthorised_payments_received(Variable):
    value_type = float
    entity = Firm
    label = "Firm unauthorised employer payments received"
    documentation = (
        "Unauthorised employer payments a registered pension scheme made to"
        " or in respect of the firm as a sponsoring employer in the year "
        "(Finance Act 2004 section 208). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/208"
