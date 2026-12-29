from policyengine_uk.model_api import *


class firm_cir_tax_ebitda(Variable):
    value_type = float
    entity = Firm
    label = "Firm aggregate tax-EBITDA for the corporate interest restriction"
    documentation = (
        "The firm's (standing for its worldwide group's) aggregate tax-EBITDA "
        "for the year: the total of its companies' tax-EBITDA (broadly, "
        "profits chargeable to corporation tax before tax-interest, capital "
        "allowances and certain other deductions), under section 405 of TIOPA "
        "2010. A negative total is treated as nil (section 405). Amount "
        "supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2010/8/section/405"
