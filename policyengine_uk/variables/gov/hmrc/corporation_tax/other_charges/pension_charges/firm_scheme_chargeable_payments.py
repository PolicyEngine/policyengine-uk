from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scheme_chargeable_payments(Variable):
    value_type = float
    entity = Firm
    label = "Firm scheme chargeable payments"
    documentation = (
        "Where the firm is the scheme administrator of a registered pension"
        " scheme, the scheme chargeable payments the scheme made in the tax"
        " year (Finance Act 2004 section 240(1)). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/240"
