from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_authorised_surplus_payments(Variable):
    value_type = float
    entity = Firm
    label = "Firm authorised surplus payments received"
    documentation = (
        "Authorised surplus payments a registered pension scheme made to "
        "the firm as a sponsoring employer in the year, before the scheme "
        "administrator deducts the authorised surplus payments charge "
        "(Finance Act 2004 section 207). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/207"
