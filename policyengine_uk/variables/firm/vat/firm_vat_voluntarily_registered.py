from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_vat_voluntarily_registered(Variable):
    label = "Voluntarily registered for VAT"
    documentation = (
        "Whether the firm is registered for VAT although its taxable turnover "
        "does not exceed the registration threshold. Set it only for a firm "
        "that makes taxable supplies, or carries on a business and intends to "
        "make them (VATA 1994 Sch 1 para 9). The model does not check this: a "
        "flagged firm with no taxable supplies is treated as an intending "
        "trader, so it recovers input VAT and, in the flat rate scheme, pays "
        "the flat rate on its exempt income."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = bool
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/1994/23/schedule/1/paragraph/9"
