from policyengine_uk.model_api import *


class firm_maternity_suspension_pay(Variable):
    value_type = float
    entity = Firm
    label = "Firm maternity suspension pay"
    documentation = (
        "Pay the firm owes employees suspended on maternity grounds: a week's pay for "
        "each week of suspension, with no maximum period and no limit on the week's "
        "pay (ERA 1996 ss.66, 68 and 69). Supplied, not computed. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/66",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/68",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/69",
    )
