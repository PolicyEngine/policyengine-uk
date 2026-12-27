from policyengine_uk.model_api import *


class firm_psa_settled_value_additional_rate(Variable):
    value_type = float
    entity = Firm
    label = "Firm PAYE settlement agreement items, additional rate employees"
    documentation = (
        "The value of the expenses payments and benefits included in the "
        "firm's PAYE settlement agreements for employees whose highest rate "
        "of income tax is the additional rate (45%) in England, Wales and Northern Ireland (Income Tax (Pay As You Earn) "
        "Regulations 2003 reg 108(2)). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2003/2682/regulation/108"
