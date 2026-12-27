from policyengine_uk.model_api import *


class firm_medical_suspension_pay(Variable):
    value_type = float
    entity = Firm
    label = "Firm medical suspension pay"
    documentation = (
        "Pay the firm owes employees suspended on medical grounds: a week's pay for "
        "each week of suspension, up to 26 weeks, with no limit on the week's pay "
        "(ERA 1996 ss.64, 65 and 69). Supplied, not computed. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/64",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/65",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/69",
    )
