from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ecitb_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "ECITB training grants received by the firm"
    documentation = (
        "An amount supplied, not a computed rule: training grants the "
        "Engineering Construction Industry Training Board paid the firm in "
        "the year. The ECITB funds them from its training levy, so they are "
        "levy-funded support, recorded gross beside the levy the firm pays "
        "and never netted off it. A revenue grant or payment is taxable "
        "income and is already inside the profit the firm supplies "
        "(firm_taxable_trading_profit), so do not add it there again. The "
        "rates are published in a grant policy file that has not been read, "
        "so the firm supplies the total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.ecitb.org.uk/engineering-training-grants/"
