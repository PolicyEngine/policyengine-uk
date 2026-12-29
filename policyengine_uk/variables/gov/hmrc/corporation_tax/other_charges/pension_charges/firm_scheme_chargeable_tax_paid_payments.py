from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scheme_chargeable_tax_paid_payments(Variable):
    value_type = float
    entity = Firm
    label = "Firm tax-paid scheme chargeable payments"
    documentation = (
        "The part of firm_scheme_chargeable_payments that is unauthorised "
        "payments on which the unauthorised payments charge has been paid "
        "in whole or part (Finance Act 2004 section 240(2) and (4)). "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/240"
