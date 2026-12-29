from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scheme_chargeable_payments_s208_tax_paid(Variable):
    value_type = float
    entity = Firm
    label = "Unauthorised payments charge paid on tax-paid scheme chargeable payments"
    documentation = (
        "Unauthorised payments charge under Finance Act 2004 section 208 "
        "paid on the tax-paid scheme chargeable payments (section "
        "240(3)(b)). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/240"
