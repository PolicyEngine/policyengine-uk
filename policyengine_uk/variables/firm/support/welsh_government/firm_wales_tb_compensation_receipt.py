from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_wales_tb_compensation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Bovine TB compensation received by the firm in Wales"
    documentation = (
        "Compensation the Welsh Government pays from Exchequer funds (the "
        "devolved budget) for animals slaughtered for bovine tuberculosis in "
        "Wales, in the year. It is the market value set by an APHA-appointed "
        "valuer, times any breach multiplier (0.05 to 0.75), capped at £5,000 "
        "and at least £1 per animal, so the firm supplies the amount. This is "
        "an amount supplied, not a computed rule: the firm enters the amount "
        "it received, and nothing is calculated. It is not netted off any "
        "tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.wales/compensation-animals-slaughtered-due-tb"
