from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_tb_compensation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Bovine TB compensation received by the firm in Scotland"
    documentation = (
        "Compensation the Scottish Government pays from Exchequer funds (the "
        "devolved budget) for animals slaughtered for bovine tuberculosis in "
        "Scotland, in the year. It is the market value agreed or set by a "
        "valuer (Tuberculosis (Scotland) Order 2023 arts. 22 to 25), capped "
        "at £5,000 (non-pedigree) or £7,500 (pedigree) and reduced for "
        "breaches, so the firm supplies the amount. This is an amount "
        "supplied, not a computed rule: the firm enters the amount it "
        "received, and nothing is calculated. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/93/article/23"
