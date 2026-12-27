from policyengine_uk.model_api import *


class firm_suspension_pay(Variable):
    value_type = float
    entity = Firm
    label = "Firm medical and maternity suspension pay"
    documentation = (
        "Pay the firm owes employees suspended on medical grounds (ERA 1996 "
        "ss.64 and 65, up to 26 weeks) or maternity grounds (ss.66 to 68): a "
        "week's pay for each week of suspension, with no limit on the week's "
        "pay (s.69). Both amounts are supplied, not computed: the model has "
        "no statutory number to apply at firm level. Suspension pay is wages, "
        "inside firm_paybill, paid for weeks the firm gets no work; do not add "
        "it to the paybill."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/64",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/68",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/69",
    )
    adds = ["firm_medical_suspension_pay", "firm_maternity_suspension_pay"]
