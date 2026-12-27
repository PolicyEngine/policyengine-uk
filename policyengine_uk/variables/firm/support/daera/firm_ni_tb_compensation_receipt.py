from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_tb_compensation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Bovine TB compensation received by the firm in Northern Ireland"
    documentation = (
        "Compensation DAERA pays from Exchequer funds (the devolved budget) "
        "for reactor animals slaughtered for bovine tuberculosis in Northern "
        "Ireland, in the year: currently 100% of the market value set by a "
        "DAERA or independent valuer, so the firm supplies the amount. This "
        "is an amount supplied, not a computed rule: the firm enters the "
        "amount it received, and nothing is calculated. It is not netted off "
        "any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.daera-ni.gov.uk/articles/bovine-tuberculosis-tb-control-programme"
    )
